"""Offline analysis pipeline: classifier -> vegetation indices -> optional bbox -> store.

The default ML path uses the Apache-2.0 PyroVision wildfire classifier.
The YOLO adapter in `vision/detector.py` is experimental and disabled by default
because the brief's recommended weights were verified to mislabel fire as person
(docs/RESEARCH.md §5). Set SIBERIA_ENABLE_BBOX=1 only for experiments.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

import storage
from vision.annotate import annotate
from vision.classifier import load_classifier
from vision.vegetation import analyze_vegetation

ROOT = Path(__file__).resolve().parents[1]
ANNOTATED_DIR = ROOT / "data" / "annotated"
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

BASE_LIMITATIONS = [
    "Офлайн-анализ отдельного кадра; это не видеоаналитика и не работа в реальном времени.",
    "Прототип не управляет БПЛА, не содержит роевой логики и не принимает полётных решений.",
    "Трекинг людей и транспорта исключён; классы person/vehicle/timber_truck/elephant "
    "не используются и в отчёт не попадают.",
    "ML-модель даёт вероятность wildfire по всему кадру и не локализует очаг; "
    "огонь и дым не разделяются.",
    "Отсутствие сигнала не доказывает отсутствие пожара: кадр может быть "
    "неинформативным, а модель имеет ограниченную точность.",
    "Индексная оценка растительности не является агрономическим диагнозом.",
]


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
    enable_bbox: bool | None = None,
) -> dict:
    path = Path(path)
    img = load_frame(path)
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    analysis_id = (
        f"img_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    )
    sha = _sha256_file(path)
    warnings: list[str] = []
    limitations = list(BASE_LIMITATIONS)

    classifier, clf_err = _cached_classifier()
    classification: dict = {}
    model_available = False
    if classifier is not None:
        if threshold is not None:
            classifier.threshold = float(threshold)
        try:
            classification = classifier.predict(img)
            model_available = True
        except Exception as exc:
            warnings.append(f"classifier inference failed: {exc.__class__.__name__}: {exc}")
    else:
        warnings.append(
            f"ML-модель недоступна ({clf_err}); выполнен только индексный анализ. "
            "Запустите: python scripts/fetch_model.py"
        )

    detections: list[dict] = []
    bbox_enabled = (
        enable_bbox if enable_bbox is not None else os.environ.get("SIBERIA_ENABLE_BBOX") == "1"
    )
    if bbox_enabled:
        try:
            from vision.detector import load_detector

            detector, det_err = load_detector()
            if detector is None:
                warnings.append(f"bbox-адаптер недоступен: {det_err}")
            else:
                detections = [d.__dict__ for d in detector.detect(img)]
                warnings.append(
                    "BBOX-адаптер включён экспериментально: рекомендованная брифом модель "
                    "проверена и признана непригодной (см. docs/RESEARCH.md §5)."
                )
        except Exception as exc:
            warnings.append(f"bbox-адаптер упал: {exc.__class__.__name__}: {exc}")

    vegetation = analyze_vegetation(img)
    annotation_path = None
    if detections:
        ANNOTATED_DIR.mkdir(parents=True, exist_ok=True)
        from schemas import Detection

        annotation_path = annotate(
            img,
            [Detection(**d) for d in detections],
            ANNOTATED_DIR / f"{analysis_id}.jpg",
        )

    probability = classification.get("probability") if classification else None
    max_conf = max((d["confidence"] for d in detections), default=None)

    result = {
        "analysis_id": analysis_id,
        "created_at": created,
        "image_path": str(path),
        "image_sha256": sha,
        "width": img.width,
        "height": img.height,
        "source_id": source_id,
        "lat": lat,
        "lon": lon,
        "classification": classification,
        "detections": detections,
        "max_confidence": probability if probability is not None else max_conf,
        "model_available": model_available,
        "model": classifier.info()["model_id"] if classifier is not None else None,
        "vegetation": vegetation,
        "quality": vegetation.get("quality", {}),
        "annotation_path": annotation_path,
        "limitations": limitations,
        "warnings": warnings,
    }
    if persist:
        storage.save(result, db_path=db_path)
    return result


def analyze_folder(
    folder: str | Path, *, db_path: str | Path | None = None, threshold: float | None = None
) -> list[dict]:
    folder = Path(folder)
    out = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            try:
                out.append(analyze_image(path, threshold=threshold, db_path=db_path))
            except ValueError as exc:
                out.append({"image_path": str(path), "error": str(exc)})
    return out


def available_suffixes() -> set[str]:
    return set(ALLOWED_SUFFIXES)


def results_db_path() -> str:
    return os.environ.get("SIBERIA_RESULTS_DB", str(storage.DEFAULT_DB))
