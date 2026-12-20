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
