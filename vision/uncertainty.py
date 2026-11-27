"""Эвристическая оценка неопределённости бинарной классификации.

Это не калиброванная вероятность и не доверительный интервал: компонент
объединяет энтропию, отступ от порога и качество кадра. Значение 0..1, где
больше — менее надёжно.
"""

from __future__ import annotations

import math


def binary_entropy(p: float) -> float:
    p = min(1.0, max(0.0, float(p)))
    if p in (0.0, 1.0):
        return 0.0
    return -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))


def assess_multiclass_uncertainty(
    probabilities: dict[str, float] | list[float],
    *,
    quality_score: float | None = None,
    disagreement: bool = False,
) -> dict:
    values = list(probabilities.values()) if isinstance(probabilities, dict) else list(probabilities)
    values = [max(0.0, float(v)) for v in values]
    total = sum(values) or 1.0
    p = [v / total for v in values]
    n = len(p)
    entropy = 0.0
    for value in p:
        if value > 0:
            entropy -= value * math.log2(value)
    max_entropy = math.log2(n) if n > 1 else 1.0
    entropy_norm = entropy / max_entropy if max_entropy else 0.0
    ordered = sorted(p, reverse=True)
    confidence = ordered[0] if ordered else 0.0
    margin = (ordered[0] - ordered[1]) if len(ordered) > 1 else 1.0
    margin_factor = 1.0 - min(1.0, margin / 0.5)
    quality_factor = 0.5 if quality_score is None else 1.0 - float(quality_score)

    score = (
        0.45 * entropy_norm
        + 0.20 * margin_factor
        + 0.20 * quality_factor
        + 0.15 * (1.0 if disagreement else 0.0)
    )
    score = round(max(0.0, min(1.0, score)), 4)
    if score < 0.33:
        level = "low"
    elif score < 0.66:
        level = "medium"
    else:
        level = "high"
    return {
        "score": score,
        "level": level,
        "entropy": round(entropy_norm, 4),
        "confidence": round(confidence, 4),
        "margin": round(margin, 4),
        "quality_factor": round(quality_factor, 4),
        "disagreement": disagreement,
        "method": "multiclass entropy + margin + frame quality + model disagreement",
        "calibrated": False,
        "note": (
            "Эвристика, не калиброванная вероятность. Расхождение wildfire-модели "
            "и 4-class модели повышает неопределённость."
        ),
    }


def assess_uncertainty(
    probability: float,
    *,
    threshold: float = 0.5,
    quality_score: float | None = None,
) -> dict:
    p = min(1.0, max(0.0, float(probability)))
    entropy = binary_entropy(p)  # 0..1 (максимум при p=0.5)
    margin = abs(p - threshold)
    max_margin = max(threshold, 1.0 - threshold, 1e-9)
    margin_factor = 1.0 - min(1.0, margin / max_margin)
    quality_factor = 0.5 if quality_score is None else 1.0 - float(quality_score)

    score = 0.55 * entropy + 0.25 * margin_factor + 0.20 * quality_factor
    score = round(max(0.0, min(1.0, score)), 4)
    if score < 0.33:
        level = "low"
    elif score < 0.66:
        level = "medium"
    else:
        level = "high"

    return {
        "score": score,
        "level": level,
        "entropy": round(entropy, 4),
        "margin": round(margin, 4),
        "quality_factor": round(quality_factor, 4),
        "method": "normalized entropy + threshold margin + frame quality",
        "calibrated": False,
        "note": (
            "Эвристика, не калиброванная вероятность. Высокое значение означает "
            "неуверенный или некачественный кадр; требуется ручная проверка."
        ),
    }
