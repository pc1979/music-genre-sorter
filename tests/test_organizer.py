from pathlib import Path

from music_genre_sorter.organizer import apply_move, plan_move


def test_apply_move_never_overwrites(tmp_path: Path) -> None:
    source = tmp_path / "song.mp3"
    source.write_bytes(b"new")
    dest_dir = tmp_path / "Trance"
    dest_dir.mkdir()
    existing = dest_dir / "song.mp3"
    existing.write_bytes(b"keep-me")

    plan = plan_move(source, tmp_path, "Trance")
    apply_move(plan, dry_run=False)

    assert existing.read_bytes() == b"keep-me"
    assert plan.destination == dest_dir / "song_1.mp3"
    assert plan.destination.read_bytes() == b"new"
    assert not source.exists()


def test_dry_run_does_not_move(tmp_path: Path) -> None:
    source = tmp_path / "song.mp3"
    source.write_bytes(b"stay")
    plan = plan_move(source, tmp_path, "Trance")
    apply_move(plan, dry_run=True)
    assert source.exists()
    assert not (tmp_path / "Trance" / "song.mp3").exists()
