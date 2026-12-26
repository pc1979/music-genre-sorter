from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_destination_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    state = tmp_path / "_sorter_state" / "destination.json"
    monkeypatch.setenv("MUSIC_GENRE_SORTER_STATE", str(state))
    return state
