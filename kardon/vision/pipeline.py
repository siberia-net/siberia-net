"""Офлайн-пайплайн: кадр → классификатор wildfire → растительность → FrameAnalysis.

Классификатор выбирается из `models/registry.json`; по умолчанию — baseline
PyroVision RexNet1.0x. Локализация (bbox) не выполняется: проверенные детекторы
отклонены (docs/RESEARCH.md §9). Результат агрегируется в единый FrameAnalysis.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from kardon.core import storage
from kardon.core.schemas import FrameAnalysis, ModelInfo
from kardon.vision import model_registry
from kardon.vision.aggregation import aggregate
from kardon.vision.annotate import annotate
from kardon.vision.classifier import load_classifier
from kardon.vision.fire_detector import load_fire_detector
from kardon.vision.fire_smoke import load_fire_smoke
from kardon.vision.vegetation import analyze_vegetation

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

BASE_LIMITATIONS = [
    "Офлайн-анализ отдельного кадра; это не видеоаналитика и не работа в реальном времени.",
    "Прототип не управляет БПЛА, не содержит роевой логики и не принимает полётных решений.",
    "Трекинг людей и транспорта исключён; классы person/vehicle/timber_truck/elephant "
    "не используются и в отчёт не попадают.",
    "Классификатор оценивает кадр целиком; рамки, если они есть, строит отдельный "
    "учебный детектор, и они не меняют заключение классификатора.",
    "Огонь и дым различаются 4-class моделью, но вероятности относятся ко всему "
    "кадру; слабый дым, ночные кадры и блики — типичные источники ошибок.",
    "Отсутствие сигнала не доказывает отсутствие пожара: кадр может быть "
    "неинформативным, а модель имеет ограниченную точность.",
    "Индексная оценка растительности не является агрономическим диагнозом.",
    "Оценка неопределённости — эвристика (энтропия, отступ от порога, качество кадра), "
    "а не калиброванный доверительный интервал.",
]

VEGETATION_ONLY_LIMITATIONS = [
    "Режим «Растительность» считает только RGB-индексы ExG, VARI, GLI: это не NDVI, не мультиспектральные данные и не диагноз болезней.",
    "Доли и индексы зависят от освещения, баланса белого, камеры и фона; сравнивать кадры и съёмки можно только при сопоставимых условиях.",
    "Почва, сухая растительность, тени и постройки влияют на долю ExG; проверяйте маску и исходный кадр.",
    "Результат является наблюдением, а не измерением физиологии растения; для агрономического решения нужна наземная проверка.",
    "Оценка качества кадра — эвристика по резкости, контрасту и экспозиции, а не калиброванный доверительный интервал.",
]

MODEL_UNAVAILABLE_LIMITATION = (
    "ML-модель недоступна: результат содержит только индексную оценку и не "
    "является заключением о пожаре."
)

DETECTOR_LIMITATION = (
    "Рамки огня/дыма — учебный детектор на D-Fire (CC0), обученный в этом "
    "репозитории; это не сертифицированная система пожаротушения. "
    "Результат зависит от ракурса, дыма и освещения."
)


@lru_cache(maxsize=2)
def _cached_classifier(model_id: str):
    return load_classifier(model_id)


@lru_cache(maxsize=1)
def _cached_fire_smoke():
    return load_fire_smoke()


@lru_cache(maxsize=1)
def _cached_fire_detector():
    return load_fire_detector()


@lru_cache(maxsize=1)
def _detector_sha() -> str:
    detector, _ = _cached_fire_detector()
    if detector is None:
        return "none"
    return _sha256_file(detector.model_path)


@lru_cache(maxsize=2)
def _cached_segmenter(model_path: str | None = None):
    from kardon.vision.segmentation import load_segmenter

    return load_segmenter(model_path)


def reset_model_cache() -> None:
    _cached_classifier.cache_clear()
    _cached_fire_smoke.cache_clear()
    _cached_fire_detector.cache_clear()
    _cached_segmenter.cache_clear()
    _detector_sha.cache_clear()


def analysis_config_key(
    *,
    threshold: float = 0.5,
    use_fire_smoke: bool = True,
    use_fire_detector: bool = True,
    model_id: str | None = None,
    fire_smoke_threshold: float = 0.5,
    vegetation_only: bool = False,
) -> str:
    """Ключ конфигурации анализа: модели, веса, пороги, T, препроцессинг, логика."""
    from kardon.vision.aggregation import ANALYSIS_LOGIC_VERSION

    registry = model_registry.load_registry()
    parts = [f"logic={ANALYSIS_LOGIC_VERSION}"]
    if vegetation_only:
        parts.append("mode=vegetation_only")
    try:
        base = model_registry.get_model(model_id or registry["default_model_id"])
        parts += [
            base["model_id"],
            base["weights_sha256"],
            f"threshold={threshold:.4f}",
            "prep=" + json.dumps(base.get("preprocessing") or {}, sort_keys=True),
        ]
    except model_registry.RegistryError:
        parts += ["baseline", "unknown", f"threshold={threshold:.4f}"]
    if use_fire_smoke:
        fs_id = registry.get("default_fire_smoke_model_id")
        if fs_id:
            try:
                fs = model_registry.get_model(fs_id)
                if model_registry.weights_present(fs):
                    temperature = (fs.get("calibration") or {}).get("temperature", 1.0)
                    parts += [
                        fs["model_id"],
                        fs["weights_sha256"],
                        f"temperature={float(temperature):.4f}",
                        f"fs_threshold={fire_smoke_threshold:.4f}",
                        "prep=" + json.dumps(fs.get("preprocessing") or {}, sort_keys=True),
                    ]
            except model_registry.RegistryError:
                pass
    if use_fire_detector:
        detector, _ = _cached_fire_detector()
        if detector is not None:
            parts += [
                "detector=dfire-fasterrcnn-mobilenetv3",
                _detector_sha(),
                f"det_conf={detector.conf:.4f}",
            ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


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
    model_id: str | None = None,
    use_fire_smoke: bool = True,
    use_fire_detector: bool = True,
    use_semantic_vegetation: bool = False,
    segmentation_model: str | Path | None = None,
    persist: bool = True,
    db_path: str | Path | None = None,
    vegetation_only: bool = False,
) -> FrameAnalysis:
    path = Path(path)
    img = load_frame(path)
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    analysis_id = (
        f"SBN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    )
    sha = _sha256_file(path)
    warnings: list[str] = []
    limitations = list(VEGETATION_ONLY_LIMITATIONS if vegetation_only else BASE_LIMITATIONS)

    if vegetation_only:
        selected_id = "rgb-vegetation-indices"
    else:
        try:
            selected_id = model_id or model_registry.default_model_id()
        except model_registry.RegistryError:
            selected_id = "pyronear/rexnet1_0x"

    classifier, clf_err = (None, "vegetation-only mode") if vegetation_only else _cached_classifier(selected_id)
    prediction: dict | None = None
    model = ModelInfo(
        model_id="rgb-vegetation-indices",
        version="2.1",
        architecture="ExG / VARI / GLI",
        license="KARDON local",
        task="classification",
        localization="none",
        threshold=None,
        runtime="pillow-numpy",
    ) if vegetation_only else ModelInfo()
    if classifier is not None:
        try:
            prediction = classifier.predict(img, threshold=threshold)
            info = classifier.info()
            model = ModelInfo(
                model_id=str(info["model_id"]),
                version=str(info.get("version") or ""),
                fingerprint=str(info.get("fingerprint") or ""),
                architecture=str(info.get("architecture") or ""),
                license=str(info["license"]),
                task="classification",
                localization="none",
                threshold=float(prediction["threshold"]),
                runtime="onnxruntime-cpu",
            )
            warnings.append(
                "Baseline-классификатор оценивает кадр целиком и не даёт координат; "
                "рамки, если они есть, строит отдельный учебный детектор."
            )
        except Exception as exc:
            warnings.append(f"classifier inference failed: {exc.__class__.__name__}: {exc}")
    elif not vegetation_only:
        warnings.append(
            f"ML-модель недоступна ({clf_err}); выполнен только индексный анализ. "
            "Запустите: python scripts/fetch_model.py --all"
        )
        limitations.append(MODEL_UNAVAILABLE_LIMITATION)

    fire_smoke: dict | None = None
    if use_fire_smoke and not vegetation_only:
        fs_classifier, fs_err = _cached_fire_smoke()
        if fs_classifier is not None:
            try:
                fire_smoke = fs_classifier.predict(img)
                limitations.append(
                    "4-class fire/smoke — независимая ViT-модель (Apache-2.0): "
                    "smoke benchmark, возможна утечка train/test; результат не является "
                    "операционным заключением и не локализует очаг."
                )
            except Exception as exc:
                warnings.append(f"fire/smoke inference failed: {exc.__class__.__name__}: {exc}")
        else:
            warnings.append(f"4-class fire/smoke недоступен: {fs_err}")

    actual_threshold = (
        float(prediction["threshold"]) if prediction is not None else float(threshold or 0.5)
    )
    config_key = analysis_config_key(
        threshold=actual_threshold,
        use_fire_smoke=use_fire_smoke and not vegetation_only,
        use_fire_detector=use_fire_detector and not vegetation_only,
        model_id=selected_id,
        vegetation_only=vegetation_only,
    )

    detections = []
    annotation_path: str | None = None
    detector_info: dict | None = None
    if use_fire_detector and not vegetation_only:
        detector, det_err = _cached_fire_detector()
        if detector is not None:
            try:
                detections = detector.detect(img)
                detector_info = detector.info()
                if detections:
                    annotation_path = f"data/annotated/{analysis_id}.jpg"
                    annotate(img, detections, DATA / annotation_path.removeprefix("data/"))
                limitations.append(DETECTOR_LIMITATION)
            except Exception as exc:
                warnings.append(f"fire/smoke detector failed: {exc.__class__.__name__}: {exc}")
        else:
            warnings.append(f"Детектор огня/дыма недоступен: {det_err}")

    mask_rel = f"data/masks/{analysis_id}.png"
    vegetation = analyze_vegetation(img, mask_path=DATA / mask_rel.removeprefix("data/"))
    vegetation["mask_path"] = mask_rel
    if use_semantic_vegetation:
        segmenter, seg_err = _cached_segmenter(
            str(segmentation_model) if segmentation_model else None
        )
        if segmenter is not None:
            try:
                semantic_mask = f"data/masks/{analysis_id}-semantic.jpg"
                vegetation["semantic"] = segmenter.predict(img, DATA / semantic_mask.removeprefix("data/"))
                vegetation["semantic"]["mask_path"] = semantic_mask
                vegetation["semantic_fraction"] = vegetation["semantic"]["vegetation_fraction"]
            except Exception as exc:
                warnings.append(f"semantic vegetation failed: {exc.__class__.__name__}: {exc}")
        elif seg_err:
            warnings.append(f"Семантическая сегментация недоступна: {seg_err}")

    analysis = aggregate(
        analysis_id=analysis_id,
        created_at=created,
        source_id=source_id,
        image_path=str(path),
        image_sha256=sha,
        width=img.width,
        height=img.height,
        prediction=prediction,
        fire_smoke=fire_smoke,
        model=model,
        vegetation=vegetation,
        warnings=warnings,
        limitations=limitations,
        analysis_key=config_key,
        detections=detections,
        annotation_path=annotation_path,
        detector=detector_info,
        lat=lat,
        lon=lon,
        vegetation_only=vegetation_only,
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

    return (
        os.environ.get("KARDON_RESULTS_DB")
        or os.environ.get("SIBERIA_RESULTS_DB")
        or str(storage.DEFAULT_DB)
    )
