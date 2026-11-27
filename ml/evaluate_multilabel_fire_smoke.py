"""Независимая оценка multi-label fire/smoke (D-Fire test-00001) vs ViT и baseline.

Train/val шард: test-00002. Evaluation: test-00001 (не использовался при обучении).
80 изображений: 20 none / fire / smoke / both.

Usage:
  python scripts/evaluate_multilabel_fire_smoke.py
"""

from __future__ import annotations

import io
import json
import random
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

from vision.classifier import WildfireClassifier  # noqa: E402
from vision.fire_smoke import load_fire_smoke  # noqa: E402

PARQUET = ROOT / "data" / "benchmark" / "dfire" / "test-00001.parquet"
MANIFEST = ROOT / "benchmarks" / "manifest_dfire_multilabel_test.json"
ONNX = ROOT / "models" / "dfire_multilabel_mobilenet.onnx"
TRAIN_META = ROOT / "benchmarks" / "results" / "dfire-multilabel-train.json"
_train_meta = json.loads(TRAIN_META.read_text(encoding="utf-8")) if TRAIN_META.exists() else {}
THRESHOLDS = (
    float(_train_meta.get("thresholds", {}).get("fire", 0.5)),
    float(_train_meta.get("thresholds", {}).get("smoke", 0.5)),
)
LABELS4 = ["none", "fire", "smoke", "fire_and_smoke"]
SEED = 42


def label_from_annotations(text: str) -> tuple[int, int]:
    classes = set()
    for line in (text or "").strip().splitlines():
        parts = line.split()
        if parts:
            classes.add(int(parts[0]))
    return int(1 in classes), int(0 in classes)


def class4(fire: int, smoke: int) -> int:
    return (fire and smoke) * 3 + (not fire and smoke) * 2 + (fire and not smoke) * 1


def load_manifest() -> dict:
    df = pd.read_parquet(PARQUET)
    buckets: dict[int, list] = defaultdict(list)
    for row in df.itertuples(index=False):
        fire, smoke = label_from_annotations(row.label)
        buckets[class4(fire, smoke)].append((row, fire, smoke))
    rng = random.Random(SEED)
    out_dir = ROOT / "data" / "benchmark" / "dfire_multilabel_test"
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for cls in range(4):
        group = buckets[cls][:]
        rng.shuffle(group)
        for row, fire, smoke in group[:20]:
            data = row.image["bytes"] if isinstance(row.image, dict) else row.image
            img = Image.open(io.BytesIO(data)).convert("RGB")
            path = out_dir / f"{cls}_{Path(row.filename).stem}.jpg"
            img.save(path, quality=92)
            items.append(
                {
                    "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "filename": row.filename,
                    "class4": cls,
                    "fire": fire,
                    "smoke": smoke,
                }
            )
    manifest = {
        "name": "dfire-test00001-multilabel",
        "source": "https://huggingface.co/datasets/badsaarow/d-fire",
        "license": "CC0-1.0 (upstream D-Fire); HF mirror does not declare a license",
        "split": "test-00001 (independent from train/val test-00002)",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": {"none": 20, "fire": 20, "smoke": 20, "fire_and_smoke": 20},
        "items": items,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def per_label_metrics(y: np.ndarray, p: np.ndarray, thresholds: tuple[float, float]) -> dict:
    pred = np.stack([(p[:, 0] >= thresholds[0]), (p[:, 1] >= thresholds[1])], axis=1)
    out = {}
    f1s = []
    for i, name in enumerate(("fire", "smoke")):
        tp = int(((pred[:, i] == 1) & (y[:, i] == 1)).sum())
        fp = int(((pred[:, i] == 1) & (y[:, i] == 0)).sum())
        fn = int(((pred[:, i] == 0) & (y[:, i] == 1)).sum())
        tn = int(((pred[:, i] == 0) & (y[:, i] == 0)).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        f1s.append(f1)
        out[name] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        }
    out["macro_f1"] = round(float(np.mean(f1s)), 4)
    out["exact_match"] = round(float((pred == y).all(axis=1).mean()), 4)
    out["hamming"] = round(float((pred != y).mean()), 4)
    yb = (y.any(axis=1)).astype(int)
    pb = (pred.any(axis=1)).astype(int)
    tp = int(((yb == 1) & (pb == 1)).sum()); tn = int(((yb == 0) & (pb == 0)).sum())
    fp = int(((yb == 0) & (pb == 1)).sum()); fn = int(((yb == 1) & (pb == 0)).sum())
    out["any_hazard"] = {
        "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
        "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0,
        "f1": round(2 * tp / (2 * tp + fp + fn), 4) if (2 * tp + fp + fn) else 0.0,
        "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
    }
    return out


def ece_binary(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    ece = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, v in enumerate(p) if lo <= v < hi or (b == 9 and v == 1.0)]
        if idx:
            ece += len(idx) / len(p) * abs(y[idx].mean() - p[idx].mean())
    return round(float(ece), 4)


def load_onnx():
    import onnxruntime as ort

    session = ort.InferenceSession(str(ONNX), providers=["CPUExecutionProvider"])
    return session


def prep_onnx(img: Image.Image) -> np.ndarray:
    img = img.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr = (arr - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array(
        [0.229, 0.224, 0.225], dtype=np.float32
    )
    return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])


