from pathlib import Path

from music_genre_sorter.destination import (
    destination_status_text,
    load_destination,
    remember_destination,
    resolve_sort_destination,
    state_path,
)


def test_first_library_is_used_until_a_destination_is_remembered(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    destination, remembered = resolve_sort_destination(library)
    assert remembered is False
    assert destination == library.resolve()
    assert load_destination() is None
    assert "remembered after the first successful sort" in destination_status_text(library)


def test_remembered_destination_is_reused_for_later_folders(tmp_path: Path) -> None:
    first = tmp_path / "first"
    later = tmp_path / "later"
    first.mkdir()
    later.mkdir()
    remember_destination(first)
    destination, remembered = resolve_sort_destination(later)
    assert remembered is True
    assert destination == first.resolve()
    assert load_destination() == first.resolve()
    assert destination_status_text(later) == f"Destination: {first.resolve()}"
    assert state_path().is_file()
