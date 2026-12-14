"""Воспроизводимая оценка моделей классификации на манифесте изображений."""

from __future__ import annotations

import gc
import json
import math
import time
from pathlib import Path

import psutil
from PIL import Image

from kardon.vision.classifier import WildfireClassifier

ROOT = Path(__file__).resolve().parents[2]


def _wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def binary_metrics(y_true: list[int], probabilities: list[float], threshold: float) -> dict:
    preds = [1 if p >= threshold else 0 for p in probabilities]
    tp = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 1)
    tn = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 0)
    fp = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 0)
    n = len(y_true)
    accuracy = (tp + tn) / n if n else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    ci_low, ci_high = _wilson_ci(tp + tn, n)
    brier = sum((p - y) ** 2 for y, p in zip(y_true, probabilities)) / n if n else 0.0
    return {
        "threshold": threshold,
        "n": n,
        "positives": sum(y_true),
        "negatives": n - sum(y_true),
        "confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "accuracy": round(accuracy, 4),
        "accuracy_ci95": [round(ci_low, 4), round(ci_high, 4)],
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "specificity": round(specificity, 4),
        "brier": round(brier, 4),
    }


def expected_calibration_error(
    y_true: list[int], probabilities: list[float], bins: int = 10
) -> float:
    if not y_true:
        return 0.0
    total = len(y_true)
    ece = 0.0
    for i in range(bins):
        low, high = i / bins, (i + 1) / bins
        idx = [
            j
            for j, p in enumerate(probabilities)
            if (low <= p < high) or (i == bins - 1 and p == 1.0)
        ]
        if not idx:
            continue
        avg_conf = sum(probabilities[j] for j in idx) / len(idx)
        avg_acc = sum(y_true[j] for j in idx) / len(idx)
        ece += (len(idx) / total) * abs(avg_acc - avg_conf)
    return round(ece, 4)


def load_manifest(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not data.get("items"):
        raise ValueError("manifest has no items")
    return data


def evaluate_model(
    model_id: str,
    manifest_path: str | Path,
    *,
    threshold: float = 0.5,
) -> dict:
    manifest = load_manifest(manifest_path)
    items = manifest["items"]
    process = psutil.Process()
    rss_before = process.memory_info().rss
    loaded = time.perf_counter()
    classifier = WildfireClassifier(model_id=model_id)
    load_ms = (time.perf_counter() - loaded) * 1000
    rss_loaded = process.memory_info().rss

    # прогрев
    for item in items[: min(3, len(items))]:
        with Image.open(ROOT / item["file"]) as img:
            classifier.predict(img, threshold=threshold)

    y_true: list[int] = []
    probabilities: list[float] = []
    latencies: list[float] = []
    per_image: list[dict] = []
    for item in items:
        with Image.open(ROOT / item["file"]) as img:
            prediction = classifier.predict(img, threshold=threshold)
        y = int(item["label"])
        p = float(prediction["probability"])
        y_true.append(y)
        probabilities.append(p)
        latencies.append(float(prediction["latency_ms"]))
        per_image.append(
            {
                "row_idx": item["row_idx"],
                "label": y,
                "probability": p,
                "predicted": 1 if p >= threshold else 0,
                "latency_ms": prediction["latency_ms"],
            }
        )

    rss_after = process.memory_info().rss
    metrics = binary_metrics(y_true, probabilities, threshold)
    metrics["ece"] = expected_calibration_error(y_true, probabilities)
    metrics["threshold_sensitivity"] = {
        str(t): {
            "accuracy": binary_metrics(y_true, probabilities, t)["accuracy"],
            "precision": binary_metrics(y_true, probabilities, t)["precision"],
            "recall": binary_metrics(y_true, probabilities, t)["recall"],
            "f1": binary_metrics(y_true, probabilities, t)["f1"],
        }
        for t in (0.3, 0.5, 0.7)
    }
    latencies_sorted = sorted(latencies)
    p95_index = min(len(latencies_sorted) - 1, int(round(0.95 * (len(latencies_sorted) - 1))))
    result = {
        "model": classifier.info(),
        "dataset": {
            "name": manifest["name"],
            "source": manifest["source"],
            "license": manifest["license"],
            "split": manifest["split"],
            "counts": manifest["counts"],
            "caveats": manifest.get("caveats", []),
        },
        "runtime": {
            "load_ms": round(load_ms, 1),
            "latency_mean_ms": round(sum(latencies) / len(latencies), 2),
            "latency_p95_ms": round(latencies_sorted[p95_index], 2),
            "model_size_mb": classifier.info()["size_mb"],
            "ram_before_mb": round(rss_before / 1e6, 1),
            "ram_after_load_mb": round(rss_loaded / 1e6, 1),
            "ram_after_inference_mb": round(rss_after / 1e6, 1),
            "ram_delta_mb": round(max(0.0, (rss_after - rss_before) / 1e6), 1),
            "vram_mb": None,
            "provider": "CPUExecutionProvider",
        },
        "metrics": metrics,
        "per_image": per_image,
    }
    del classifier
    gc.collect()
    return result
