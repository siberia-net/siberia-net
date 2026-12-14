"""Режим «Объекты»: локальный COCO-детектор для отдельных гражданских фото.

Модуль связывает лабораторный YOLOS-tiny (app/lab/detector.py) с общим
контрактом FrameAnalysis и архивом. Никаких геометок, идентификации людей,
трекинга или управления техникой здесь нет.
"""

from __future__ import annotations

import hashlib
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from kardon.core.schemas import Detection, FrameAnalysis, ModelInfo
from kardon.vision.pipeline import load_frame

from .detector import LICENSE, TARGET_CLASSES, load_detector

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_THRESHOLD = 0.85
MODEL_ID = "hustvl/yolos-tiny"

DEMO_CANDIDATES = (
    ROOT / "static" / "media" / "objects-street.webp",
    ROOT / "frontend" / "public" / "media" / "objects-street.webp",
    ROOT / "data" / "samples" / "objects-street.webp",
)

LIMITATIONS = (
    "Детектор YOLOS-tiny обучен на COCO и различает только человека, автомобиль, "
    "грузовик, автобус, мотоцикл и велосипед. Остальные классы не выводятся.",
    "Уверенность относится к отдельной рамке, а не к сцене целиком.",
    "Режим предназначен для отдельных гражданских фотографий: без геометок, "
    "идентификации людей, трекинга и видео.",
)

_detector_lock = threading.Lock()
_detectors: dict[float, object] = {}


class ObjectsModelUnavailable(RuntimeError):
    """ONNX-веса COCO-детектора отсутствуют или не загрузились."""


def _detector(threshold: float):
    with _detector_lock:
        cached = _detectors.get(threshold)
        if cached is not None:
            return cached
        try:
            detector = load_detector("yolos-tiny", threshold=threshold)
        except Exception as exc:  # pragma: no cover - зависит от окружения
            raise ObjectsModelUnavailable(str(exc)) from exc
        _detectors[threshold] = detector
        return detector


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def demo_source() -> Path | None:
    return next((path for path in DEMO_CANDIDATES if path.exists()), None)


def analyze_objects(
    path: str | Path,
    *,
    source_id: str = "offline-photo",
    threshold: float = DEFAULT_THRESHOLD,
    origin: str = "inference",
    persist: bool = True,
    db_path: str | Path | None = None,
) -> FrameAnalysis:
    """Разметить отдельное фото рамками людей и транспорта.

    Ошибки чтения файла и недоступной модели поднимаются наверх разными
    исключениями, чтобы API мог показать понятный статус.
    """
    from kardon.core import storage

    path = Path(path)
    image = load_frame(path)  # ValueError для повреждённого/неподдерживаемого файла
    detector = _detector(threshold)
    started = datetime.now(timezone.utc)
    analysis_id = f"SBN-{started.strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:4].upper()}"

    try:
        result = detector.predict(image)
    except Exception as exc:  # pragma: no cover - зависит от окружения
        raise RuntimeError(f"object detector failed: {exc}") from exc

    info = detector.info()
    detections = [
        Detection(
            class_name=det.class_name,
            confidence=float(det.confidence),
            x1=float(det.x1),
            y1=float(det.y1),
            x2=float(det.x2),
            y2=float(det.y2),
        )
        for det in result["detections"]
    ]
    counts = {name: int(result["counts"].get(name, 0)) for name in TARGET_CLASSES}
    confidence = max((det.confidence for det in detections), default=None)

    analysis = FrameAnalysis(
        analysis_id=analysis_id,
        created_at=started.isoformat(timespec="seconds"),
        source_id=source_id,
        image_path=str(path),
        image_sha256=_sha256(path),
        width=image.width,
        height=image.height,
        category="objects",
        confidence=confidence,
        status="complete",
        model=ModelInfo(
            model_id=str(info.get("model_id") or MODEL_ID),
            fingerprint=str(info.get("sha256") or ""),
            architecture="YOLOS-tiny (COCO)",
            license=str(info.get("license") or LICENSE),
            task="detection",
            localization="bbox",
            threshold=float(info.get("threshold") or threshold),
            runtime=str(info.get("runtime") or "onnxruntime-cpu"),
        ),
        detections=detections,
        quality={},
        components={
            "objects": {
                "model_id": str(info.get("model_id") or MODEL_ID),
                "classes": list(TARGET_CLASSES),
                "threshold": float(threshold),
                "latency_ms": result.get("latency_ms"),
                "counts": counts,
                "findings": len(detections),
            }
        },
        limitations=list(LIMITATIONS),
        warnings=(
            ["Подготовленный пример: фотография Wikimedia Commons (CC0). "
             "Рамки — фактический вывод локального детектора, а не ручная разметка."]
            if origin == "demo"
            else []
        ),
        origin=origin,
    )
    if persist:
        storage.save(analysis, db_path=db_path)
    return analysis


__all__ = [
    "DEMO_CANDIDATES",
    "DEFAULT_THRESHOLD",
    "LIMITATIONS",
    "ObjectsModelUnavailable",
    "analyze_objects",
    "demo_source",
]
