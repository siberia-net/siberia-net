"""Confidence calibration and honest confidence wording for local ML models.

Softmax scores from a neural network are not guaranteed probabilities of a
correct answer. This module provides deterministic, dependency-free tools used
both by the training/evaluation scripts and by the runtime leaf diagnosis:

- multiclass NLL, Brier score and equal-width ECE;
- Temperature Scaling fitted on a validation split;
- selective classification (coverage vs accuracy at a confidence threshold);
- a small vocabulary of confidence bands for the user interface.

Calibration changes confidence only, never the predicted class. It must be
fitted on validation data and reported on a separate test split.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

# Thresholds used by the product wording. They are not universal constants:
# they were chosen from PlantDoc validation/test selective-accuracy tables and
# can be revisited when a new model is evaluated (see docs/agro/ML_EVALUATION.md).
HIGH_CONFIDENCE = 0.70
LOW_CONFIDENCE = 0.55


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    scaled = np.asarray(logits, dtype=np.float64) / max(float(temperature), 1e-6)
    shifted = scaled - scaled.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def nll(probabilities: np.ndarray, labels: np.ndarray) -> float:
    chosen = probabilities[np.arange(len(labels)), labels]
    return float(-np.mean(np.log(np.clip(chosen, 1e-12, 1.0))))


def brier(probabilities: np.ndarray, labels: np.ndarray) -> float:
    one_hot = np.zeros_like(probabilities)
    one_hot[np.arange(len(labels)), labels] = 1.0
    return float(np.mean(np.sum((probabilities - one_hot) ** 2, axis=1)))


def reliability(probabilities: np.ndarray, labels: np.ndarray, bins: int = 10) -> dict[str, Any]:
    confidence = probabilities.max(axis=1)
    correct = (probabilities.argmax(axis=1) == labels).astype(float)
    rows: list[dict[str, Any]] = []
    ece = 0.0
    for index in range(bins):
        low = index / bins
        high = (index + 1) / bins
        if index == bins - 1:
            mask = (confidence >= low) & (confidence <= high)
        else:
            mask = (confidence >= low) & (confidence < high)
        count = int(mask.sum())
        if not count:
            continue
        mean_conf = float(confidence[mask].mean())
        accuracy = float(correct[mask].mean())
        ece += count / len(labels) * abs(mean_conf - accuracy)
        rows.append(
            {
                "low": round(low, 2),
                "high": round(high, 2),
                "images": count,
                "confidence": round(mean_conf, 4),
                "accuracy": round(accuracy, 4),
            }
        )
    return {"ece": round(ece, 4), "bins": rows}


def selective(
    probabilities: np.ndarray,
    labels: np.ndarray,
    thresholds: tuple[float, ...] = (0.5, 0.55, 0.6, 0.7, 0.8, 0.9),
) -> list[dict[str, Any]]:
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    rows: list[dict[str, Any]] = []
    for threshold in thresholds:
        mask = confidence >= threshold
        covered = int(mask.sum())
        rows.append(
            {
                "threshold": threshold,
                "coverage": round(covered / len(labels), 4) if len(labels) else 0.0,
                "accepted": covered,
                "accuracy": round(float(correct[mask].mean()), 4) if covered else None,
                "abstained": int(len(labels) - covered),
            }
        )
    return rows


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    """Golden-section search for the temperature that minimizes validation NLL."""
    low, high = math.log(0.3), math.log(5.0)
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    c = high - ratio * (high - low)
    d = low + ratio * (high - low)
    fc = nll(softmax(logits, math.exp(c)), labels)
    fd = nll(softmax(logits, math.exp(d)), labels)
    for _ in range(80):
        if fc < fd:
            high, d, fd = d, c, fc
            c = high - ratio * (high - low)
            fc = nll(softmax(logits, math.exp(c)), labels)
        else:
            low, c, fc = c, d, fd
            d = low + ratio * (high - low)
            fd = nll(softmax(logits, math.exp(d)), labels)
    return float(round(math.exp((low + high) / 2.0), 4))


def model_metrics(probabilities: np.ndarray, labels: np.ndarray) -> dict[str, Any]:
    predicted = probabilities.argmax(axis=1)
    return {
        "accuracy": round(float((predicted == labels).mean()), 4),
        "nll": round(nll(probabilities, labels), 4),
        "brier": round(brier(probabilities, labels), 4),
        "mean_confidence": round(float(probabilities.max(axis=1).mean()), 4),
        "ece": reliability(probabilities, labels),
        "selective": selective(probabilities, labels),
    }


def guidance(confidence: float, *, calibrated: bool = False,
             calibration: dict[str, Any] | None = None) -> dict[str, Any]:
    """Human-readable confidence band. Never turns a prediction into a diagnosis."""
    value = max(0.0, min(1.0, float(confidence)))
    if value < LOW_CONFIDENCE:
        band = "low"
        title = "Недостаточно уверенный результат"
        summary = (
            "Модель плохо различает возможные классы на этом снимке. "
            "Проверьте фото вручную: возможен нерезкий кадр, необычный фон или редкий признак."
        )
        needs_review = True
    elif value < HIGH_CONFIDENCE:
        band = "medium"
        title = "Предположение модели"
        summary = (
            "Уверенность недостаточна для автоматического вывода. "
            "Сверьте результат с растением в поле и подтвердите или исправьте его."
        )
        needs_review = True
    else:
        band = "high"
        title = "Более уверенное предположение"
        summary = (
            "Модель уверенно выделила этот класс среди известных ей. "
            "На полевых фотографиях возможны ошибки между похожими болезнями, поэтому проверка специалиста обязательна."
        )
        needs_review = True
    result: dict[str, Any] = {
        "band": band,
        "title": title,
        "summary": summary,
        "needs_review": needs_review,
        "specialist_review_required": True,
        "reliable": band == "high",
        "thresholds": {"low": LOW_CONFIDENCE, "high": HIGH_CONFIDENCE},
    }
    if calibrated:
        test = (calibration or {}).get("test") or {}
        result["calibrated"] = True
        result["method"] = (calibration or {}).get("method") or "temperature_scaling"
        result["temperature"] = (calibration or {}).get("temperature")
        if test.get("accuracy") is not None:
            result["field_accuracy"] = test.get("accuracy")
        if test.get("ece_after") is not None:
            result["ece_after"] = test.get("ece_after")
        for row in test.get("band_accuracy") or []:
            if isinstance(row, dict) and row.get("band") == band:
                result["empirical"] = {
                    "accuracy": row.get("accuracy"),
                    "images": row.get("images"),
                    "coverage": row.get("coverage"),
                    "errors": row.get("errors"),
                    "source": "independent_test",
                }
                if row.get("accuracy") is not None and row.get("images"):
                    result["summary"] = (
                        f"{summary} На независимом тесте в этой полосе уверенности точность "
                        f"{round(float(row['accuracy']) * 100)}% ({row['images']} фото)."
                    )
                break
    else:
        result["calibrated"] = False
    return result