def main() -> int:
    manifest = maybe = load_manifest()
    items = manifest["items"]
    paths = [ROOT / it["file"] for it in items]
    y = np.array([[it["fire"], it["smoke"]] for it in items], dtype=int)
    run_id = datetime.now(timezone.utc).strftime("dfire-multilabel-eval-%Y%m%d-%H%M%S")
    out_dir = ROOT / "benchmarks" / "results" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Multi-label ONNX
    session = load_onnx()
    input_name = session.get_inputs()[0].name
    probs = []
    latencies = []
    for path in paths:
        img = Image.open(path)
        t0 = time.perf_counter()
        logits = np.ravel(session.run(None, {input_name: prep_onnx(img)})[0])
        latencies.append((time.perf_counter() - t0) * 1000)
        probs.append(1.0 / (1.0 + np.exp(-logits)))
    probs = np.array(probs)
    ml_metrics = per_label_metrics(y, probs, THRESHOLDS)
    ml_metrics["ece_fire"] = ece_binary(y[:, 0].astype(float), probs[:, 0])
    ml_metrics["ece_smoke"] = ece_binary(y[:, 1].astype(float), probs[:, 1])
    uncertain = np.mean(
        (np.abs(probs[:, 0] - THRESHOLDS[0]) < 0.10)
        | (np.abs(probs[:, 1] - THRESHOLDS[1]) < 0.10)
    )

    # 2. ViT 4-class on same images
    vit, err = load_fire_smoke()
    vit_metrics = None
    if vit:
        vp = []
        vlat = []
        for path in paths:
            img = Image.open(path)
            t0 = time.perf_counter()
            pred = vit.predict(img)
            vlat.append((time.perf_counter() - t0) * 1000)
            pr = pred["probabilities"]
            vp.append([pr["fire"] + pr["fire_and_smoke"], pr["smoke"] + pr["fire_and_smoke"]])
        vprobs = np.array(vp)
        vit_metrics = per_label_metrics(y, vprobs, (0.5, 0.5))
        vit_metrics["ece_fire"] = ece_binary(y[:, 0].astype(float), vprobs[:, 0])
        vit_metrics["ece_smoke"] = ece_binary(y[:, 1].astype(float), vprobs[:, 1])
        vit_metrics["latency_mean_ms"] = round(float(np.mean(vlat)), 1)
        vit_metrics["latency_p95_ms"] = round(float(np.percentile(vlat, 95)), 1)

    # 3. baseline binary
    baseline = WildfireClassifier()
    bp = []
    for path in paths:
        bp.append(baseline.predict(Image.open(path))["probability"])
    bp = np.array(bp)
    yb = y.any(axis=1).astype(int)
    pbp = (bp >= 0.5).astype(int)
    tp = int(((yb == 1) & (pbp == 1)).sum()); tn = int(((yb == 0) & (pbp == 0)).sum())
    fp = int(((yb == 0) & (pbp == 1)).sum()); fn = int(((yb == 1) & (pbp == 0)).sum())
    baseline_metrics = {
        "accuracy": round(float((yb == pbp).mean()), 4),
        "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
        "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0,
        "f1": round(2 * tp / (2 * tp + fp + fn), 4) if (2 * tp + fp + fn) else 0.0,
        "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
    }

    result = {
        "run_id": run_id,
        "manifest": str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "dataset": manifest["name"],
        "counts": manifest["counts"],
        "thresholds": {"fire": THRESHOLDS[0], "smoke": THRESHOLDS[1]},
        "multilabel": {
            "metrics": ml_metrics,
            "latency_mean_ms": round(float(np.mean(latencies)), 2),
            "latency_p95_ms": round(float(np.percentile(latencies, 95)), 2),
            "model_bytes": ONNX.stat().st_size,
            "uncertain_share": round(float(uncertain), 4),
        },
        "vit": vit_metrics,
        "baseline_binary": baseline_metrics,
        "notes": [
            "test-00001 independent from train/val test-00002",
            "thresholds tuned on validation test-00002, not on this test",
            "multi-label: fire and smoke are independent labels",
        ],
    }
    (out_dir / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        f"# Multi-label vs ViT vs baseline {run_id}",
        "",
        f"D-Fire test-00001, {len(items)} изображений (20/класс). Thresholds: fire {THRESHOLDS[0]}, smoke {THRESHOLDS[1]}.",
        "",
        "| Модель | Fire F1 | Smoke F1 | Macro F1 | Any-hazard F1 | FPR | ECE fire/smoke | p95 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    def row(name, m, p95, ece):
        return (
            f"| {name} | {m['fire']['f1']:.3f} | {m['smoke']['f1']:.3f} | {m['macro_f1']:.3f} | "
            f"{m['any_hazard']['f1']:.3f} | {m['any_hazard']['fpr']:.3f} | {ece} | {p95} |"
        )
    lines.append(row("Multi-label MobileNetV3", ml_metrics, f"{result['multilabel']['latency_p95_ms']} ms", f"{ml_metrics['ece_fire']}/{ml_metrics['ece_smoke']}"))
    if vit_metrics:
        lines.append(row("ViT 4-class", vit_metrics, f"{vit_metrics['latency_p95_ms']} ms", f"{vit_metrics['ece_fire']}/{vit_metrics['ece_smoke']}"))
    lines += ["", f"Baseline binary: F1 {baseline_metrics['f1']:.3f}, FPR {baseline_metrics['fpr']:.3f}", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps(result, ensure_ascii=False, indent=2)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
