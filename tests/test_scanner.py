from pathlib import Path

from music_genre_sorter.organizer import plan_move, unique_destination
from music_genre_sorter.scanner import scan_audio_files


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"audio")
    return path


def test_scanner_finds_supported_extensions_and_skips_others(tmp_path: Path) -> None:
    kept = [
        _touch(tmp_path / "a.mp3"),
        _touch(tmp_path / "nested" / "b.flac"),
        _touch(tmp_path / "c.WAV"),
        _touch(tmp_path / "d.aiff"),
        _touch(tmp_path / "e.aif"),
    ]
    _touch(tmp_path / "notes.txt")
    _touch(tmp_path / "cover.jpg")
    _touch(tmp_path / "song.ogg")
    _touch(tmp_path / ".hidden.mp3")
    _touch(tmp_path / ".secret" / "hidden.flac")

    found = scan_audio_files(tmp_path)
    assert found == sorted(path.resolve() for path in kept)


def test_scanner_skips_style_folders_and_finds_dated_incoming(tmp_path: Path) -> None:
    already = _touch(tmp_path / "Techno" / "already.mp3")
    other = _touch(tmp_path / "Other" / "low.wav")
    incoming = _touch(tmp_path / "202612" / "fresh.mp3")
    numbered = _touch(tmp_path / "01" / "batch.flac")
    found = scan_audio_files(tmp_path)
    assert already.resolve() not in found
    assert other.resolve() not in found
    assert found == sorted([incoming.resolve(), numbered.resolve()])


def test_skip_when_already_in_correct_folder(tmp_path: Path) -> None:
    source = _touch(tmp_path / "Deep House" / "track.flac")
    plan = plan_move(source, tmp_path, "Deep House")
    assert plan.action == "skip"
    assert plan.reason == "already_in_correct_folder"
    assert plan.destination == source.resolve()


def test_conflict_appends_numeric_suffix(tmp_path: Path) -> None:
    dest_dir = tmp_path / "House"
    dest_dir.mkdir()
    existing = dest_dir / "track.mp3"
    existing.write_bytes(b"old")
    (dest_dir / "track_1.mp3").write_bytes(b"older")

    resolved = unique_destination(existing)
    assert resolved == dest_dir / "track_2.mp3"

    source = _touch(tmp_path / "inbox" / "track.mp3")
    plan = plan_move(source, tmp_path, "House")
    assert plan.action == "move"
    assert plan.reason == "filename_conflict"
    assert plan.destination == dest_dir / "track_2.mp3"
    assert existing.read_bytes() == b"old"
