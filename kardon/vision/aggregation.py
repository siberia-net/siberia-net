"""Result Aggregation: независимые компоненты → единый FrameAnalysis.

Компоненты не каскадируются: классификатор не отбрасывает кадр, а только даёт
вероятность; качество и растительность считаются всегда. 4-class fire/smoke
компонент может уточнить категорию, но при низкой уверенности или расхождении
с wildfire-моделью результат помечается `uncertain`.
"""

from __future__ import annotations

from kardon.core.schemas import FrameAnalysis, ModelInfo
from kardon.vision.uncertainty import assess_multiclass_uncertainty, assess_uncertainty

AGGREGATION_VERSION = "1.2"
ANALYSIS_LOGIC_VERSION = "2.1"
FIRE_SMOKE_MIN_CONFIDENCE = 0.50
FIRE_SMOKE_MIN_MARGIN = 0.10
BASELINE_HIGH = 0.65
BASELINE_LOW = 0.35


def aggregate(
    *,
    analysis_id: str,
    created_at: str,
    source_id: str,
    image_path: str,
    image_sha256: str,
    width: int,
    height: int,
    prediction: dict | None,
    fire_smoke: dict | None,
    model: ModelInfo,
    vegetation: dict,
    warnings: list[str],
    limitations: list[str],
    analysis_key: str = "",
    detections: list | None = None,
    annotation_path: str | None = None,
    detector: dict | None = None,
    lat: float | None = None,
    lon: float | None = None,
    vegetation_only: bool = False,
) -> FrameAnalysis:
    quality = dict(vegetation.get("quality") or {})
    probability = prediction.get("probability") if prediction else None
    threshold = (
        float(prediction.get("threshold"))
        if prediction and prediction.get("threshold") is not None
        else (model.threshold or 0.5)
    )

    disagreement = False
    uncertain = False
    category = "unavailable"
    confidence: float | None = None
    uncertainty: dict = {}

    if vegetation_only:
        category = "vegetation"
        status = "complete"
        confidence = None
        uncertainty = {}
    elif fire_smoke is not None:
        fs_class = str(fire_smoke.get("class") or "none")
        confidence = float(fire_smoke.get("confidence") or 0.0)
        margin = float(fire_smoke.get("margin") or 0.0)
        if probability is not None:
            if fs_class == "none" and float(probability) >= BASELINE_HIGH:
                disagreement = True
            if fs_class != "none" and float(probability) <= BASELINE_LOW:
                disagreement = True
        uncertain = confidence < FIRE_SMOKE_MIN_CONFIDENCE or margin < FIRE_SMOKE_MIN_MARGIN or disagreement
        category = "uncertain" if uncertain else str(fire_smoke.get("category") or "clear")
        uncertainty = assess_multiclass_uncertainty(
            fire_smoke.get("probabilities") or {},
            quality_score=quality.get("score"),
            disagreement=disagreement,
        )
    elif probability is not None:
        category = "wildfire" if float(probability) >= threshold else "clear"
        confidence = float(probability)
        uncertainty = assess_uncertainty(
            float(probability), threshold=threshold, quality_score=quality.get("score")
        )
    else:
        status = "partial"

    if vegetation_only:
        status = "complete"
    elif category == "unavailable":
        status = "partial"
    elif fire_smoke is not None or probability is not None:
        status = "complete"
    else:
        status = "partial"

    components = {
        "schema": f"components/{AGGREGATION_VERSION}",
        "quality": {
            "status": "ok",
            "score": quality.get("score"),
            "method": quality.get("method"),
        },
        "classification": {
            "status": "ok" if probability is not None else "unavailable",
            "model_id": model.model_id,
            "version": model.version,
            "fingerprint": model.fingerprint[:16],
            "probability": probability,
            "threshold": threshold,
            "localization": "none",
        },
        "fire_smoke": {
            "status": "ok" if fire_smoke is not None else "unavailable",
            "model_id": (fire_smoke or {}).get("model_id"),
            "version": (fire_smoke or {}).get("version"),
            "fingerprint": ((fire_smoke or {}).get("fingerprint") or "")[:16],
            "class": (fire_smoke or {}).get("class"),
            "confidence": (fire_smoke or {}).get("confidence"),
            "margin": (fire_smoke or {}).get("margin"),
            "probabilities": (fire_smoke or {}).get("probabilities"),
            "license": (fire_smoke or {}).get("license"),
            "localization": "none",
        },
        "decision": {
            "status": "ok",
            "uncertain": uncertain,
            "disagreement": disagreement,
            "rule": (
                "RGB vegetation indices only (ExG/VARI/GLI); no fire or object model, not an agronomic diagnosis"
                if vegetation_only
                else "4-class fire/smoke + wildfire baseline; uncertain if confidence<0.50, "
                "margin<0.10, or models disagree"
            ),
        },
        "vegetation": {
            "status": "ok",
            "method": vegetation.get("method"),
            "vegetation_fraction": vegetation.get("vegetation_fraction"),
            "semantic_fraction": vegetation.get("semantic_fraction"),
        },
        "localization": {
            "status": "ok" if detections else ("unavailable" if detector is None else "empty"),
            "boxes": len(detections or []),
            "model_id": (detector or {}).get("model_id"),
            "license": (detector or {}).get("license"),
            "metrics": (detector or {}).get("metrics"),
        },
        "uncertainty": {
            "status": "ok" if uncertainty else "unavailable",
            "score": uncertainty.get("score"),
            "level": uncertainty.get("level"),
            "method": uncertainty.get("method"),
            "calibrated": False,
        },
        "aggregation": {"status": "ok", "version": AGGREGATION_VERSION},
    }

    return FrameAnalysis(
        analysis_id=analysis_id,
        created_at=created_at,
        source_id=source_id,
        image_path=image_path,
        image_sha256=image_sha256,
        width=width,
        height=height,
        category=category,
        confidence=round(float(confidence), 4) if confidence is not None else None,
        status=status,
        model=model,
        detections=list(detections or []),
        vegetation=vegetation,
        quality=quality,
        uncertainty=uncertainty,
        components=components,
        annotation_path=annotation_path,
        lat=lat,
        lon=lon,
        limitations=limitations,
        warnings=warnings,
        meta={"analysis_key": analysis_key} if analysis_key else {},
    )
