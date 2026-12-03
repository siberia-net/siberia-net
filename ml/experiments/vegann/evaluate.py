"""Evaluate the VegAnn segmentation candidate against the RGB ExG baseline.

Research-only. Run after training with the same .venv-gpu environment.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader
from torchvision.models.segmentation import deeplabv3_mobilenet_v3_large

ROOT = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-split1")
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)


class Frames(torch.utils.data.Dataset):
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        image = Image.open(ROOT / row["image"]).convert("RGB")
        mask = Image.open(ROOT / row["mask"]).convert("L")
        pixels = torch.from_numpy(np.asarray(image, dtype=np.float32) / 255.0).permute(2, 0, 1)
        truth = torch.from_numpy((np.asarray(mask) >= 128).astype(np.float32)).unsqueeze(0)
        return (pixels - MEAN) / STD, truth, np.asarray(image, dtype=np.float32) / 255.0


def build_model() -> nn.Module:
    model = deeplabv3_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=21, aux_loss=True)
    model.classifier[4] = nn.Conv2d(256, 1, kernel_size=1)
    model.aux_classifier[4] = nn.Conv2d(10, 1, kernel_size=1)
    return model


def metrics(prediction: np.ndarray, truth: np.ndarray) -> dict:
    inter = float(np.logical_and(prediction, truth).sum())
    union = float(np.logical_or(prediction, truth).sum())
    return {
        "iou": (inter + 1e-6) / (union + 1e-6),
        "dice": (2 * inter + 1e-6) / (prediction.sum() + truth.sum() + 1e-6),
        "fp": int(np.logical_and(prediction, ~truth).sum()),
        "fn": int(np.logical_and(~prediction, truth).sum()),
        "tp": int(inter),
    }


@torch.no_grad()
def probabilities(model: nn.Module, rows: list[dict], device: torch.device) -> tuple[list[np.ndarray], list[np.ndarray], list[np.ndarray]]:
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
        truths.extend((truth.squeeze(1).numpy() >= 0.5))
        images.extend(raw.numpy())
    return probs, truths, images


def exg_probability(image: np.ndarray) -> np.ndarray:
    total = image.sum(axis=2) + 1e-6
    r, g, b = image[:, :, 0] / total, image[:, :, 1] / total, image[:, :, 2] / total
    return 2 * g - r - b


def evaluate(probs: list[np.ndarray], truths: list[np.ndarray], threshold: float) -> dict:
    per = [metrics(prob >= threshold, truth) for prob, truth in zip(probs, truths)]
    micro_inter = sum(item["tp"] for item in per)
    micro_pred = 0.0
    micro_truth = 0.0
    for prob, truth in zip(probs, truths):
        micro_pred += float((prob >= threshold).sum())
        micro_truth += float(truth.sum())
    return {
        "threshold": threshold,
        "iou_mean": float(np.mean([item["iou"] for item in per])),
        "dice_mean": float(np.mean([item["dice"] for item in per])),
        "iou_micro": (micro_inter + 1e-6) / (micro_pred + micro_truth - micro_inter + 1e-6),
        "dice_micro": (2 * micro_inter + 1e-6) / (micro_pred + micro_truth + 1e-6),
        "tp": int(micro_inter),
        "fp": int(sum(item["fp"] for item in per)),
        "fn": int(sum(item["fn"] for item in per)),
    }


def best_threshold(probs: list[np.ndarray], truths: list[np.ndarray]) -> tuple[float, float]:
    best = (0.5, -1.0)
    for threshold in np.arange(0.2, 0.81, 0.05):
        score = evaluate(probs, truths, float(threshold))["dice_micro"]
        if score > best[1]:
            best = (float(threshold), score)
    return best


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-run")
    parser.add_argument("--out", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-eval")
    args = parser.parse_args()
    run = Path(args.run)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    val_rows = [row for row in rows if row["split"] == "val"]
    test_rows = [row for row in rows if row["split"] == "test"]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model = build_model().to(device)
    checkpoint = torch.load(run / "best.pt", map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    val_probs, val_truth, val_images = probabilities(model, val_rows, device)
    threshold, val_dice = best_threshold(val_probs, val_truth)
    test_probs, test_truth, test_images = probabilities(model, test_rows, device)
    neural = evaluate(test_probs, test_truth, threshold)

    baseline_probs = [exg_probability(image) for image in test_images]
    baseline_val = [exg_probability(image) for image in val_images]
    exg_threshold, exg_val_dice = best_threshold(baseline_val, val_truth)
    baseline = evaluate(baseline_probs, test_truth, exg_threshold)

    # latency: warmup + per-frame GPU timing at batch 1
    sample = torch.stack([Frames([test_rows[0]])[0][0]]).to(device)
    for _ in range(3):
        with torch.no_grad():
            model(sample)
    if device.type == "cuda":
        torch.cuda.synchronize()
    started = time.perf_counter()
    frames = 20
    for _ in range(frames):
        with torch.no_grad():
            model(sample)
    if device.type == "cuda":
        torch.cuda.synchronize()
    latency_ms = (time.perf_counter() - started) / frames * 1000

    per_frame = [
        {
            "id": row["id"],
            "image": row["image"],
            "metrics": metrics(prob >= threshold, truth),
        }
        for row, prob, truth in zip(test_rows, test_probs, test_truth)
    ]
    per_frame.sort(key=lambda item: item["metrics"]["iou"])
    result = {
        "run": str(run),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "val_frames": len(val_rows),
        "test_frames": len(test_rows),
        "threshold": threshold,
        "val_dice_micro": val_dice,
        "neural": neural,
        "baseline": baseline,
        "baseline_note": f"ExG threshold tuned on validation ({exg_threshold:.2f}); neural threshold tuned only on validation.",
        "latency_ms_per_frame": latency_ms,
        "worst_frames": per_frame[:8],
        "best_frames": per_frame[-5:],
    }
    (out / "eval-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# VegAnn candidate vs RGB ExG",
        "",
        f"- Device: {result['device']}",
        f"- Test frames: {len(test_rows)}; validation frames: {len(val_rows)}",
        f"- Neural threshold (validation only): {threshold:.2f}",
        f"- Neural test: IoU {neural['iou_micro']:.4f}, Dice {neural['dice_micro']:.4f}, TP/FP/FN {neural['tp']}/{neural['fp']}/{neural['fn']}",
        f"- ExG baseline: IoU {baseline['iou_micro']:.4f}, Dice {baseline['dice_micro']:.4f}, TP/FP/FN {baseline['tp']}/{baseline['fp']}/{baseline['fn']}",
        f"- Latency: {latency_ms:.1f} ms/frame",
        "",
        "## Worst test frames",
    ]
    for item in per_frame[:8]:
        lines.append(f"- {item['id']}: IoU {item['metrics']['iou']:.3f}, FP {item['metrics']['fp']}, FN {item['metrics']['fn']}")
    (out / "eval-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("threshold", "neural", "baseline", "latency_ms_per_frame")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
