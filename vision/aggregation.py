"""Result Aggregation: независимые компоненты → единый FrameAnalysis.

Компоненты не каскадируются: классификатор не отбрасывает кадр, а только даёт
вероятность; качество и растительность считаются всегда. Ошибка одного
компонента не мешает остальным.
"""

from __future__ import annotations

from schemas import FrameAnalysis, ModelInfo
from vision.uncertainty import assess_uncertainty

AGGREGATION_VERSION = "1.0"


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
    model: ModelInfo,
    vegetation: dict,
    warnings: list[str],
    limitations: list[str],
    lat: float | None = None,
    lon: float | None = None,
) -> FrameAnalysis:
    quality = dict(vegetation.get("quality") or {})
    probability = prediction.get("probability") if prediction else None
    threshold = (
        float(prediction.get("threshold"))
        if prediction and prediction.get("threshold") is not None
        else (model.threshold or 0.5)
    )
    uncertainty = (
        assess_uncertainty(
            float(probability),
            threshold=threshold,
            quality_score=quality.get("score"),
        )
        if probability is not None
        else {}
    )

    if probability is None:
        category = "unavailable"
        status = "partial"
    else:
        category = "wildfire" if probability >= threshold else "clear"
        status = "complete"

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
        "vegetation": {
            "status": "ok",
            "method": vegetation.get("method"),
            "vegetation_fraction": vegetation.get("vegetation_fraction"),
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
        confidence=round(float(probability), 4) if probability is not None else None,
        status=status,
        model=model,
        detections=[],
        vegetation=vegetation,
        quality=quality,
        uncertainty=uncertainty,
        components=components,
        annotation_path=None,
        lat=lat,
        lon=lon,
        limitations=limitations,
        warnings=warnings,
    )
