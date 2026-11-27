"""Сравнение независимых 4-class fire/smoke классификаторов (Apache-2.0, HF).

Модели загружаются через transformers (safetensors, trust_remote_code=False).
Это benchmark-скрипт; продуктовый runtime при подтверждении использует ONNX.

Usage:
  python scripts/benchmark_fire_smoke.py
"""

from __future__ import annotations

import gc
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import psutil
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

MANIFEST = ROOT / "benchmarks" / "manifest_dfire_4class.json"
MODELS = [
    "shawnmichael/vit-base-fire-smoke-detection-v6",
    "shawnmichael/convnext-tiny-fire-smoke-detection-v1",
    "shawnmichael/swin-fire-smoke-detection-v1",
    "shawnmichael/efficienetb2-fire-smoke-detection-v1",
]
LABELS = ["none", "fire", "smoke", "fire_and_smoke"]


def _metrics(y_true: list[int], y_pred: list[int]) -> dict:
    n = len(y_true)
    cm = [[0] * 4 for _ in range(4)]
    for t, p in zip(y_true, y_pred):
        cm[t][p] += 1
    per_class = {}
    for i in range(4):
        tp = cm[i][i]
        fp = sum(cm[j][i] for j in range(4)) - tp
        fn = sum(cm[i]) - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[LABELS[i]] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": sum(cm[i]),
        }
    accuracy = sum(cm[i][i] for i in range(4)) / n if n else 0.0
    macro_f1 = sum(per_class[l]["f1"] for l in LABELS) / 4
    # бинарная свёртка: любой fire/smoke vs none
    yb = [0 if y == 0 else 1 for y in y_true]
    pb = [0 if p == 0 else 1 for p in y_pred]
    tp = sum(1 for y, p in zip(yb, pb) if y == 1 and p == 1)
    tn = sum(1 for y, p in zip(yb, pb) if y == 0 and p == 0)
    fp = sum(1 for y, p in zip(yb, pb) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(yb, pb) if y == 1 and p == 0)
    binary = {
        "accuracy": round((tp + tn) / n, 4) if n else 0.0,
        "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
        "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0,
        "f1": round(2 * tp / (2 * tp + fp + fn), 4) if (2 * tp + fp + fn) else 0.0,
        "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
    }
    return {
        "n": n,
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": cm,
        "binary_any_hazard": binary,
    }


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = manifest["items"]
    run_id = datetime.now(timezone.utc).strftime("dfire-4class-%Y%m%d-%H%M%S")
    out_dir = ROOT / "benchmarks" / "results" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    process = psutil.Process()
    summaries = []

    for model_id in MODELS:
        print(f"== {model_id}", flush=True)
        rss0 = process.memory_info().rss
        started = time.perf_counter()
        processor = AutoImageProcessor.from_pretrained(model_id)
        model = AutoModelForImageClassification.from_pretrained(model_id).eval()
        load_ms = (time.perf_counter() - started) * 1000
        # id2label порядок должен совпадать с LABELS
        id2label = {int(k): v for k, v in model.config.id2label.items()}
        print("labels:", id2label, flush=True)
        latencies = []
        y_true, y_pred, probs_all = [], [], []
        per_image = []
        for item in items:
            img = Image.open(ROOT / item["file"]).convert("RGB")
            inputs = processor(images=img, return_tensors="pt")
            t0 = time.perf_counter()
            with torch.no_grad():
                logits = model(**inputs).logits
            latencies.append((time.perf_counter() - t0) * 1000)
            probs = torch.softmax(logits, dim=-1)[0].tolist()
            pred = int(np.argmax(probs))
            y_true.append(int(item["label"]))
            y_pred.append(pred)
            probs_all.append(probs)
            per_image.append(
                {
                    "file": item["file"],
                    "label": int(item["label"]),
                    "pred": pred,
                    "probability": round(probs[pred], 4),
                    "probs": [round(p, 4) for p in probs],
                }
            )
        rss1 = process.memory_info().rss
        metrics = _metrics(y_true, y_pred)
        # multiclass ECE (confidence = max prob)
        conf = [max(p) for p in probs_all]
        acc = [1.0 if y == p else 0.0 for y, p in zip(y_true, y_pred)]
        ece = 0.0
        for b in range(10):
            lo, hi = b / 10, (b + 1) / 10
            idx = [i for i, c in enumerate(conf) if lo <= c < hi or (b == 9 and c == 1.0)]
            if idx:
                ece += len(idx) / len(conf) * abs(sum(acc[i] for i in idx) / len(idx) - sum(conf[i] for i in idx) / len(idx))
        result = {
            "model_id": model_id,
            "run_id": run_id,
            "dataset": manifest["name"],
            "labels": id2label,
            "metrics": metrics,
            "ece": round(ece, 4),
            "latency_mean_ms": round(sum(latencies) / len(latencies), 2),
            "latency_p95_ms": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 2),
            "load_ms": round(load_ms, 1),
            "ram_delta_mb": round(max(0.0, (rss1 - rss0) / 1e6), 1),
            "per_image": per_image,
        }
        (out_dir / f"{model_id.split('/')[-1]}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary = {
            "model_id": model_id,
            "accuracy": metrics["accuracy"],
            "macro_f1": metrics["macro_f1"],
            "binary_f1": metrics["binary_any_hazard"]["f1"],
            "binary_fpr": metrics["binary_any_hazard"]["fpr"],
            "ece": result["ece"],
            "latency_p95_ms": result["latency_p95_ms"],
            "ram_delta_mb": result["ram_delta_mb"],
        }
        summaries.append(summary)
        print(summary, flush=True)
        del model, processor
        gc.collect()

    best = max(summaries, key=lambda s: (s["macro_f1"], s["binary_f1"]))
    lines = [
        f"# Fire/smoke 4-class benchmark {run_id}",
        "",
        f"Датасет: {manifest['name']} · {manifest['license']} · {manifest['counts']}",
        "",
        "Smoke benchmark; возможна утечка train/test. Не промышленная валидация.",
        "",
        "| Модель | Accuracy | Macro F1 | Binary F1 | Binary FPR | ECE | p95 | RAM Δ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['model_id'].split('/')[-1]} | {s['accuracy']:.3f} | {s['macro_f1']:.3f} | "
            f"{s['binary_f1']:.3f} | {s['binary_fpr']:.3f} | {s['ece']:.3f} | "
            f"{s['latency_p95_ms']} ms | {s['ram_delta_mb']} MB |"
        )
    lines += ["", f"**Best macro F1:** {best['model_id']}", ""]
    summary_obj = {
        "run_id": run_id,
        "dataset": manifest["name"],
        "license": manifest["license"],
        "counts": manifest["counts"],
        "models": summaries,
        "best_macro_f1": best["model_id"],
        "caveats": manifest["caveats"],
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary_obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
