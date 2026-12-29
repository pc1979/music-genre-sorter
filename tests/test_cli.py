import threading
import time
from pathlib import Path

from music_genre_sorter.cli import MAX_ANALYZE_BYTES, build_parser, run
from music_genre_sorter.parallel import DEFAULT_WORKERS, MAX_WORKERS


class FakeAnalyzer:
    def __init__(self, scores: dict[str, list[tuple[str, float]]]) -> None:
        self.scores = scores

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        return self.scores[path.name]


def test_cli_dry_run_prints_plan_and_leaves_files(tmp_path: Path, capsys) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    techno = inbox / "alpha.mp3"
    house = inbox / "beta.flac"
    techno.write_bytes(b"techno")
    house.write_bytes(b"house")
    already = tmp_path / "Techno"
    already.mkdir()
    stay = already / "stay.wav"
    stay.write_bytes(b"stay")
    dated = tmp_path / "202612"
    dated.mkdir()
    incoming = dated / "gamma.wav"
    incoming.write_bytes(b"dated")

    parser = build_parser()
    args = parser.parse_args([str(tmp_path), "--dry-run", "--threshold", "0.3"])
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91), ("Electronic---House", 0.22)],
            "beta.flac": [("Electronic---Deep House", 0.77), ("Electronic---House", 0.31)],
            "stay.wav": [("Electronic---Techno", 0.88), ("Electronic---Tech House", 0.20)],
            "gamma.wav": [("Electronic---House", 0.81)],
        }
    )

    exit_code = run(args, analyzer=analyzer)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert techno.exists()
    assert house.exists()
    assert stay.exists()
    assert incoming.exists()
    assert dated.exists()
    assert not (tmp_path / "Deep House" / "beta.flac").exists()
    assert "Dry run: planned operations only" in captured.out
    assert "PLAN alpha.mp3 ->" in captured.out
    assert "PLAN beta.flac ->" in captured.out
    assert "PLAN gamma.wav ->" in captured.out
    assert "removed empty source folder" not in captured.out
    assert "stay.wav" not in captured.out
    assert "SKIP already in Techno/" not in captured.out
    assert "total files processed: 3" in captured.out
    assert (tmp_path / "analysis_results.json").exists()
    assert (tmp_path / "low_confidence.json").exists()


def test_cli_dry_run_low_confidence_goes_to_other(tmp_path: Path, capsys) -> None:
    track = tmp_path / "quiet.wav"
    track.write_bytes(b"quiet")
    parser = build_parser()
    args = parser.parse_args([str(tmp_path), "--dry-run", "--threshold", "0.5"])
    analyzer = FakeAnalyzer({"quiet.wav": [("Electronic---Ambient", 0.41)]})

    exit_code = run(args, analyzer=analyzer)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert track.exists()
    assert "PLAN quiet.wav ->" in captured.out
    assert str(tmp_path / "Other" / "quiet.wav") in captured.out
    low = (tmp_path / "low_confidence.json").read_text(encoding="utf-8")
    assert "quiet.wav" in low
    assert "0.41" in low


