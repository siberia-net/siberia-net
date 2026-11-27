"""Калибровка ViT fire/smoke temperature scaling на D-Fire validation.

Fit T на test-00002 (не test-00001), оценка ECE до/после на test-00001.
Если ECE улучшается, T записывается в registry и применяется в runtime.

Usage:
  python scripts/calibrate_fire_smoke.py
"""

from __future__ import annotations

import io
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

from vision.fire_smoke import CLASSES, load_fire_smoke  # noqa: E402

VAL_PARQUET = ROOT / "data" / "benchmark" / "dfire" / "test-00002.parquet"
TEST_MANIFEST = ROOT / "benchmarks" / "manifest_dfire_multilabel_test.json"
OUT = ROOT / "benchmarks" / "results" / "fire-smoke-calibration.json"
SEED = 42


def class4(text: str) -> int:
    cs = set(int(l.split()[0]) for l in (text or "").strip().splitlines() if l.strip())
    fire, smoke = 1 in cs, 0 in cs
    return (fire and smoke) * 3 + (not fire and smoke) * 2 + (fire and not smoke) * 1


def ece(probs: np.ndarray, labels: np.ndarray, bins: int = 10) -> float:
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    acc = (pred == labels).astype(float)
    out = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(conf) if lo <= c < hi or (b == 9 and c == 1.0)]
        if idx:
            out += len(idx) / len(conf) * abs(acc[idx].mean() - conf[idx].mean())
    return round(float(out), 4)


def softmax_T(logits: np.ndarray, T: float) -> np.ndarray:
    z = logits / T
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def nll(probs: np.ndarray, labels: np.ndarray) -> float:
    return float(-np.log(np.maximum(probs[np.arange(len(labels)), labels], 1e-9)).mean())


def main() -> int:
    rng = random.Random(SEED)
    df = pd.read_parquet(VAL_PARQUET)
    buckets = {i: [] for i in range(4)}
    for row in df.itertuples(index=False):
        buckets[class4(row.label)].append(row)
    rows = []
    for cls in range(4):
        group = buckets[cls][:]
        rng.shuffle(group)
        rows.extend(group[:50])  # 200 validation images
    classifier, err = load_fire_smoke()
    if classifier is None:
        print(err)
        return 1

    val_logits, val_labels = [], []
    for row in rows:
        data = row.image["bytes"] if isinstance(row.image, dict) else row.image
        img = Image.open(io.BytesIO(data)).convert("RGB")
        pred = classifier.predict(img)
        val_logits.append(pred["logits"])
        val_labels.append(class4(row.label))
    V = np.array(val_logits, dtype=np.float64)
    vy = np.array(val_labels)

    grid = np.arange(0.5, 3.01, 0.05)
    best_T, best_nll = 1.0, 1e9
    for T in grid:
        score = nll(softmax_T(V, T), vy)
        if score < best_nll:
            best_T, best_nll = float(T), score
    probs_before = softmax_T(V, 1.0)
    probs_after = softmax_T(V, best_T)
    val_before = {"ece": ece(probs_before, vy), "nll": round(nll(probs_before, vy), 4),
                  "accuracy": round(float((probs_before.argmax(1) == vy).mean()), 4)}
    val_after = {"ece": ece(probs_after, vy), "nll": round(nll(probs_after, vy), 4),
                 "accuracy": round(float((probs_after.argmax(1) == vy).mean()), 4)}

    # test-00001
    manifest = json.loads(TEST_MANIFEST.read_text(encoding="utf-8"))
    t_logits, t_labels = [], []
    for item in manifest["items"]:
        img = Image.open(ROOT / item["file"]).convert("RGB")
        pred = classifier.predict(img)
        t_logits.append(pred["logits"])
        t_labels.append(int(item["class4"]))
    T = np.array(t_logits, dtype=np.float64)
    ty = np.array(t_labels)
    tb = softmax_T(T, 1.0)
    ta = softmax_T(T, best_T)
    test_before = {"ece": ece(tb, ty), "nll": round(nll(tb, ty), 4),
                   "accuracy": round(float((tb.argmax(1) == ty).mean()), 4)}
    test_after = {"ece": ece(ta, ty), "nll": round(nll(ta, ty), 4),
                  "accuracy": round(float((ta.argmax(1) == ty).mean()), 4)}
    result = {
        "model": classifier.model_id,
        "fit_split": "D-Fire test-00002 (200 images, 50/class)",
        "eval_split": "D-Fire test-00001 (80 images, 20/class)",
        "temperature": round(best_T, 3),
        "validation_before": val_before,
        "validation_after": val_after,
        "test_before": test_before,
        "test_after": test_after,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "note": "Temperature scaling; accuracy не меняется, меняются вероятности/ECE",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
