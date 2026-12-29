from pathlib import Path

import pytest

from music_genre_sorter.destination import destination_status_text
from music_genre_sorter.gui import (
    PROGRESS_LINE,
    default_browse_dir,
    is_runtime_noise,
    normalize_library_path,
    parse_threshold,
    parse_workers,
    planned_moves_from_log,
    run_sorter,
    summary_from_log,
)
from music_genre_sorter.mapper import DEFAULT_THRESHOLD
from music_genre_sorter.parallel import DEFAULT_WORKERS


class FakeAnalyzer:
    def __init__(self, scores: dict[str, list[tuple[str, float]]]) -> None:
        self.scores = scores

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        return self.scores[path.name]


def test_default_threshold_matches_cli() -> None:
    assert DEFAULT_THRESHOLD == 0.3
    assert parse_threshold("0.3") == 0.3


def test_parse_threshold_rejects_out_of_range() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        parse_threshold("1.5")


def test_default_workers_matches_cli() -> None:
    assert DEFAULT_WORKERS == 1
    assert parse_workers("1") == 1
    assert parse_workers("2") == 2


def test_parse_workers_rejects_out_of_range() -> None:
    with pytest.raises(ValueError, match="between 1 and 4"):
        parse_workers("5")
    with pytest.raises(ValueError, match="between 1 and 4"):
        parse_workers("0")


def test_normalize_mnt_and_windows_paths() -> None:
    assert normalize_library_path(" /mnt/c/Users/Paulo/Music ") == Path("/mnt/c/Users/Paulo/Music")
    assert normalize_library_path(r"C:\Users\Paulo\Music") == Path("/mnt/c/Users/Paulo/Music")
    assert normalize_library_path("D:/Tunes") == Path("/mnt/d/Tunes")


def test_default_browse_dir_is_an_existing_folder() -> None:
    browse = Path(default_browse_dir())
    assert browse.is_dir()
    if Path("/mnt/c").is_dir():
        assert browse == Path("/mnt/c")


def test_progress_bar_moves_when_a_file_starts_or_finishes() -> None:
    start = PROGRESS_LINE.match("[1/2] /music/202612/first.wav (artist=-, title=-, genre=-)")
    finished = PROGRESS_LINE.match("[1/2] Finished analysis: /music/202612/first.wav")
    assert start is not None
    assert start.group(1) == "1"
    assert start.group(2) == "2"
    assert finished is not None
    assert finished.group(1) == "1"
    assert PROGRESS_LINE.match("Started analysis: /music/202612/first.wav") is None


def test_runtime_noise_hides_tensorflow_messages() -> None:
    assert is_runtime_noise("[   INFO   ] TensorflowPredict: Successfully loaded graph file")
    assert is_runtime_noise("2026-12-25 09:36:17.752932: W tensorflow/stream_executor/platform")
    assert not is_runtime_noise("  PLAN alpha.wav -> /music/Techno/alpha.wav")
    assert not is_runtime_noise("  SKIP too large to analyze safely: 130.0 MB exceeds the 50.0 MB limit")
    assert not is_runtime_noise("Summary")


def test_preview_path_leaves_audio_files_in_place(tmp_path: Path, capsys) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    techno = inbox / "alpha.mp3"
    house = inbox / "beta.flac"
    techno.write_bytes(b"techno")
    house.write_bytes(b"house")

    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91), ("Electronic---House", 0.22)],
            "beta.flac": [("Electronic---Deep House", 0.77), ("Electronic---House", 0.31)],
        }
    )
    exit_code = run_sorter(tmp_path, 0.3, dry_run=True, analyzer=analyzer)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert techno.exists()
    assert house.exists()
    assert not (tmp_path / "Techno" / "alpha.mp3").exists()
    assert not (tmp_path / "Deep House" / "beta.flac").exists()
    assert "Dry run: planned operations only" in captured.out
    assert "Workers: 1 (analyzing up to 1 tracks at a time)" in captured.out
    plans = planned_moves_from_log(captured.out)
    assert any("PLAN alpha.mp3 ->" in line for line in plans)
    assert any("PLAN beta.flac ->" in line for line in plans)
    assert "total files processed: 2" in summary_from_log(captured.out)
    assert "workers: 1" in summary_from_log(captured.out)
    assert "peak concurrent tracks: 1" in summary_from_log(captured.out)


def test_sort_path_moves_files_after_preview(tmp_path: Path) -> None:
    track = tmp_path / "alpha.mp3"
    track.write_bytes(b"techno")
    analyzer = FakeAnalyzer({"alpha.mp3": [("Electronic---Techno", 0.91)]})

    assert run_sorter(tmp_path, 0.3, dry_run=True, analyzer=analyzer) == 0
    assert track.exists()

    assert run_sorter(tmp_path, 0.3, dry_run=False, analyzer=analyzer) == 0
    assert not track.exists()
    assert (tmp_path / "Techno" / "alpha.mp3").exists()


def test_window_status_names_shared_destination(tmp_path: Path) -> None:
    first = tmp_path / "library-a"
    later = tmp_path / "library-b"
    first.mkdir()
    later.mkdir()
    (first / "alpha.mp3").write_bytes(b"techno-a")
    later_track = later / "beta.mp3"
    later_track.write_bytes(b"house-b")
    analyzer = FakeAnalyzer(
        {
            "alpha.mp3": [("Electronic---Techno", 0.91)],
            "beta.mp3": [("Electronic---Deep House", 0.77)],
        }
    )

    assert destination_status_text() == (
        "Destination: not set yet. The first successful sort remembers the chosen folder."
    )
    assert run_sorter(first, 0.3, dry_run=False, analyzer=analyzer) == 0
    assert destination_status_text(later) == f"Destination: {first.resolve()}"

    assert run_sorter(later, 0.3, dry_run=True, analyzer=analyzer) == 0
    assert later_track.exists()
    assert run_sorter(later, 0.3, dry_run=False, analyzer=analyzer) == 0
    assert not later_track.exists()
    assert (first / "Deep House" / "beta.mp3").exists()
    assert not (later / "Deep House").exists()
