"""Train a TorchVision LR-ASPP MobileNetV3-Large vegetation segmenter.

Research-only. Mirrors train.py (same dataset, augmentations, normalisation,
BCE+Dice, AMP, AdamW, cosine schedule, batch 8, 512 px, seed 42) so the only
changed variable is the segmentation head/decoder.

Example (GPU pilot):
  .venv-gpu\\Scripts\\python.exe ml/experiments/vegann/train_lraspp.py --epochs 1 --max-steps 30

Full run:
  .venv-gpu\\Scripts\\python.exe ml/experiments/vegann/train_lraspp.py --epochs 8
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as functional
from torch import nn
from torch.utils.data import DataLoader
from torchvision.models.segmentation import lraspp_mobilenet_v3_large

# Reuse the exact dataset/augmentation and metric code from the DeepLab run.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import ROOT, VegAnn, dice_loss, evaluate  # noqa: E402

DEFAULT_OUT = r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run"


def build_model(pretrained: bool = True) -> nn.Module:
    """LR-ASPP with a 1-channel binary head.

    With weights="DEFAULT" torchvision loads the COCO/VOC segmentation
    checkpoint; the two head convolutions are then replaced for binary output,
    matching how train.py adapts DeepLabV3.
    """
    weights = "DEFAULT" if pretrained else None
    model = lraspp_mobilenet_v3_large(weights=weights, weights_backbone=None, num_classes=21)
    # torchvision 0.21 head: cbr 960->128, scale 960->128, then the two
    # per-class 1x1 convolutions (low 40->C, high 128->C).
    model.classifier.low_classifier = nn.Conv2d(40, 1, kernel_size=1)
    model.classifier.high_classifier = nn.Conv2d(128, 1, kernel_size=1)
    return model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--max-steps", type=int, default=0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume", default="")
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.backends.cudnn.benchmark = True

    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    train_rows = [row for row in rows if row["split"] == "train"]
    val_rows = [row for row in rows if row["split"] == "val"]
    train_loader = DataLoader(
        VegAnn(train_rows, True), batch_size=args.batch, shuffle=True,
        num_workers=0, pin_memory=True, drop_last=True,
    )
    val_loader = DataLoader(
        VegAnn(val_rows, False), batch_size=args.batch, shuffle=False,
        num_workers=0, pin_memory=True,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(pretrained=True).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    journal = out / "journal.jsonl"
    best = 0.0
    start_epoch = 0
    step = 0
    if args.resume and Path(args.resume).exists():
        state = torch.load(args.resume, map_location=device, weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        if "scaler" in state and device.type == "cuda":
            scaler.load_state_dict(state["scaler"])
        start_epoch = state["epoch"] + 1
        step = int(state.get("step", 0))
        best = state.get("best", 0.0)
        print(f"resumed from {args.resume} at epoch {start_epoch}, step {step}, best={best:.4f}", flush=True)

    steps_per_epoch = len(train_loader)
    if args.max_steps:
        steps_per_epoch = min(steps_per_epoch, args.max_steps)
    total_steps = max(1, steps_per_epoch * args.epochs)

    (out / "config.json").write_text(json.dumps({
        "model": "lraspp_mobilenet_v3_large",
        "pretrained": "torchvision LRASPP_MobileNet_V3_Large_Weights.DEFAULT (COCO_WITH_VOC_LABELS_V1)",
        "head": "1x1 conv 40->1 (low) and 128->1 (high), no aux loss",
        "dataset_root": str(ROOT),
        "split": {"train": len(train_rows), "val": len(val_rows), "test": len([r for r in rows if r['split'] == 'test'])},
        "augmentations": "hflip 0.5, vflip 0.25, rot90, scale 0.82-1.0 + crop; ImageNet mean/std, 512px",
        "loss": "BCEWithLogits + Dice",
        "optimizer": "AdamW", "lr": args.lr, "weight_decay": 1e-4,
        "schedule": "cosine per step", "amp": device.type == "cuda",
        "batch": args.batch, "epochs": args.epochs, "max_steps": args.max_steps,
        "seed": args.seed, "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "torch": torch.__version__, "cuda": torch.version.cuda,
        "steps_per_epoch": steps_per_epoch, "total_steps": total_steps,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    started = time.time()
    for epoch in range(start_epoch, args.epochs):
        model.train()
        running = 0.0
        seen = 0
        batches = 0
        epoch_started = time.time()
        batch_index = -1
        for batch_index, (images, masks) in enumerate(train_loader):
            if args.max_steps and batch_index >= args.max_steps:
                break
            images = images.to(device, non_blocking=True)
            masks = masks.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
                logits = model(images)["out"]
                loss = functional.binary_cross_entropy_with_logits(logits, masks) + dice_loss(logits, masks)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            running += float(loss)
            seen += images.shape[0]
            batches += 1
            step += 1
            for group in optimizer.param_groups:
                group["lr"] = args.lr * 0.5 * (1 + math.cos(math.pi * min(1.0, step / total_steps)))
            if batch_index % 20 == 0:
                print(
                    f"epoch {epoch} step {batch_index}/{len(train_loader)} loss {float(loss):.4f} "
                    f"vram {torch.cuda.max_memory_allocated()/2**30:.2f}GB",
                    flush=True,
                )

        val_started = time.time()
        val_loss, val_dice, val_iou = evaluate(model, val_loader, device)
        record = {
            "epoch": epoch,
            "train_loss": running / max(1, batches),
            "val_loss": val_loss,
            "val_dice": val_dice,
            "val_iou": val_iou,
            "train_seconds": round(time.time() - epoch_started, 1),
            "val_seconds": round(time.time() - val_started, 1),
            "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
            "peak_gpu_reserved_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2),
            "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        }
        with journal.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)

        improved = val_dice > best
        if improved:
            best = val_dice
        state = {
            "model": model.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "epoch": epoch,
            "step": step,
            "best": best,
            "args": vars(args),
            "val_dice": val_dice,
            "val_iou": val_iou,
        }
        if improved:
            torch.save(state, out / "best.pt")
        torch.save(state, out / "last.pt")

    summary = {
        "best_val_dice": best,
        "epochs": args.epochs,
        "steps": step,
        "seconds": round(time.time() - started, 1),
        "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
    }
    (out / "train-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
