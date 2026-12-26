"""Download Essentia MAEST models and classify audio into Discogs style scores."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from music_genre_sorter.discogs519_labels import DISCOGS519_LABELS

DEFAULT_CACHE_DIR = Path.home() / ".cache" / "essentia"

# Official Essentia model files. URLs were verified against essentia.upf.edu.
EMBEDDING_MODEL_NAME = "discogs-maest-30s-pw-519l-2.pb"
EMBEDDING_METADATA_NAME = "discogs-maest-30s-pw-519l-2.json"
CLASSIFIER_MODEL_NAME = "genre_discogs519-discogs-maest-30s-pw-519l-1.pb"
CLASSIFIER_METADATA_NAME = "genre_discogs519-discogs-maest-30s-pw-519l-1.json"

MODEL_FILES: tuple[tuple[str, str, int], ...] = (
    (
        EMBEDDING_MODEL_NAME,
        "https://essentia.upf.edu/models/feature-extractors/maest/discogs-maest-30s-pw-519l-2.pb",
        347_996_675,
    ),
    (
        EMBEDDING_METADATA_NAME,
        "https://essentia.upf.edu/models/feature-extractors/maest/discogs-maest-30s-pw-519l-2.json",
        23_232,
    ),
    (
        CLASSIFIER_MODEL_NAME,
        "https://essentia.upf.edu/models/classification-heads/genre_discogs519/genre_discogs519-discogs-maest-30s-pw-519l-1.pb",
        1_616_096,
    ),
    (
        CLASSIFIER_METADATA_NAME,
        "https://essentia.upf.edu/models/classification-heads/genre_discogs519/genre_discogs519-discogs-maest-30s-pw-519l-1.json",
        19_463,
    ),
)

EMBEDDING_OUTPUT = "PartitionedCall/Identity_12"
CLASSIFIER_OUTPUT = "PartitionedCall/Identity_1"
SAMPLE_RATE = 16000


class ModelDownloadError(RuntimeError):
    pass


class AnalysisError(RuntimeError):
    pass


def cache_dir(path: Path | None = None) -> Path:
    directory = Path(path) if path is not None else DEFAULT_CACHE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _format_bytes(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{num} B"


def download_file(
    url: str,
    destination: Path,
    *,
    expected_size: int | None = None,
    retries: int = 5,
    timeout: int = 60,
) -> Path:
    """Download url to destination with retries and progress output."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_size > 0:
        if expected_size is None or destination.stat().st_size == expected_size:
            print(f"Using cached model file: {destination}", file=sys.stderr)
            return destination

    last_error: Exception | None = None
    tmp_path = destination.with_suffix(destination.suffix + ".part")

    for attempt in range(1, retries + 1):
        try:
            print(
                f"Downloading {destination.name} (attempt {attempt}/{retries})\n  {url}",
                file=sys.stderr,
            )
            request = urllib.request.Request(url, headers={"User-Agent": "music-genre-sorter/1.0"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                total = int(response.headers.get("Content-Length") or 0)
                downloaded = 0
                last_print = 0.0
                with tmp_path.open("wb") as handle:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        handle.write(chunk)
                        downloaded += len(chunk)
                        now = time.monotonic()
                        if now - last_print >= 0.25 or (total and downloaded >= total):
                            if total:
                                percent = downloaded * 100 / total
                                progress = (
                                    f"\r  {_format_bytes(downloaded)} / {_format_bytes(total)}"
                                    f" ({percent:5.1f}%)"
                                )
                            else:
                                progress = f"\r  {_format_bytes(downloaded)}"
                            print(progress, end="", file=sys.stderr, flush=True)
                            last_print = now
            print(file=sys.stderr)

            size = tmp_path.stat().st_size
            if expected_size is not None and size != expected_size:
                raise ModelDownloadError(
                    f"{destination.name} has size {size}, expected {expected_size}"
                )
            if total and size != total:
                raise ModelDownloadError(
                    f"{destination.name} has size {size}, Content-Length was {total}"
                )
            tmp_path.replace(destination)
            print(f"Saved {destination} ({_format_bytes(size)})", file=sys.stderr)
            return destination
        except (urllib.error.URLError, TimeoutError, OSError, ModelDownloadError) as exc:
            last_error = exc
            if tmp_path.exists():
                tmp_path.unlink()
            if attempt < retries:
                delay = 2 ** (attempt - 1)
                print(f"Download failed: {exc}. Retrying in {delay}s...", file=sys.stderr)
                time.sleep(delay)

    raise ModelDownloadError(f"Failed to download {url}: {last_error}")


def ensure_models(cache: Path | None = None, *, force: bool = False) -> dict[str, Path]:
    directory = cache_dir(cache)
    paths: dict[str, Path] = {}
    for name, url, expected_size in MODEL_FILES:
        destination = directory / name
        if force and destination.exists():
            destination.unlink()
        paths[name] = download_file(url, destination, expected_size=expected_size)
    return paths


def load_labels(cache: Path | None = None) -> list[str]:
    metadata_path = cache_dir(cache) / CLASSIFIER_METADATA_NAME
    if metadata_path.exists():
        try:
            payload = json.loads(metadata_path.read_text(encoding="utf-8"))
            classes = payload.get("classes")
            if isinstance(classes, list) and len(classes) == 519:
                return [str(item) for item in classes]
        except (OSError, json.JSONDecodeError):
            pass
    return list(DISCOGS519_LABELS)


class MaestAnalyzer:
    """Track-level Discogs style classifier using Essentia MAEST."""

    def __init__(self, cache: Path | None = None, *, download: bool = True) -> None:
        self.cache = cache_dir(cache)
        self.labels = list(DISCOGS519_LABELS)
        self._embedding_model = None
        self._classifier = None
        if download:
            ensure_models(self.cache)
            self.labels = load_labels(self.cache)
            self._load_models()

    def load(self) -> None:
        """Load cached model files and labels into this analyzer instance."""
        if not (self.cache / EMBEDDING_MODEL_NAME).exists() or not (self.cache / CLASSIFIER_MODEL_NAME).exists():
            ensure_models(self.cache)
        self.labels = load_labels(self.cache)
        self._load_models()

    def _load_models(self) -> None:
        try:
            from essentia.standard import TensorflowPredict, TensorflowPredictMAEST
        except ImportError as exc:
            raise AnalysisError(
                "essentia-tensorflow is required for audio analysis. "
                "Install it with: pip install essentia-tensorflow"
            ) from exc

        embedding_path = self.cache / EMBEDDING_MODEL_NAME
        classifier_path = self.cache / CLASSIFIER_MODEL_NAME
        if not embedding_path.exists() or not classifier_path.exists():
            raise AnalysisError("MAEST model files are missing from the cache directory")

        self._embedding_model = TensorflowPredictMAEST(
            graphFilename=str(embedding_path),
            output=EMBEDDING_OUTPUT,
            lastPatchMode="repeat",
        )
        self._classifier = TensorflowPredict(
            graphFilename=str(classifier_path),
            inputs=["embeddings"],
            outputs=[CLASSIFIER_OUTPUT],
        )

    def analyze(self, path: Path) -> list[tuple[str, float]]:
        """Return all 519 Discogs labels ranked by descending score."""
        if self._embedding_model is None or self._classifier is None:
            self._load_models()

        try:
            import numpy as np
            from essentia import Pool
            from essentia.standard import MonoLoader
        except ImportError as exc:
            raise AnalysisError(
                "essentia-tensorflow and numpy are required for audio analysis"
            ) from exc

        try:
            audio = MonoLoader(
                filename=str(path),
                sampleRate=SAMPLE_RATE,
                resampleQuality=4,
            )()
        except Exception as exc:
            raise AnalysisError(f"Could not load audio: {path}: {exc}") from exc

        if audio is None or len(audio) == 0:
            raise AnalysisError(f"Audio file is empty: {path}")

        try:
            embeddings = self._embedding_model(audio)
            pool = Pool()
            pool.set("embeddings", embeddings)
            predictions = self._classifier(pool)[CLASSIFIER_OUTPUT]
        except Exception as exc:
            raise AnalysisError(f"MAEST inference failed for {path}: {exc}") from exc

        scores = np.asarray(predictions, dtype=np.float32)
        if scores.ndim == 0:
            raise AnalysisError(f"Unexpected prediction shape for {path}: {scores.shape}")
        if scores.ndim > 1:
            scores = scores.reshape(-1, scores.shape[-1]).mean(axis=0)
        if scores.shape[0] != len(self.labels):
            raise AnalysisError(
                f"Expected {len(self.labels)} scores, got {scores.shape[0]} for {path}"
            )

        ranked = sorted(
            ((self.labels[index], float(scores[index])) for index in range(len(self.labels))),
            key=lambda item: (-item[1], item[0]),
        )
        return ranked