def test_first_sort_creates_buckets_and_remembers_destination(tmp_path: Path, capsys) -> None:
    first = tmp_path / "library-a"
    first.mkdir()
    track = first / "alpha.mp3"
    track.write_bytes(b"techno")
    parser = build_parser()
    args = parser.parse_args([str(first), "--threshold", "0.3"])
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run(args, analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert not track.exists()
    assert (first / "Techno" / "alpha.mp3").exists()
    assert f"Destination: {first.resolve()} (remembered after the first successful sort)" in captured.out
    assert f"remembered destination: {first.resolve()}" in captured.out
    assert f"destination: {first.resolve()}" in captured.out


def test_later_folder_moves_into_first_destination(tmp_path: Path, capsys) -> None:
    first = tmp_path / "library-a"
    later = tmp_path / "library-b"
    first.mkdir()
    later.mkdir()
    (first / "alpha.mp3").write_bytes(b"techno-a")
    later_track = later / "beta.mp3"
    later_track.write_bytes(b"techno-b")
    parser = build_parser()
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "beta.mp3": [("Electronic---Techno", 0.88)],
        }
    )

    assert run(parser.parse_args([str(first)]), analyzer=analyzer) == 0
    capsys.readouterr()
    assert run(parser.parse_args([str(later)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert not later_track.exists()
    assert (first / "Techno" / "alpha.mp3").read_bytes() == b"techno-a"
    assert (first / "Techno" / "beta.mp3").read_bytes() == b"techno-b"
    assert not (later / "Techno").exists()
    assert f"Destination: {first.resolve()}" in captured.out
    assert "Using the shared subgenre folders from the first successful sort." in captured.out
    assert str(first / "Techno" / "beta.mp3") in captured.out


def test_preview_after_first_sort_shows_shared_destination(tmp_path: Path, capsys) -> None:
    first = tmp_path / "library-a"
    later = tmp_path / "library-b"
    first.mkdir()
    later.mkdir()
    (first / "alpha.mp3").write_bytes(b"techno-a")
    later_track = later / "beta.mp3"
    later_track.write_bytes(b"techno-b")
    parser = build_parser()
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "beta.mp3": [("Electronic---Techno", 0.88)],
        }
    )

    assert run(parser.parse_args([str(first)]), analyzer=analyzer) == 0
    capsys.readouterr()
    assert run(parser.parse_args([str(later), "--dry-run"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert later_track.exists()
    assert not (later / "Techno").exists()
    assert f"PLAN beta.mp3 -> {first.resolve() / 'Techno' / 'beta.mp3'}" in captured.out
    assert f"Destination: {first.resolve()}" in captured.out


def test_dry_run_does_not_remember_destination(tmp_path: Path) -> None:
    first = tmp_path / "library-a"
    later = tmp_path / "library-b"
    first.mkdir()
    later.mkdir()
    (first / "alpha.mp3").write_bytes(b"techno-a")
    (later / "beta.mp3").write_bytes(b"techno-b")
    parser = build_parser()
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "beta.mp3": [("Electronic---Techno", 0.88)],
        }
    )

    assert run(parser.parse_args([str(first), "--dry-run"]), analyzer=analyzer) == 0
    assert run(parser.parse_args([str(later)]), analyzer=analyzer) == 0
    assert (later / "Techno" / "beta.mp3").exists()
    assert not (first / "Techno").exists()


def test_later_sort_skips_files_already_in_shared_folder(tmp_path: Path, capsys) -> None:
    first = tmp_path / "library-a"
    first.mkdir()
    (first / "alpha.mp3").write_bytes(b"techno-a")
    parser = build_parser()
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(first)]), analyzer=analyzer) == 0
    capsys.readouterr()
    stay = first / "Techno" / "alpha.mp3"
    assert stay.exists()
    assert run(parser.parse_args([str(first)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()
    assert stay.exists()
    assert "Found 0 audio file(s)" in captured.out
    assert "stay.wav" not in captured.out
    assert "SKIP already in Techno/" not in captured.out


def test_later_sort_keeps_conflict_suffix_in_shared_folder(tmp_path: Path) -> None:
    first = tmp_path / "library-a"
    later = tmp_path / "library-b"
    first.mkdir()
    later.mkdir()
    (first / "track.mp3").write_bytes(b"first")
    incoming = later / "track.mp3"
    incoming.write_bytes(b"later")
    parser = build_parser()
    analyzer = FakeAnalyzer({"track.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(first)]), analyzer=analyzer) == 0
    assert run(parser.parse_args([str(later)]), analyzer=analyzer) == 0

    kept = first / "Techno" / "track.mp3"
    suffixed = first / "Techno" / "track_1.mp3"
    assert kept.read_bytes() == b"first"
    assert suffixed.read_bytes() == b"later"
    assert not incoming.exists()
    assert not (later / "Techno").exists()


class FailingAnalyzer(FakeAnalyzer):
    def analyze(self, path: Path) -> list[tuple[str, float]]:
        if path.name == "broken.mp3":
            raise RuntimeError("could not decode")
        return super().analyze(path)


def test_successful_sort_removes_emptied_dated_folder(tmp_path: Path, capsys) -> None:
    library = tmp_path / "library"
    dated = library / "202612"
    dated.mkdir(parents=True)
    track = dated / "alpha.mp3"
    track.write_bytes(b"techno")
    parser = build_parser()
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(library)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert (library / "Techno" / "alpha.mp3").exists()
    assert not dated.exists()
    assert (library / "Techno").is_dir()
    assert f"removed empty source folder: {dated.resolve()}" in captured.out


def test_preview_does_not_remove_dated_folder(tmp_path: Path) -> None:
    library = tmp_path / "library"
    dated = library / "202612"
    dated.mkdir(parents=True)
    track = dated / "alpha.mp3"
    track.write_bytes(b"techno")
    parser = build_parser()
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(library), "--dry-run"]), analyzer=analyzer) == 0
    assert track.exists()
    assert dated.exists()
    assert not (library / "Techno").exists()


def test_dated_folder_stays_when_a_track_fails_to_move(tmp_path: Path) -> None:
    library = tmp_path / "library"
    dated = library / "202612"
    dated.mkdir(parents=True)
    moved = dated / "alpha.mp3"
    failed = dated / "broken.mp3"
    moved.write_bytes(b"techno")
    failed.write_bytes(b"broken")
    parser = build_parser()
    analyzer = FailingAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "broken.mp3": [("Electronic---House", 0.80)],
        }
    )

    assert run(parser.parse_args([str(library)]), analyzer=analyzer) == 1
    assert (library / "Techno" / "alpha.mp3").exists()
    assert failed.exists()
    assert dated.exists()
    assert (library / "Techno").is_dir()


