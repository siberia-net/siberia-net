"""Train a compact vegetation segmentation candidate on the VegAnn subset.

Research-only script. It is not imported by the KARDON web runtime.

Example (GPU pilot):
  .venv-gpu\\Scripts\\python.exe ml/experiments/vegann/train.py --epochs 1 --max-steps 30
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as functional
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.models.segmentation import deeplabv3_mobilenet_v3_large

ROOT = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-split1")
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)


class VegAnn(Dataset):
    def __init__(self, rows: list[dict], train: bool) -> None:
        self.rows = rows
        self.train = train

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        image = Image.open(ROOT / row["image"]).convert("RGB")
        mask = Image.open(ROOT / row["mask"]).convert("L")
        if self.train:
            if random.random() < 0.5:
                image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                mask = mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if random.random() < 0.25:
                image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                mask = mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            turns = random.choice([0, 0, 0, 1, 2, 3])
            if turns:
                image = image.rotate(90 * turns, expand=True)
                mask = mask.rotate(90 * turns, expand=True)
            if random.random() < 0.3:
                scale = random.uniform(0.82, 1.0)
                size = int(512 * scale)
                left = random.randint(0, 512 - size)
                top = random.randint(0, 512 - size)
                image = image.crop((left, top, left + size, top + size)).resize((512, 512), Image.Resampling.BICUBIC)
                mask = mask.crop((left, top, left + size, top + size)).resize((512, 512), Image.Resampling.NEAREST)
        pixels = torch.from_numpy(np.asarray(image, dtype=np.float32) / 255.0).permute(2, 0, 1)
        target = torch.from_numpy((np.asarray(mask) >= 128).astype(np.float32)).unsqueeze(0)
        return (pixels - MEAN) / STD, target


def dice_loss(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    probability = torch.sigmoid(logits)
    intersection = (probability * target).sum(dim=(2, 3))
    union = probability.sum(dim=(2, 3)) + target.sum(dim=(2, 3))
    return 1 - ((2 * intersection + 1) / (union + 1)).mean()


@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader, device: torch.device) -> tuple[float, float, float]:
    model.eval()
    dice_total = 0.0
    iou_total = 0.0
    loss_total = 0.0
    count = 0
    for images, masks in loader:
        images = images.to(device, non_blocking=True)
        masks = masks.to(device, non_blocking=True)
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            logits = model(images)["out"]
            loss = functional.binary_cross_entropy_with_logits(logits, masks) + dice_loss(logits, masks)
        probability = torch.sigmoid(logits.float()) >= 0.5
        truth = masks >= 0.5
        intersection = (probability & truth).sum(dim=(1, 2, 3)).float()
        union = (probability | truth).sum(dim=(1, 2, 3)).float()
        dice = (2 * intersection + 1) / (probability.sum(dim=(1, 2, 3)) + truth.sum(dim=(1, 2, 3)) + 1)
        iou = (intersection + 1) / (union + 1)
        batch = images.shape[0]
        dice_total += float(dice.sum())
        iou_total += float(iou.sum())
        loss_total += float(loss) * batch
        count += batch
    return loss_total / count, dice_total / count, iou_total / count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--max-steps", type=int, default=0)
    parser.add_argument("--resume", default="")
    parser.add_argument("--out", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-run")
    args = parser.parse_args()

    torch.manual_seed(42)
    random.seed(42)
    np.random.seed(42)
    torch.backends.cudnn.benchmark = True

    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    train_rows = [row for row in rows if row["split"] == "train"]
    val_rows = [row for row in rows if row["split"] == "val"]
    train_loader = DataLoader(VegAnn(train_rows, True), batch_size=args.batch, shuffle=True, num_workers=0, pin_memory=True, drop_last=True)
    val_loader = DataLoader(VegAnn(val_rows, False), batch_size=args.batch, shuffle=False, num_workers=0, pin_memory=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = deeplabv3_mobilenet_v3_large(weights="DEFAULT", weights_backbone=None, num_classes=21, aux_loss=True)
    model.classifier[4] = nn.Conv2d(256, 1, kernel_size=1)
    model.aux_classifier[4] = nn.Conv2d(10, 1, kernel_size=1)
    model = model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    journal = out / "journal.jsonl"
    best = 0.0
    start_epoch = 0
    if args.resume and Path(args.resume).exists():
        state = torch.load(args.resume, map_location=device, weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        start_epoch = state["epoch"] + 1
        best = state.get("best", 0.0)
        print(f"resumed from {args.resume} at epoch {start_epoch}, best={best:.4f}")

    total_steps = len(train_loader) * args.epochs
    step = 0
    started = time.time()
    for epoch in range(start_epoch, args.epochs):
        model.train()
        running = 0.0
        seen = 0
        epoch_started = time.time()
        for batch_index, (images, masks) in enumerate(train_loader):
            if args.max_steps and batch_index >= args.max_steps:
                break
            images = images.to(device, non_blocking=True)
            masks = masks.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
                output = model(images)
                logits = output["out"]
                loss = functional.binary_cross_entropy_with_logits(logits, masks)
                if isinstance(output, dict) and "aux" in output:
                    loss = loss + 0.4 * functional.binary_cross_entropy_with_logits(output["aux"], masks)
                loss = loss + dice_loss(logits, masks)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            running += float(loss)
            seen += images.shape[0]
            step += 1
            for group in optimizer.param_groups:
                group["lr"] = args.lr * 0.5 * (1 + math.cos(math.pi * min(1.0, step / max(1, total_steps))))
            if batch_index % 20 == 0:
                print(f"epoch {epoch} step {batch_index}/{len(train_loader)} loss {float(loss):.4f} mem {torch.cuda.max_memory_allocated()/2**30:.2f}GB", flush=True)

        val_started = time.time()
        val_loss, val_dice, val_iou = evaluate(model, val_loader, device)
        record = {
            "epoch": epoch,
            "train_loss": running / max(1, (batch_index + 1)),
            "val_loss": val_loss,
            "val_dice": val_dice,
            "val_iou": val_iou,
            "train_seconds": round(time.time() - epoch_started, 1),
            "val_seconds": round(time.time() - val_started, 1),
            "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
            "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        }
        with journal.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)

        if val_dice > best:
            best = val_dice
            torch.save(
                {
                    "model": model.state_dict(),
                    "optimizer": optimizer.state_dict(),
                    "epoch": epoch,
                    "best": best,
                    "args": vars(args),
                    "val_dice": val_dice,
                    "val_iou": val_iou,
                },
                out / "best.pt",
            )
        torch.save(
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "epoch": epoch,
                "best": best,
                "args": vars(args),
            },
            out / "last.pt",
        )

    summary = {"best_val_dice": best, "epochs": args.epochs, "seconds": round(time.time() - started, 1), "device": torch.cuda.get_device_name(0)}
    (out / "train-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
