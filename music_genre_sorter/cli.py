"""Command-line interface for the music genre sorter."""

from __future__ import annotations

import argparse
import json
import sys
import threading
from collections import Counter
from pathlib import Path

from music_genre_sorter.analyzer import AnalysisError, MaestAnalyzer, ModelDownloadError, ensure_models
from music_genre_sorter.destination import (
    load_destination,
    remember_destination,
    resolve_sort_destination,
)
from music_genre_sorter.cleanup import is_dated_or_numbered_folder, remove_emptied_source_folders
from music_genre_sorter.mapper import BUCKETS, DEFAULT_THRESHOLD, OTHER_BUCKET, choose_bucket
from music_genre_sorter.organizer import apply_move, plan_move
from music_genre_sorter.parallel import (
    DEFAULT_WORKERS,
    MAX_WORKERS,
    analyze_tracks,
    validate_workers,
)
from music_genre_sorter.scanner import ScannedTrack, scan_library

# One loaded MAEST model used about 2.8 GB on the 3.7 GB WSL machine that stalled.
# 50 MiB is above ordinary songs of a few MB and below the 130 MB file that did not fit.
MAX_ANALYZE_BYTES = 50 * 1024 * 1024


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="music-genre-sorter",
        description=(
            "Classify local electronic music files by subgenre using Essentia "
            "MAEST audio analysis and move them into subgenre folders."
        ),
    )
    parser.add_argument("root", type=Path, help="Root folder of the music library to scan")
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help=f"Minimum top Discogs score required to leave Other/ (default: {DEFAULT_THRESHOLD})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned operations without moving files",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Directory for cached Essentia models (default: ~/.cache/essentia/)",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download and cache model files, then exit",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Redownload model files even if they are already cached",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=(
            f"Number of tracks to analyze at a time (default: {DEFAULT_WORKERS}, "
            f"maximum: {MAX_WORKERS}). Each worker loads the MAEST model."
        ),
    )
    return parser


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _format_mb(num_bytes: int) -> str:
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def file_size_bytes(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except OSError:
        return None


def is_too_large_to_analyze(path: Path) -> bool:
    size = file_size_bytes(path)
    return size is not None and size > MAX_ANALYZE_BYTES


def _print_track_line(index: int, total: int, track: ScannedTrack) -> None:
    meta = track.metadata
    label_bits = [
        f"artist={meta.artist or '-'}",
        f"title={meta.title or '-'}",
        f"genre={meta.genre or '-'}",
    ]
    print(f"[{index}/{total}] {track.path} ({', '.join(label_bits)})")
    sys.stdout.flush()


def _classify_and_place(
    track: ScannedTrack,
    outcome: list[tuple[str, float]] | BaseException,
    *,
    destination: Path,
    threshold: float,
    dry_run: bool,
    analysis_results: list[dict[str, object]],
    low_confidence: list[dict[str, object]],
    bucket_counts: Counter[str],
) -> bool:
    """Map one classified track and move or plan it. Return True on failure."""
    meta = track.metadata
    try:
        if isinstance(outcome, BaseException):
            raise outcome
        ranked = outcome
        decision = choose_bucket(ranked, threshold=threshold)
        plan = plan_move(track.path, destination, decision.bucket)
        apply_move(plan, dry_run=dry_run)
    except Exception as exc:
        print(f"  FAILED: {exc}", file=sys.stderr)
        analysis_results.append(
            {
                "path": str(track.path),
                "artist": meta.artist,
                "title": meta.title,
                "metadata_genre": meta.genre,
                "error": str(exc),
                "top_labels": [],
                "bucket": None,
                "action": "failed",
            }
        )
        return True

    top5 = [{"label": label, "score": round(score, 6)} for label, score in ranked[:5]]
    record = {
        "path": str(track.path),
        "artist": meta.artist,
        "title": meta.title,
        "metadata_genre": meta.genre,
        "top_labels": top5,
        "top_label": decision.top_label,
        "top_score": None if decision.top_score is None else round(decision.top_score, 6),
        "bucket": decision.bucket,
        "mapping_reason": decision.reason,
        "destination": str(plan.destination),
        "action": "dry-run" if dry_run and plan.action == "move" else plan.action,
        "move_reason": plan.reason,
    }
    analysis_results.append(record)
    bucket_counts[decision.bucket] += 1

    if decision.low_confidence:
        low_confidence.append(
            {
                "path": str(track.path),
                "top_label": decision.top_label,
                "top_score": record["top_score"],
                "threshold": threshold,
                "bucket": OTHER_BUCKET,
                "top_labels": top5,
            }
        )

    if plan.action == "skip":
        print(f"  SKIP already in {decision.bucket}/")
    elif dry_run:
        extra = " (conflict suffix)" if plan.reason == "filename_conflict" else ""
        print(f"  PLAN {plan.source.name} -> {plan.destination}{extra}")
    else:
        extra = " (conflict suffix)" if plan.reason == "filename_conflict" else ""
        print(f"  MOVE -> {plan.destination}{extra}")
    print(f"  bucket={decision.bucket} top={decision.top_label} score={decision.top_score}")
    sys.stdout.flush()
    return False


def _skip_too_large(
    track: ScannedTrack,
    analysis_results: list[dict[str, object]],
) -> None:
    """Leave an oversized file where it is and record the skip."""
    meta = track.metadata
    size = file_size_bytes(track.path)
    size_text = "unknown size" if size is None else _format_mb(size)
    print(
        f"  SKIP too large to analyze safely: {size_text} exceeds the "
        f"{_format_mb(MAX_ANALYZE_BYTES)} limit"
    )
    sys.stdout.flush()
    analysis_results.append(
        {
            "path": str(track.path),
            "artist": meta.artist,
            "title": meta.title,
            "metadata_genre": meta.genre,
            "size_bytes": size,
            "size_limit_bytes": MAX_ANALYZE_BYTES,
            "top_labels": [],
            "bucket": None,
            "action": "skipped_too_large",
        }
    )


def _load_analyzers(
    workers: int,
    cache_dir: Path | None,
    *,
    force_download: bool,
) -> list[MaestAnalyzer]:
    if force_download:
        ensure_models(cache_dir, force=True)
    else:
        ensure_models(cache_dir)
    analyzers: list[MaestAnalyzer] = []
    for index in range(workers):
        print(f"Loading MAEST model for worker {index + 1}/{workers}")
        analyzer = MaestAnalyzer(cache=cache_dir, download=False)
        analyzer.load()
        analyzers.append(analyzer)
    return analyzers


def run(args: argparse.Namespace, analyzer: MaestAnalyzer | None = None) -> int:
    if args.threshold < 0 or args.threshold > 1:
        print("error: --threshold must be between 0 and 1", file=sys.stderr)
        return 2

    try:
        workers = validate_workers(getattr(args, "workers", DEFAULT_WORKERS))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.download_only:
        try:
            ensure_models(args.cache_dir, force=args.force_download)
        except ModelDownloadError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print("Model files are cached and ready.")
        return 0

    root = args.root.expanduser().resolve()
    try:
        tracks = scan_library(root)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    destination, remembered = resolve_sort_destination(root)
    analysis_results: list[dict[str, object]] = []
    low_confidence: list[dict[str, object]] = []
    bucket_counts: Counter[str] = Counter()
    failures = 0
    skipped = 0
    processed = 0

    print(f"Scanning {root}")
    if remembered:
        print(f"Destination: {destination}")
        if destination != root:
            print("Using the shared subgenre folders from the first successful sort.")
        if not destination.is_dir():
            print(f"warning: destination folder does not exist yet: {destination}", file=sys.stderr)
    else:
        print(f"Destination: {destination} (remembered after the first successful sort)")
    print(f"Found {len(tracks)} audio file(s)")
    print(f"Workers: {workers} (analyzing up to {workers} tracks at a time)")
    if args.dry_run:
        print("Dry run: planned operations only; no files will be moved.")

    peak = 0
    analyzers: list[object] = []
    analyzable = [track for track in tracks if not is_too_large_to_analyze(track.path)]
    if analyzable:
        if analyzer is None:
            try:
                analyzers = _load_analyzers(workers, args.cache_dir, force_download=args.force_download)
            except (AnalysisError, ModelDownloadError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
        else:
            analyzers = [analyzer] * workers

    if tracks and workers == 1:
        # Show the current file, classify it, and move or plan it before the next file.
        sequential = analyzers[0] if analyzers else None
        peak = 1 if analyzable else 0
        for track in tracks:
            processed += 1
            _print_track_line(processed, len(tracks), track)
            if is_too_large_to_analyze(track.path):
                _skip_too_large(track, analysis_results)
                skipped += 1
                continue
            if sequential is None:
                raise RuntimeError("MAEST analyzer was not loaded")
            try:
                outcome: list[tuple[str, float]] | BaseException = sequential.analyze(track.path)
            except Exception as exc:
                outcome = exc
            if _classify_and_place(
                track,
                outcome,
                destination=destination,
                threshold=args.threshold,
                dry_run=args.dry_run,
                analysis_results=analysis_results,
                low_confidence=low_confidence,
                bucket_counts=bucket_counts,
            ):
                failures += 1
    elif tracks:
        announced_parallel = False
        print_lock = threading.Lock()

        def on_start(path: Path, in_flight: int) -> None:
            nonlocal announced_parallel
            with print_lock:
                print(f"Started analysis: {path}")
                if in_flight >= 2 and not announced_parallel:
                    print(f"Analyzing {in_flight} tracks at a time")
                    announced_parallel = True

        def on_finish(path: Path, done: int) -> None:
            with print_lock:
                print(f"[{done}/{len(tracks)}] Finished analysis: {path}")

        outcomes_by_path: dict[Path, list[tuple[str, float]] | BaseException] = {}
        if analyzable:
            outcomes, peak = analyze_tracks(
                [track.path for track in analyzable],
                analyzers,
                workers=workers,
                on_start=on_start,
                on_finish=on_finish,
            )
            outcomes_by_path = {
                track.path: outcome for track, outcome in zip(analyzable, outcomes, strict=True)
            }
        for track in tracks:
            processed += 1
            _print_track_line(processed, len(tracks), track)
            if is_too_large_to_analyze(track.path):
                _skip_too_large(track, analysis_results)
                skipped += 1
                continue
            if _classify_and_place(
                track,
                outcomes_by_path[track.path],
                destination=destination,
                threshold=args.threshold,
                dry_run=args.dry_run,
                analysis_results=analysis_results,
                low_confidence=low_confidence,
                bucket_counts=bucket_counts,
            ):
                failures += 1

    report_root = root
    if is_dated_or_numbered_folder(root) and destination != root:
        report_root = destination
        report_root.mkdir(parents=True, exist_ok=True)
    results_path = report_root / "analysis_results.json"
    low_path = report_root / "low_confidence.json"
    _write_json(results_path, analysis_results)
    _write_json(low_path, low_confidence)

    print()
    print("Summary")
    print(f"  destination: {destination}")
    print(f"  workers: {workers}")
    print(f"  peak concurrent tracks: {peak}")
    print(f"  total files processed: {processed}")
    print(f"  failures: {failures}")
    print(f"  skipped for size: {skipped}")
    print("  count per bucket:")
    for bucket in BUCKETS:
        count = bucket_counts.get(bucket, 0)
        if count:
            print(f"    {bucket}: {count}")
    if not any(bucket_counts.values()):
        print("    (none)")
    print(f"  wrote {results_path}")
    print(f"  wrote {low_path}")
    if not args.dry_run and load_destination() is None:
        saved = remember_destination(root)
        print(f"  remembered destination: {saved}")
        destination = saved
    removed = remove_emptied_source_folders(root, destination=destination, dry_run=args.dry_run)
    for folder in removed:
        print(f"  removed empty source folder: {folder}")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