def test_next_run_does_not_rescan_style_folders(tmp_path: Path, capsys) -> None:
    library = tmp_path / "library"
    dated = library / "202612"
    dated.mkdir(parents=True)
    (dated / "alpha.mp3").write_bytes(b"techno")
    parser = build_parser()
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(library)]), analyzer=analyzer) == 0
    capsys.readouterr()
    stay = library / "Techno" / "alpha.mp3"
    assert stay.exists()
    assert not dated.exists()

    assert run(parser.parse_args([str(library)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()
    assert stay.exists()
    assert "Found 0 audio file(s)" in captured.out
    assert "alpha.mp3" not in captured.out


def test_default_workers_is_one() -> None:
    parser = build_parser()
    args = parser.parse_args(["/music"])
    assert args.workers == DEFAULT_WORKERS == 1
    assert MAX_WORKERS == 4


def test_workers_above_maximum_are_rejected(tmp_path: Path, capsys) -> None:
    parser = build_parser()
    args = parser.parse_args([str(tmp_path), "--workers", "5"])
    assert run(args, analyzer=FakeAnalyzer({})) == 2
    captured = capsys.readouterr()
    assert "workers must be between 1 and 4" in captured.err


class ConcurrentAnalyzer(FakeAnalyzer):
    def __init__(self, scores: dict[str, list[tuple[str, float]]]) -> None:
        super().__init__(scores)
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()
        self._barrier = threading.Barrier(2)

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        self._barrier.wait(timeout=5)
        time.sleep(0.02)
        with self._lock:
            self.active -= 1
        return super().analyze(path)


class SequentialAnalyzer(FakeAnalyzer):
    def __init__(self, scores: dict[str, list[tuple[str, float]]]) -> None:
        super().__init__(scores)
        self.active = 0
        self.max_active = 0
        self.order: list[str] = []
        self._lock = threading.Lock()

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.order.append(path.name)
        time.sleep(0.02)
        with self._lock:
            self.active -= 1
        return super().analyze(path)


def test_default_sort_analyzes_one_track_at_a_time(tmp_path: Path, capsys) -> None:
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    parser = build_parser()
    analyzer = SequentialAnalyzer(
        {
            "first.wav": [("Electronic---Techno", 0.91)],
            "second.wav": [("Electronic---House", 0.88)],
        }
    )

    assert run(parser.parse_args([str(tmp_path)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.max_active == 1
    assert analyzer.order == ["first.wav", "second.wav"]
    assert "Workers: 1 (analyzing up to 1 tracks at a time)" in captured.out
    assert "Analyzing 2 tracks at a time" not in captured.out
    assert "peak concurrent tracks: 1" in captured.out
    assert (tmp_path / "Techno" / "first.wav").exists()
    assert (tmp_path / "House" / "second.wav").exists()
    first_line = captured.out.index("[1/2] ")
    first_move = captured.out.index("MOVE ->")
    second_line = captured.out.index("[2/2] ")
    assert first_line < first_move < second_line
    assert "Started analysis:" not in captured.out
    assert "Finished analysis:" not in captured.out


class MoveOrderAnalyzer(FakeAnalyzer):
    def __init__(self, scores: dict[str, list[tuple[str, float]]], library: Path) -> None:
        super().__init__(scores)
        self.library = library
        self.first_moved_before_second = False
        self.second_still_in_source = False
        self.order: list[str] = []

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        self.order.append(path.name)
        if path.name == "second.wav":
            self.first_moved_before_second = (self.library / "Techno" / "first.wav").exists()
            self.second_still_in_source = path.exists()
        return super().analyze(path)


def test_workers_one_moves_first_file_before_second_is_classified(tmp_path: Path, capsys) -> None:
    dated = tmp_path / "202612"
    dated.mkdir()
    first = dated / "first.wav"
    second = dated / "second.wav"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    parser = build_parser()
    analyzer = MoveOrderAnalyzer(
        {
            "first.wav": [("Electronic---Techno", 0.91)],
            "second.wav": [("Electronic---House", 0.88)],
        },
        tmp_path,
    )

    assert run(parser.parse_args([str(tmp_path)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.order == ["first.wav", "second.wav"]
    assert analyzer.first_moved_before_second is True
    assert analyzer.second_still_in_source is True
    assert not dated.exists()
    assert (tmp_path / "Techno" / "first.wav").exists()
    assert (tmp_path / "House" / "second.wav").exists()
    assert f"removed empty source folder: {dated.resolve()}" in captured.out


def test_preview_with_workers_one_does_not_move_between_files(tmp_path: Path, capsys) -> None:
    dated = tmp_path / "202612"
    dated.mkdir()
    first = dated / "first.wav"
    second = dated / "second.wav"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    parser = build_parser()
    analyzer = MoveOrderAnalyzer(
        {
            "first.wav": [("Electronic---Techno", 0.91)],
            "second.wav": [("Electronic---House", 0.88)],
        },
        tmp_path,
    )

    assert run(parser.parse_args([str(tmp_path), "--dry-run"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.first_moved_before_second is False
    assert first.exists()
    assert second.exists()
    assert dated.exists()
    assert not (tmp_path / "Techno").exists()
    assert "PLAN first.wav ->" in captured.out
    assert "PLAN second.wav ->" in captured.out
    assert "MOVE ->" not in captured.out
    assert "removed empty source folder" not in captured.out


def test_sort_with_two_workers_analyzes_two_tracks_at_a_time(tmp_path: Path, capsys) -> None:
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    parser = build_parser()
    analyzer = ConcurrentAnalyzer(
        {
            "first.wav": [("Electronic---Techno", 0.91)],
            "second.wav": [("Electronic---House", 0.88)],
        }
    )

    assert run(parser.parse_args([str(tmp_path), "--workers", "2"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.max_active == 2
    assert "Workers: 2 (analyzing up to 2 tracks at a time)" in captured.out
    assert "Analyzing 2 tracks at a time" in captured.out
    assert "peak concurrent tracks: 2" in captured.out
    assert (tmp_path / "Techno" / "first.wav").exists()
    assert (tmp_path / "House" / "second.wav").exists()


def test_preview_uses_workers_setting(tmp_path: Path, capsys) -> None:
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    parser = build_parser()
    analyzer = ConcurrentAnalyzer(
        {
            "first.wav": [("Electronic---Techno", 0.91)],
            "second.wav": [("Electronic---House", 0.88)],
        }
    )

    assert run(parser.parse_args([str(tmp_path), "--dry-run", "--workers", "2"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()
    assert first.exists()
    assert second.exists()
    assert analyzer.max_active == 2
    assert "Analyzing 2 tracks at a time" in captured.out
    assert "PLAN first.wav ->" in captured.out
    assert "PLAN second.wav ->" in captured.out


def test_one_track_failure_does_not_stop_other_workers(tmp_path: Path, capsys) -> None:
    good = tmp_path / "alpha.mp3"
    bad = tmp_path / "broken.mp3"
    other = tmp_path / "beta.mp3"
    good.write_bytes(b"techno")
    bad.write_bytes(b"broken")
    other.write_bytes(b"house")
    parser = build_parser()
    analyzer = FailingAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "broken.mp3": [("Electronic---House", 0.80)],
            "beta.mp3": [("Electronic---Deep House", 0.84)],
        }
    )

    assert run(parser.parse_args([str(tmp_path), "--workers", "2"]), analyzer=analyzer) == 1
    captured = capsys.readouterr()
    assert (tmp_path / "Techno" / "alpha.mp3").exists()
    assert (tmp_path / "Deep House" / "beta.mp3").exists()
    assert bad.exists()
    assert "FAILED: could not decode" in captured.err
    assert "failures: 1" in captured.out
    assert "total files processed: 3" in captured.out


def _write_sized_file(path: Path, size: int) -> None:
    with path.open("wb") as handle:
        handle.truncate(size)


class RecordingAnalyzer(FakeAnalyzer):
    def __init__(self, scores: dict[str, list[tuple[str, float]]]) -> None:
        super().__init__(scores)
        self.seen: list[str] = []

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        self.seen.append(path.name)
        return super().analyze(path)


def test_oversized_file_is_skipped_and_next_song_is_sorted(tmp_path: Path, capsys) -> None:
    dated = tmp_path / "202612"
    dated.mkdir()
    oversized = dated / "Linda Lewis - On the Stage.mp3"
    song = dated / "ordinary-song.mp3"
    _write_sized_file(oversized, 130 * 1024 * 1024)
    song.write_bytes(b"x" * (3 * 1024 * 1024))
    parser = build_parser()
    analyzer = RecordingAnalyzer({"ordinary-song.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(tmp_path)]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.seen == ["ordinary-song.mp3"]
    assert oversized.exists()
    assert oversized.stat().st_size == 130 * 1024 * 1024
    assert not (tmp_path / "Other" / oversized.name).exists()
    assert (tmp_path / "Techno" / "ordinary-song.mp3").exists()
    assert dated.exists()
    assert "SKIP too large to analyze safely:" in captured.out
    assert "130.0 MB exceeds the 50.0 MB limit" in captured.out
    assert "skipped for size: 1" in captured.out
    assert "MOVE ->" in captured.out
    assert "failures: 0" in captured.out
    assert "removed empty source folder" not in captured.out
    results = (tmp_path / "analysis_results.json").read_text(encoding="utf-8")
    assert "skipped_too_large" in results
    assert '"bucket": null' in results


def test_file_at_the_size_limit_is_still_analyzed(tmp_path: Path) -> None:
    track = tmp_path / "limit.wav"
    _write_sized_file(track, MAX_ANALYZE_BYTES)
    parser = build_parser()
    analyzer = RecordingAnalyzer({"limit.wav": [("Electronic---House", 0.88)]})

    assert run(parser.parse_args([str(tmp_path)]), analyzer=analyzer) == 0
    assert analyzer.seen == ["limit.wav"]
    assert (tmp_path / "House" / "limit.wav").exists()


def test_preview_skips_oversized_file_and_keeps_dated_folder(tmp_path: Path, capsys) -> None:
    dated = tmp_path / "202612"
    dated.mkdir()
    oversized = dated / "Linda Lewis - On the Stage.mp3"
    song = dated / "ordinary-song.mp3"
    _write_sized_file(oversized, 130 * 1024 * 1024)
    song.write_bytes(b"song")
    parser = build_parser()
    analyzer = RecordingAnalyzer({"ordinary-song.mp3": [("Electronic---Techno", 0.91)]})

    assert run(parser.parse_args([str(tmp_path), "--dry-run"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.seen == ["ordinary-song.mp3"]
    assert oversized.exists()
    assert song.exists()
    assert dated.exists()
    assert not (tmp_path / "Techno").exists()
    assert not (tmp_path / "Other").exists()
    assert "SKIP too large to analyze safely:" in captured.out
    assert "PLAN ordinary-song.mp3 ->" in captured.out
    assert "PLAN Linda Lewis - On the Stage.mp3" not in captured.out
    assert "skipped for size: 1" in captured.out
    assert "removed empty source folder" not in captured.out


def test_two_workers_skip_oversized_file_before_analysis(tmp_path: Path, capsys) -> None:
    oversized = tmp_path / "album.mp3"
    song = tmp_path / "ordinary-song.mp3"
    _write_sized_file(oversized, MAX_ANALYZE_BYTES + 1)
    song.write_bytes(b"song")
    parser = build_parser()
    analyzer = RecordingAnalyzer({"ordinary-song.mp3": [("Electronic---House", 0.84)]})

    assert run(parser.parse_args([str(tmp_path), "--workers", "2"]), analyzer=analyzer) == 0
    captured = capsys.readouterr()

    assert analyzer.seen == ["ordinary-song.mp3"]
    assert oversized.exists()
    assert (tmp_path / "House" / "ordinary-song.mp3").exists()
    assert "SKIP too large to analyze safely:" in captured.out
    assert "skipped for size: 1" in captured.out
    assert "peak concurrent tracks: 1" in captured.out
