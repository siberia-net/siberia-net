"""Офлайн-пайплайн: кадр -> классификатор wildfire -> растительность -> FrameAnalysis.

Детекция с локализацией (bbox) в текущем контуре отсутствует: проверенные
open-source детекторы fire/smoke либо AGPL, либо показали непригодное качество
(docs/RESEARCH.md §9). Поэтому результат честно помечается как классификация
всего кадра, без вымышленных рамок.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

import storage
from schemas import FrameAnalysis, ModelInfo
from vision.classifier import load_classifier
from vision.vegetation import analyze_vegetation

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

BASE_LIMITATIONS = [
    "Офлайн-анализ отдельного кадра; это не видеоаналитика и не работа в реальном времени.",
    "Прототип не управляет БПЛА, не содержит роевой логики и не принимает полётных решений.",
    "Трекинг людей и транспорта исключён; классы person/vehicle/timber_truck/elephant "
    "не используются и в отчёт не попадают.",
    "ML-модель классифицирует весь кадр и не локализует очаг; огонь и дым не разделяются.",
    "Отсутствие сигнала не доказывает отсутствие пожара: кадр может быть "
    "неинформативным, а модель имеет ограниченную точность.",
    "Индексная оценка растительности не является агрономическим диагнозом.",
]

MODEL_UNAVAILABLE_LIMITATION = (
    "ML-модель недоступна: результат содержит только индексную оценку и не "
    "является заключением о пожаре."
)


@lru_cache(maxsize=1)
def _cached_classifier():
    return load_classifier()


def reset_model_cache() -> None:
    _cached_classifier.cache_clear()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def load_frame(path: str | Path) -> Image.Image:
    path = Path(path)
    if path.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ValueError(f"unsupported image type: {path.suffix}")
    try:
        img = Image.open(path)
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"cannot read image: {path.name}: {exc}") from exc


def analyze_image(
    path: str | Path,
    *,
    source_id: str = "offline-frame",
    lat: float | None = None,
    lon: float | None = None,
    threshold: float | None = None,
    persist: bool = True,
    db_path: str | Path | None = None,
) -> FrameAnalysis:
    path = Path(path)
    img = load_frame(path)
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    analysis_id = (
        f"SBN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    )
    sha = _sha256_file(path)
    warnings: list[str] = []
    limitations = list(BASE_LIMITATIONS)

    classifier, clf_err = _cached_classifier()
    confidence: float | None = None
    category = "unavailable"
    status = "partial"
    model = ModelInfo()
    if classifier is not None:
        if threshold is not None:
            classifier.threshold = float(threshold)
        try:
            prediction = classifier.predict(img)
            info = classifier.info()
            model = ModelInfo(
                model_id=str(info["model_id"]),
                version=str(info.get("version") or ""),
                license=str(info["license"]),
                task="classification",
                localization="none",
                threshold=float(prediction["threshold"]),
                runtime="onnxruntime-cpu",
            )
            confidence = float(prediction["probability"])
            category = "wildfire" if prediction["label"] == "wildfire" else "clear"
            status = "complete"
            warnings.append(
                "Классификация не даёт координат очага; для локализации нужна "
                "валидированная модель детекции (сейчас BLOCKED)."
            )
        except Exception as exc:
            warnings.append(f"classifier inference failed: {exc.__class__.__name__}: {exc}")
    else:
        warnings.append(
            f"ML-модель недоступна ({clf_err}); выполнен только индексный анализ. "
            "Запустите: python scripts/fetch_model.py"
        )
        limitations.append(MODEL_UNAVAILABLE_LIMITATION)

    vegetation = analyze_vegetation(img)
    analysis = FrameAnalysis(
        analysis_id=analysis_id,
        created_at=created,
        source_id=source_id,
        image_path=str(path),
        image_sha256=sha,
        width=img.width,
        height=img.height,
        category=category,
        confidence=round(confidence, 4) if confidence is not None else None,
        status=status,
        model=model,
        detections=[],
        vegetation=vegetation,
        quality=dict(vegetation.get("quality") or {}),
        annotation_path=None,
        lat=lat,
        lon=lon,
        limitations=limitations,
        warnings=warnings,
    )
    if persist:
        storage.save(analysis, db_path=db_path)
    return analysis


def analyze_folder(folder: str | Path, *, db_path: str | Path | None = None) -> list[FrameAnalysis]:
    folder = Path(folder)
    results: list[FrameAnalysis] = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            results.append(analyze_image(path, db_path=db_path))
    return results


def available_suffixes() -> set[str]:
    return set(ALLOWED_SUFFIXES)


def results_db_path() -> str:
    import os

    return os.environ.get("SIBERIA_RESULTS_DB", str(storage.DEFAULT_DB))
