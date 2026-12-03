"""Evaluate the trained LR-ASPP candidate on the VegAnn grouped split.

Loads best.pt, tunes the probability threshold on validation only (by micro
Dice, same grid as evaluate.py), then reports the untouched test metrics,
latency percentiles and worst frames, and diffs against the stored DeepLabV3
report when it is present.

Research-only. Example:
  .venv-gpu\\Scripts\\python.exe ml/experiments/vegann/evaluate_lraspp.py
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import Frames, best_threshold, evaluate as evaluate_sets, metrics  # noqa: E402
from train import ROOT  # noqa: E402
from train_lraspp import build_model  # noqa: E402

DEFAULT_RUN = r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run"
DEFAULT_OUT = r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-eval"
DEEPLAB_REPORT = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-eval\eval-report.json")

# Fallback copy of the established DeepLabV3-MobileNetV3 test metrics.
DEEPLAB_FALLBACK = {
    "iou_mean": 0.7468, "dice_mean": 0.8392,
    "iou_micro": 0.8199, "dice_micro": 0.9010,
    "tp": 44556378, "fp": 4966209, "fn": 4821543,
}


@torch.no_grad()
def probabilities(model: torch.nn.Module, rows: list[dict], device: torch.device):
    loader = DataLoader(Frames(rows), batch_size=4, shuffle=False, num_workers=0)
    probs: list[np.ndarray] = []
    truths: list[np.ndarray] = []
    images: list[np.ndarray] = []
    model.eval()
    for pixels, truth, raw in loader:
        pixels = pixels.to(device)
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            logits = model(pixels)["out"]
        probs.extend(torch.sigmoid(logits.float()).squeeze(1).cpu().numpy())
        truths.extend(truth.squeeze(1).numpy() >= 0.5)
        images.extend(raw.numpy())
    return probs, truths, images


@torch.no_grad()
def latency(probs_model: torch.nn.Module, sample: torch.Tensor, device: torch.device, frames: int = 30) -> dict:
    model = probs_model
    model.eval()
    for _ in range(5):
        model(sample)
    if device.type == "cuda":
        torch.cuda.synchronize()
    samples_ms: list[float] = []
    for _ in range(frames):
        if device.type == "cuda":
            torch.cuda.synchronize()
        started = time.perf_counter()
        model(sample)
        if device.type == "cuda":
            torch.cuda.synchronize()
        samples_ms.append((time.perf_counter() - started) * 1000)
    values = np.asarray(samples_ms)
    return {
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "mean_ms": float(values.mean()),
        "frames": frames,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=DEFAULT_RUN)
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()
    run = Path(args.run)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    val_rows = [row for row in rows if row["split"] == "val"]
    test_rows = [row for row in rows if row["split"] == "test"]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model = build_model(pretrained=False).to(device)
    checkpoint = torch.load(run / "best.pt", map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    val_probs, val_truth, _ = probabilities(model, val_rows, device)
    threshold, val_dice = best_threshold(val_probs, val_truth)
    test_probs, test_truth, _ = probabilities(model, test_rows, device)
    neural = evaluate_sets(test_probs, test_truth, threshold)

    sample = torch.stack([Frames([test_rows[0]])[0][0]]).to(device)
    gpu_latency = latency(model, sample, device)

    per_frame = [
        {"id": row["id"], "image": row["image"], "metrics": metrics(prob >= threshold, truth)}
        for row, prob, truth in zip(test_rows, test_probs, test_truth)
    ]
    per_frame.sort(key=lambda item: item["metrics"]["iou"])

    reference = DEEPLAB_FALLBACK
    reference_source = "inline fallback (established DeepLabV3 numbers)"
    if DEEPLAB_REPORT.exists():
        stored = json.loads(DEEPLAB_REPORT.read_text(encoding="utf-8"))
        if "neural" in stored:
            reference = stored["neural"]
            reference_source = str(DEEPLAB_REPORT)

    result = {
        "run": str(run),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "checkpoint_epoch": checkpoint.get("epoch"),
        "val_frames": len(val_rows),
        "test_frames": len(test_rows),
        "threshold": threshold,
        "val_dice_micro": val_dice,
        "neural": neural,
        "deeplab_reference": {key: reference[key] for key in ("iou_mean", "dice_mean", "iou_micro", "dice_micro")},
        "deeplab_reference_source": reference_source,
        "delta_vs_deeplab": {
            "iou_mean": neural["iou_mean"] - reference["iou_mean"],
            "dice_mean": neural["dice_mean"] - reference["dice_mean"],
            "iou_micro": neural["iou_micro"] - reference["iou_micro"],
            "dice_micro": neural["dice_micro"] - reference["dice_micro"],
        },
        "torch_latency": gpu_latency,
        "worst_frames": per_frame[:8],
        "best_frames": per_frame[-5:],
    }
    (out / "eval-report-lraspp.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    delta = result["delta_vs_deeplab"]
    lines = [
        "# LR-ASPP vs DeepLabV3 (VegAnn grouped split)",
        "",
        f"- Device: {result['device']}",
        f"- Test frames: {len(test_rows)}; validation frames: {len(val_rows)}",
        f"- Threshold tuned on validation only: {threshold:.2f} (val micro Dice {val_dice:.4f})",
        "",
        "| Model | IoU mean | Dice mean | IoU micro | Dice micro | TP | FP | FN |",
        "|---|---|---|---|---|---|---|---|",
        f"| LR-ASPP | {neural['iou_mean']:.4f} | {neural['dice_mean']:.4f} | {neural['iou_micro']:.4f} | {neural['dice_micro']:.4f} | {neural['tp']} | {neural['fp']} | {neural['fn']} |",
        f"| DeepLabV3 | {reference['iou_mean']:.4f} | {reference['dice_mean']:.4f} | {reference['iou_micro']:.4f} | {reference['dice_micro']:.4f} | | | |",
        "",
        f"- Delta (LR-ASPP - DeepLab): IoU mean {delta['iou_mean']:+.4f}, Dice mean {delta['dice_mean']:+.4f}, "
        f"IoU micro {delta['iou_micro']:+.4f}, Dice micro {delta['dice_micro']:+.4f}",
        f"- PyTorch GPU batch-1 latency: p50 {gpu_latency['p50_ms']:.1f} ms, p95 {gpu_latency['p95_ms']:.1f} ms",
        "",
        "## Worst test frames",
    ]
    for item in per_frame[:8]:
        m = item["metrics"]
        lines.append(f"- {item['id']}: IoU {m['iou']:.3f}, Dice {m['dice']:.3f}, FP {m['fp']}, FN {m['fn']}")
    (out / "eval-report-lraspp.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "threshold": threshold,
        "neural": neural,
        "delta_vs_deeplab": result["delta_vs_deeplab"],
        "torch_latency": gpu_latency,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
