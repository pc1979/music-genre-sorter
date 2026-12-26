"""Remember the library folder that holds the shared subgenre folders."""

from __future__ import annotations

import json
import os
from pathlib import Path

STATE_ENV = "MUSIC_GENRE_SORTER_STATE"


def state_path() -> Path:
    override = os.environ.get(STATE_ENV)
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".config"
    return base / "music-genre-sorter" / "destination.json"


def load_destination() -> Path | None:
    path = state_path()
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    raw = payload.get("destination") if isinstance(payload, dict) else None
    if not isinstance(raw, str) or not raw.strip():
        return None
    return Path(raw).expanduser().resolve()


def remember_destination(destination: Path) -> Path:
    resolved = destination.expanduser().resolve()
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps({"destination": str(resolved)}, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return resolved


def resolve_sort_destination(scan_root: Path) -> tuple[Path, bool]:
    """Return the folder that should hold subgenre buckets.

    The first successful sort remembers the chosen library folder. Later sorts
    reuse that folder even when a different music folder is scanned.
    """
    remembered = load_destination()
    if remembered is not None:
        return remembered, True
    return scan_root.expanduser().resolve(), False


def destination_status_text(scan_root: Path | None = None) -> str:
    remembered = load_destination()
    if remembered is not None:
        return f"Destination: {remembered}"
    if scan_root is not None:
        return f"Destination: {scan_root} (remembered after the first successful sort)"
    return "Destination: not set yet. The first successful sort remembers the chosen folder."
