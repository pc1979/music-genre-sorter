"""Remove emptied dated or numbered source folders after a successful sort."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from music_genre_sorter.mapper import BUCKET_SET
from music_genre_sorter.scanner import AUDIO_EXTENSIONS, is_hidden

DATED_OR_NUMBERED = re.compile(r"^\d+$|^\d{4}[-_.]\d{2}(?:[-_.]\d{2})?$")


def is_dated_or_numbered_folder(path: Path) -> bool:
    return bool(DATED_OR_NUMBERED.fullmatch(path.name))


def folder_contains_audio(folder: Path) -> bool:
    if not folder.is_dir():
        return False
    for path in folder.rglob("*"):
        if is_hidden(path, folder):
            continue
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS:
            return True
    return False


def candidate_source_folders(scan_root: Path) -> list[Path]:
    scan_root = scan_root.resolve()
    found: list[Path] = []
    if is_dated_or_numbered_folder(scan_root):
        found.append(scan_root)
    if not scan_root.is_dir():
        return found
    for path in sorted(scan_root.rglob("*")):
        if not path.is_dir():
            continue
        if is_hidden(path, scan_root):
            continue
        if any(part in BUCKET_SET for part in path.relative_to(scan_root).parts):
            continue
        if is_dated_or_numbered_folder(path):
            found.append(path.resolve())
    # Deepest folders first so a nested numbered folder can go before its parent.
    found.sort(key=lambda item: len(item.parts), reverse=True)
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in found:
        if path not in seen:
            unique.append(path)
            seen.add(path)
    return unique


def remove_emptied_source_folders(
    scan_root: Path,
    *,
    destination: Path,
    dry_run: bool,
) -> list[Path]:
    """Delete dated or numbered source folders that no longer contain audio.

    Style folders and the remembered destination library are never removed.
    Preview / dry-run never deletes anything. A source folder stays if any audio
    file remains, including a track that failed to move.
    """
    if dry_run:
        return []

    destination = destination.resolve()
    removed: list[Path] = []
    for folder in candidate_source_folders(scan_root):
        if folder == destination:
            continue
        if folder.name in BUCKET_SET:
            continue
        if not folder.is_dir():
            continue
        if folder_contains_audio(folder):
            continue
        shutil.rmtree(folder)
        removed.append(folder)
    return removed
