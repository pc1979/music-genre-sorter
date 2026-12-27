"""Analyze several tracks at a time with a capped worker count."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Protocol

DEFAULT_WORKERS = 1
MIN_WORKERS = 1
MAX_WORKERS = 4


class Analyzer(Protocol):
    def analyze(self, path: Path) -> list[tuple[str, float]]:
        ...


def validate_workers(value: int) -> int:
    """Return a worker count inside the safe range, or raise ValueError."""
    if value < MIN_WORKERS or value > MAX_WORKERS:
        raise ValueError(
            f"workers must be between {MIN_WORKERS} and {MAX_WORKERS}. "
            "Each worker loads the MAEST model and a higher number can exhaust memory."
        )
    return value


class AnalyzerPool:
    """Hand each in-flight track its own analyzer so models are not shared."""

    def __init__(self, analyzers: Sequence[Analyzer]) -> None:
        if not analyzers:
            raise ValueError("at least one analyzer is required")
        self._available: queue.Queue[Analyzer] = queue.Queue()
        for analyzer in analyzers:
            self._available.put(analyzer)

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        analyzer = self._available.get()
        try:
            return analyzer.analyze(path)
        finally:
            self._available.put(analyzer)


def analyze_tracks(
    paths: Sequence[Path],
    analyzers: Sequence[Analyzer],
    *,
    workers: int,
    on_start: Callable[[Path, int], None] | None = None,
    on_finish: Callable[[Path, int], None] | None = None,
) -> tuple[list[list[tuple[str, float]] | BaseException], int]:
    """Classify every path, keeping original order.

    Returns the per-path ranked scores (or the exception from that track) and
    the peak number of tracks that were being analyzed at the same time.
    One track failure is stored and does not stop the other tracks.
    """
    workers = validate_workers(workers)
    if not paths:
        return [], 0

    pool = AnalyzerPool(analyzers)
    outcomes: list[list[tuple[str, float]] | BaseException] = [RuntimeError("unfinished")] * len(paths)
    in_flight = 0
    peak = 0
    finished = 0
    lock = threading.Lock()

    def run_one(index: int, path: Path) -> tuple[int, list[tuple[str, float]] | BaseException]:
        nonlocal in_flight, peak, finished
        with lock:
            in_flight += 1
            peak = max(peak, in_flight)
            current = in_flight
        if on_start is not None:
            on_start(path, current)
        try:
            ranked = pool.analyze(path)
            result: list[tuple[str, float]] | BaseException = ranked
        except Exception as exc:
            result = exc
        with lock:
            in_flight -= 1
            finished += 1
            done = finished
        if on_finish is not None:
            on_finish(path, done)
        return index, result

    worker_count = min(workers, len(paths), len(analyzers))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [executor.submit(run_one, index, path) for index, path in enumerate(paths)]
        for future in as_completed(futures):
            index, result = future.result()
            outcomes[index] = result
    return outcomes, peak
