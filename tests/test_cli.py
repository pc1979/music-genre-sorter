from pathlib import Path

from music_genre_sorter.cli import build_parser, run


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

    parser = build_parser()
    args = parser.parse_args([str(tmp_path), "--dry-run", "--threshold", "0.3"])
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91), ("Electronic---House", 0.22)],
            "beta.flac": [("Electronic---Deep House", 0.77), ("Electronic---House", 0.31)],
            "stay.wav": [("Electronic---Techno", 0.88), ("Electronic---Tech House", 0.20)],
        }
    )

    exit_code = run(args, analyzer=analyzer)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert techno.exists()
    assert house.exists()
    assert stay.exists()
    assert not (tmp_path / "Deep House" / "beta.flac").exists()
    assert "Dry run: planned operations only" in captured.out
    assert "PLAN alpha.mp3 ->" in captured.out
    assert "PLAN beta.flac ->" in captured.out
    assert "SKIP already in Techno/" in captured.out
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
    assert "SKIP already in Techno/" in captured.out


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
