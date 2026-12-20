"""Plan and apply moves into subgenre folders without deleting or overwriting."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from music_genre_sorter.mapper import BUCKET_SET


@dataclass(frozen=True)
class MovePlan:
    source: Path
    destination: Path
    bucket: str
    action: str
    reason: str


def bucket_directory(root: Path, bucket: str) -> Path:
    if bucket not in BUCKET_SET:
        raise ValueError(f"Unknown bucket: {bucket}")
    return root / bucket


def already_in_correct_folder(source: Path, root: Path, bucket: str) -> bool:
    return source.parent.resolve() == bucket_directory(root, bucket).resolve()


def unique_destination(destination: Path) -> Path:
    """Return destination, or the same name with a numeric suffix if it exists."""
    if not destination.exists():
        return destination
    stem = destination.stem
    suffix = destination.suffix
    parent = destination.parent
    index = 1
    while True:
        candidate = parent / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def plan_move(source: Path, root: Path, bucket: str) -> MovePlan:
    source = source.resolve()
    root = root.resolve()
    dest_dir = bucket_directory(root, bucket)

    if already_in_correct_folder(source, root, bucket):
        return MovePlan(
            source=source,
            destination=source,
            bucket=bucket,
            action="skip",
            reason="already_in_correct_folder",
        )

    planned = dest_dir / source.name
    destination = unique_destination(planned)
    reason = "filename_conflict" if destination != planned else "move"
    return MovePlan(
        source=source,
        destination=destination,
        bucket=bucket,
        action="move",
        reason=reason,
    )


def apply_move(plan: MovePlan, *, dry_run: bool = False) -> MovePlan:
    if plan.action == "skip" or dry_run:
        return plan
    plan.destination.parent.mkdir(parents=True, exist_ok=True)
    if plan.destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {plan.destination}")
    shutil.move(str(plan.source), str(plan.destination))
    return plan
