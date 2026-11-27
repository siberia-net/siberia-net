"""Оценка open-vocabulary детектора Grounding DINO на D-Fire bbox.

Classes: fire, smoke (text prompt "fire. smoke."). 5 изображений каждого класса
(20 всего) из manifest_dfire_4class. Это smoke benchmark, не промышленная
валидация. Grounding DINO tiny — Apache-2.0, torch CPU.

Usage:
  python scripts/evaluate_fire_smoke_detector.py
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import psutil
import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
MANIFEST = ROOT / "benchmarks" / "manifest_dfire_4class.json"
MODEL_ID = "IDEA-Research/grounding-dino-tiny"
PER_CLASS = 5
PROMPT = "fire. smoke."


def iou_xyxy(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, x2 - x1), max(0.0, y2 - y1)
    inter = iw * ih
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def ap_at_iou(records: list[dict], iou_thr: float) -> float:
    """records: image, class, score, box; gt: list of boxes per image/class."""
    preds = sorted(records, key=lambda r: r["score"], reverse=True)
    used: dict[tuple, set] = {}
    tp, fp = [], []
    for p in preds:
        key = (p["image"], p["class"])
        gts = p["gt_boxes"]
        used.setdefault(key, set())
        best_iou, best_idx = 0.0, -1
        for i, gt in enumerate(gts):
            if i in used[key]:
                continue
            v = iou_xyxy(p["box"], gt)
            if v > best_iou:
                best_iou, best_idx = v, i
        if best_iou >= iou_thr and best_idx >= 0:
            used[key].add(best_idx)
            tp.append(1)
            fp.append(0)
        else:
            tp.append(0)
            fp.append(1)
    if not tp:
        return 0.0
    tp_c = np.cumsum(tp)
    fp_c = np.cumsum(fp)
    precision = tp_c / np.maximum(tp_c + fp_c, 1e-9)
    recall = tp_c / max(1, sum(len(v) for v in used.values()) + sum(
        1 for p in preds if p["class"] not in ("fire", "smoke")
    ))
    # recall denominator = total GT, передаётся отдельно; используем поле total_gt
    total_gt = records[0].get("total_gt", 0) if records else 0
    recall = tp_c / max(1, total_gt)
    ap = 0.0
    for t in np.linspace(0, 1, 101):
        p = float(precision[recall >= t].max()) if np.any(recall >= t) else 0.0
        ap += p / 101
    return round(float(ap), 4)


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_class: dict[int, list] = {0: [], 1: [], 2: [], 3: []}
    for item in manifest["items"]:
        by_class[item["label"]].append(item)
    selected = []
    for label in range(4):
        selected.extend(by_class[label][:PER_CLASS])
    print(f"images={len(selected)}", flush=True)

    process = psutil.Process()
    rss0 = process.memory_info().rss
    load_started = time.perf_counter()
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL_ID).eval()
    load_ms = (time.perf_counter() - load_started) * 1000

    records = []
    latencies = []
    per_image = []
    total_gt = {"fire": 0, "smoke": 0}
    for item in selected:
        img = Image.open(ROOT / item["file"]).convert("RGB")
        w, h = item["width"], item["height"]
        gt = {"fire": [], "smoke": []}
        for cls, cx, cy, bw, bh in item["boxes"]:
            x1, y1 = (cx - bw / 2) * w, (cy - bh / 2) * h
            x2, y2 = (cx + bw / 2) * w, (cy + bh / 2) * h
            name = "smoke" if cls == 0 else "fire"
            gt[name].append([x1, y1, x2, y2])
            total_gt[name] += 1
        inputs = processor(images=img, text=PROMPT, return_tensors="pt")
        t0 = time.perf_counter()
        with torch.no_grad():
            outputs = model(**inputs)
        latencies.append((time.perf_counter() - t0) * 1000)
        result = processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            threshold=0.25,
            text_threshold=0.25,
            target_sizes=[img.size[::-1]],
        )[0]
        labels = result.get("text_labels", result["labels"])
        local = []
        for score, label, box in zip(result["scores"], labels, result["boxes"]):
            name = None
            if "fire" in str(label):
                name = "fire"
            elif "smoke" in str(label):
                name = "smoke"
            if name is None:
                continue
            b = [float(v) for v in box.tolist()]
            local.append({"class": name, "score": float(score), "box": b})
            records.append(
                {
                    "image": item["file"],
                    "class": name,
                    "score": float(score),
                    "box": b,
                    "gt_boxes": gt[name],
                    "total_gt": total_gt[name],
                }
            )
        per_image.append(
            {
                "file": item["file"],
                "label": item["label"],
                "gt": {k: len(v) for k, v in gt.items()},
                "pred": local,
            }
        )
        print(f"{item['file']} gt={ {k:len(v) for k,v in gt.items()} } pred={len(local)}", flush=True)

    # AP needs total GT per class; пересчитываем с финальными total_gt
    results = {}
    for name in ("fire", "smoke"):
        recs = [r for r in records if r["class"] == name]
        for r in recs:
            r["total_gt"] = total_gt[name]
        ap50 = ap_at_iou(recs, 0.5) if recs else 0.0
        aps = [ap_at_iou(recs, t) for t in np.arange(0.5, 0.96, 0.05)] if recs else [0.0]
        results[name] = {
            "ap50": ap50,
            "ap50_95": round(float(np.mean(aps)), 4),
            "predictions": len(recs),
            "gt": total_gt[name],
        }
    # FPR на none-изображениях
    none_images = [x for x in per_image if x["label"] == 0]
    fp_images = sum(1 for x in none_images if x["pred"])
    result = {
        "model": MODEL_ID,
        "license": "Apache-2.0",
        "prompt": PROMPT,
        "threshold": 0.25,
        "images": len(selected),
        "per_class": results,
        "false_positive_images": f"{fp_images}/{len(none_images)}",
        "latency_mean_ms": round(float(np.mean(latencies)), 1),
        "latency_p95_ms": round(float(np.percentile(latencies, 95)), 1),
        "load_ms": round(load_ms, 1),
        "ram_delta_mb": round(max(0, (process.memory_info().rss - rss0) / 1e6), 1),
        "caveats": [
            "smoke benchmark: 5 изображений на класс",
            "Grounding DINO tiny работает на CPU ~9 с/кадр",
            "порог 0.25 фиксирован, не подбирался на test",
        ],
    }
    run_id = datetime.now(timezone.utc).strftime("fire-smoke-detector-%Y%m%d-%H%M%S")
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        f"# Grounding DINO fire/smoke bbox {run_id}",
        "",
        f"Модель: {MODEL_ID} (Apache-2.0), prompt `{PROMPT}`, threshold 0.25.",
        f"Изображений: {len(selected)} (5/класс). Latency: {result['latency_mean_ms']} ms mean / {result['latency_p95_ms']} ms p95.",
        "",
        "| Класс | AP@50 | AP@50:95 | GT | Pred |",
        "|---|---:|---:|---:|---:|",
    ]
    for name in ("fire", "smoke"):
        r = results[name]
        lines.append(f"| {name} | {r['ap50']:.3f} | {r['ap50_95']:.3f} | {r['gt']} | {r['predictions']} |")
    lines += ["", f"False-positive images: {result['false_positive_images']}", ""]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
