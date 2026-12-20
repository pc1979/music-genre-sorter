"""Find audio files and read reference metadata."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

AUDIO_EXTENSIONS = {".mp3", ".flac", ".wav", ".aiff", ".aif"}


@dataclass(frozen=True)
class TrackMetadata:
    artist: str | None
    title: str | None
    genre: str | None


@dataclass(frozen=True)
class ScannedTrack:
    path: Path
    metadata: TrackMetadata


def is_hidden(path: Path, root: Path) -> bool:
    try:
        relative = path.resolve().relative_to(root.resolve())
    except ValueError:
        relative = path
    return any(part.startswith(".") for part in relative.parts)


def is_audio_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS


def scan_audio_files(root: Path, *, skip_hidden: bool = True) -> list[Path]:
    """Recursively collect supported audio files under root.

    Hidden files and directories are skipped. Unsupported extensions are skipped.
    Files already sitting in a subgenre folder are still returned so a re-run can
    reclassify them; the organizer later skips a move when the folder is already
    correct.
    """
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Music root does not exist or is not a directory: {root}")

    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if skip_hidden and is_hidden(path, root):
            continue
        if not is_audio_file(path):
            continue
        found.append(path)
    return found


def _first_tag(values: object) -> str | None:
    if values is None:
        return None
    if isinstance(values, (list, tuple)):
        if not values:
            return None
        values = values[0]
    text = str(values).strip()
    return text or None


def read_metadata(path: Path) -> TrackMetadata:
    """Read artist, title, and genre with mutagen for logging only."""
    try:
        from mutagen import File as MutagenFile
    except ImportError:
        return TrackMetadata(artist=None, title=None, genre=None)

    try:
        audio = MutagenFile(path, easy=True)
    except Exception:
        return TrackMetadata(artist=None, title=None, genre=None)

    if audio is None:
        return TrackMetadata(artist=None, title=None, genre=None)

    tags = getattr(audio, "tags", None) or audio
    getter = tags.get if hasattr(tags, "get") else None
    if getter is None:
        return TrackMetadata(artist=None, title=None, genre=None)

    return TrackMetadata(
        artist=_first_tag(getter("artist")),
        title=_first_tag(getter("title")),
        genre=_first_tag(getter("genre")),
    )


def scan_library(root: Path, *, skip_hidden: bool = True) -> list[ScannedTrack]:
    return [ScannedTrack(path=path, metadata=read_metadata(path)) for path in scan_audio_files(root, skip_hidden=skip_hidden)]
