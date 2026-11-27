"""Учебное обучение детектора огня/дыма на D-Fire (CC0).

Модель: torchvision FasterRCNN + MobileNetV3-Large-FPN (BSD-3-Clause),
инициализация весами COCO. Это не продуктовая модель «из коробки»: качество
измеряется на source-held-out подвыборке PublicDataset и на очищенном от
near-duplicates test_mixed. Результаты и конфиг сохраняются в benchmarks/results.

Запуск (в отдельном ML-окружении с CUDA-сборкой torch):
    python scripts/train_dfire_detector.py --epochs 20 --batch-size 8
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision.models.detection import fasterrcnn_mobilenet_v3_large_fpn
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.ops import box_iou
from torchvision.transforms import v2

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "dfire_det"
IMAGES = DATA / "images"
LABELS = DATA / "labels"
RESULTS = ROOT / "benchmarks" / "results"
CLASSES = ("smoke", "fire")
NUM_CLASSES = len(CLASSES) + 1  # + background


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class DFireDetection(Dataset):
    def __init__(self, split: str, train: bool = False) -> None:
        self.split = split
        self.train = train
        self.image_dir = IMAGES / split
        self.label_dir = LABELS / split
        self.files = sorted(self.image_dir.glob("*.jpg"))
        if not self.files:
            raise FileNotFoundError(f"Нет изображений в {self.image_dir}")
        self.color = v2.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2)

    def __len__(self) -> int:
        return len(self.files)

    def __getitem__(self, index: int):
        path = self.files[index]
        img = Image.open(path).convert("RGB")
        w, h = img.size
        boxes, labels = [], []
        label_path = self.label_dir / f"{path.stem}.txt"
        if label_path.exists():
            for line in label_path.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) != 5:
                    continue
                cls, cx, cy, bw, bh = int(parts[0]), *map(float, parts[1:])
                x1 = max(0.0, (cx - bw / 2) * w)
                y1 = max(0.0, (cy - bh / 2) * h)
                x2 = min(float(w), (cx + bw / 2) * w)
                y2 = min(float(h), (cy + bh / 2) * h)
                if x2 - x1 < 2 or y2 - y1 < 2:
                    continue
                boxes.append([x1, y1, x2, y2])
                labels.append(cls + 1)  # 0 — background
        if self.train:
            if random.random() < 0.3:
                img = self.color(img)
            if random.random() < 0.5:
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                boxes = [[w - x2, y1, w - x1, y2] for x1, y1, x2, y2 in boxes]
        target = {
            "boxes": torch.tensor(boxes, dtype=torch.float32).reshape(-1, 4),
            "labels": torch.tensor(labels, dtype=torch.int64),
            "image_id": torch.tensor([index]),
        }
        return v2.functional.to_dtype(v2.functional.to_image(img), torch.float32, scale=True), target


def collate(batch):
    return tuple(zip(*batch))


def build_model(min_size: int, max_size: int) -> torch.nn.Module:
    model = fasterrcnn_mobilenet_v3_large_fpn(weights="DEFAULT")
    model.transform.min_size = (min_size,)
    model.transform.max_size = max_size
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, NUM_CLASSES)
    return model


def train_one_epoch(model, loader, optimizer, scaler, device, epoch, log_every=40):
    model.train()
    total, count, start = 0.0, 0, time.time()
    for step, (images, targets) in enumerate(loader):
        images = [img.to(device, non_blocking=True) for img in images]
        targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
        with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            loss_dict = model(images, targets)
            loss = sum(loss_dict.values())
        optimizer.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        scaler.step(optimizer)
        scaler.update()
        total += float(loss.detach())
        count += 1
        if (step + 1) % log_every == 0:
            print(
                f"epoch {epoch} step {step + 1}/{len(loader)} "
                f"loss {total / count:.4f} {(step + 1) / (time.time() - start):.2f} it/s",
                flush=True,
            )
    return total / max(count, 1)


@torch.no_grad()
def evaluate_loss(model, loader, device):
    model.train()  # detection loss доступен только в train-режиме
    total, count = 0.0, 0
    for images, targets in loader:
        images = [img.to(device) for img in images]
        targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
        with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            loss_dict = model(images, targets)
        total += float(sum(loss_dict.values()))
        count += 1
    return total / max(count, 1)


def average_precision(recall: np.ndarray, precision: np.ndarray) -> float:
    mrec = np.concatenate(([0.0], recall, [1.0]))
    mpre = np.concatenate(([0.0], precision, [0.0]))
    for i in range(len(mpre) - 1, 0, -1):
        mpre[i - 1] = max(mpre[i - 1], mpre[i])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]))


@torch.no_grad()
def evaluate_map(model, loader, device, score_thresh=0.05):
    """COCO-style AP@50 и AP@50:95 по классам + FPR на кадрах без GT.

    TP/FP собираются по всем кадрам, сортируются по score — это даёт глобальную
    precision-recall кривую, а не среднее AP по изображениям.
    """
    model.eval()
    iou_thresholds = np.linspace(0.5, 0.95, 10)
    # cls -> iou -> list[(score, tp, fp, n_gt)]
    records = {c: {float(t): [] for t in iou_thresholds} for c in CLASSES}
    gt_counts = {c: 0 for c in CLASSES}
    negatives, false_positive_images = 0, {0.3: 0, 0.5: 0}
    latencies = []
    for images, targets in loader:
        images = [img.to(device) for img in images]
        if device.type == "cuda":
            torch.cuda.synchronize()
        started = time.perf_counter()
        outputs = model(images)
        if device.type == "cuda":
            torch.cuda.synchronize()
        latencies.append((time.perf_counter() - started) * 1000 / len(images))
        for out, target in zip(outputs, targets):
            gt_boxes = target["boxes"].cpu()
            gt_labels = target["labels"].cpu()
            scores = out["scores"].cpu()
            keep = scores >= score_thresh
            pred_boxes = out["boxes"][keep].cpu()
            pred_labels = out["labels"][keep].cpu()
            pred_scores = scores[keep]
            if len(gt_boxes) == 0:
                negatives += 1
                for thr in false_positive_images:
                    if (pred_scores >= thr).any():
                        false_positive_images[thr] += 1
            for cls_index, cls_name in enumerate(CLASSES, start=1):
                gt_mask = gt_labels == cls_index
                gt = gt_boxes[gt_mask]
                gt_counts[cls_name] += int(gt_mask.sum())
                cls_mask = pred_labels == cls_index
                pb, ps = pred_boxes[cls_mask], pred_scores[cls_mask]
                if len(pb) == 0:
                    continue
                order = torch.argsort(ps, descending=True)
                pb, ps = pb[order], ps[order]
                ious = box_iou(pb, gt) if len(gt) else torch.zeros((len(pb), 0))
                for t in iou_thresholds:
                    matched = torch.zeros(len(gt), dtype=torch.bool)
                    tp = np.zeros(len(pb))
                    fp = np.zeros(len(pb))
                    for i in range(len(pb)):
                        best_iou, best_j = 0.0, -1
                        for j in range(len(gt)):
                            if matched[j]:
                                continue
                            value = float(ious[i, j])
                            if value > best_iou:
                                best_iou, best_j = value, j
                        if best_iou >= t and best_j >= 0:
                            matched[best_j] = True
                            tp[i] = 1
                        else:
                            fp[i] = 1
                    for score, is_tp, is_fp in zip(ps.tolist(), tp, fp):
                        records[cls_name][float(t)].append((score, is_tp, is_fp))

    metrics = {"AP50": {}, "AP50_95": {}, "gt_boxes": gt_counts}
    for cls_name in CLASSES:
        ap_by_t = []
        for t in iou_thresholds:
            items = records[cls_name][float(t)]
            total_gt = gt_counts[cls_name]
            if total_gt == 0 or not items:
                ap_by_t.append(0.0)
                continue
            items.sort(key=lambda x: -x[0])
            tp_cum, fp_cum = 0.0, 0.0
            recalls, precisions = [], []
            for _, is_tp, is_fp in items:
                tp_cum += is_tp
                fp_cum += is_fp
                recalls.append(tp_cum / total_gt)
                precisions.append(tp_cum / max(tp_cum + fp_cum, 1e-9))
            ap_by_t.append(average_precision(np.asarray(recalls), np.asarray(precisions)))
        metrics["AP50"][cls_name] = round(ap_by_t[0], 4)
        metrics["AP50_95"][cls_name] = round(float(np.mean(ap_by_t)), 4)
    metrics["FPR@0.3"] = round(false_positive_images[0.3] / max(negatives, 1), 4)
    metrics["FPR@0.5"] = round(false_positive_images[0.5] / max(negatives, 1), 4)
    metrics["negative_images"] = negatives
    metrics["latency_ms_per_image"] = round(float(np.mean(latencies)), 2)
    return metrics


def export_onnx(model, path: Path, size: int = 640) -> None:
    model = model.cpu().eval()
    dummy = torch.randn(1, 3, size, size)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        model,
        (dummy,),
        str(path),
        opset_version=17,
        input_names=["images"],
        output_names=["boxes", "labels", "scores"],
        dynamic_axes={"images": {0: "batch"}},
        do_constant_folding=True,
        dynamo=False,
    )


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=0.005)
    parser.add_argument("--min-size", type=int, default=384)
    parser.add_argument("--max-size", type=int, default=512)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit", type=int, default=0, help="ограничить train (отладка)")
    parser.add_argument("--out", default="models/fire_smoke_fasterrcnn.onnx")
    parser.add_argument("--smoke", action="store_true", help="быстрый прогон без тестов/экспорта")
    parser.add_argument("--eval-only", action="store_true", help="оценить и экспортировать готовый чекпоинт")
    parser.add_argument("--skip-export", action="store_true")
    args = parser.parse_args()

    seed_everything(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", device, torch.cuda.get_device_name(0) if device.type == "cuda" else "")

    train_ds = DFireDetection("train", train=True)
    val_ds = DFireDetection("val")
    if args.limit:
        train_ds.files = train_ds.files[: args.limit]
    train_loader = DataLoader(
        train_ds, batch_size=args.batch_size, shuffle=True, num_workers=args.workers,
        collate_fn=collate, pin_memory=device.type == "cuda", persistent_workers=args.workers > 0,
    )
    val_loader = DataLoader(
        val_ds, batch_size=args.batch_size, shuffle=False, num_workers=args.workers,
        collate_fn=collate, pin_memory=device.type == "cuda",
    )
    print(f"train {len(train_ds)} | val {len(val_ds)}")

    model = build_model(args.min_size, args.max_size).to(device)
    if args.eval_only:
        checkpoint = torch.load(ROOT / "models" / "fire_smoke_fasterrcnn.pt", map_location=device)
        model.load_state_dict(checkpoint["model"])
        print("loaded checkpoint, epoch", checkpoint.get("epoch"), "val_loss", checkpoint.get("val_loss"))
        best_loss = float(checkpoint.get("val_loss") or 0.0)

    params = [
        {"params": [p for n, p in model.named_parameters() if n.startswith("backbone")], "lr": args.lr * 0.2},
        {"params": [p for n, p in model.named_parameters() if not n.startswith("backbone")], "lr": args.lr},
    ]
    optimizer = torch.optim.SGD(params, momentum=0.9, weight_decay=5e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    ckpt = ROOT / "models" / "fire_smoke_fasterrcnn.pt"
    best_loss, history = float("inf"), []
    for epoch in range(1, (0 if args.eval_only else args.epochs) + 1):
        loss = train_one_epoch(model, train_loader, optimizer, scaler, device, epoch)
        val_loss = evaluate_loss(model, val_loader, device)
        scheduler.step()
        history.append({"epoch": epoch, "train_loss": round(loss, 4), "val_loss": round(val_loss, 4)})
        print(f"epoch {epoch}: train {loss:.4f} | val {val_loss:.4f}", flush=True)
        if val_loss < best_loss:
            best_loss = val_loss
            torch.save(
                {
                    "model": model.state_dict(),
                    "min_size": args.min_size,
                    "max_size": args.max_size,
                    "classes": list(CLASSES),
                    "epoch": epoch,
                    "val_loss": val_loss,
                },
                ckpt,
            )

    torch.save({"model": model.state_dict()}, ROOT / "models" / "fire_smoke_fasterrcnn_last.pt")
    print("best val loss:", round(best_loss, 4))
    if args.smoke:
        print("smoke run: tests/export skipped")
        return

    # Оценка на двух тестах
    checkpoint = torch.load(ckpt, map_location=device)
    model.load_state_dict(checkpoint["model"])
    results = {}
    for split in ("test_mixed", "test_public"):
        test_ds = DFireDetection(split)
        loader = DataLoader(
            test_ds, batch_size=args.batch_size, shuffle=False, num_workers=args.workers,
            collate_fn=collate, pin_memory=device.type == "cuda",
        )
        results[split] = evaluate_map(model, loader, device)
        print(split, json.dumps(results[split], ensure_ascii=False))

    onnx_path = ROOT / args.out
    if args.skip_export:
        print("export skipped")
        return
    export_onnx(model, onnx_path, size=args.max_size)
    print("onnx:", onnx_path, onnx_path.stat().st_size)
    import hashlib

    digest = hashlib.sha256()
    with onnx_path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    meta = {
        "model_id": "siberia-net/dfire-fasterrcnn-mobilenetv3",
        "architecture": "fasterrcnn_mobilenet_v3_large_fpn",
        "license": "BSD-3-Clause (torchvision) + CC0 D-Fire weights",
        "input_size": args.max_size,
        "classes": ["smoke", "fire"],
        "sha256": digest.hexdigest(),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "metrics": results,
        "config": vars(args),
    }
    (ROOT / "models" / "fire_smoke_fasterrcnn.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    run_id = datetime.now(timezone.utc).strftime("dfire-detector-%Y%m%d-%H%M%S")
    payload = {
        "run_id": run_id,
        "git_commit": git_commit(),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "fasterrcnn_mobilenet_v3_large_fpn (COCO init, BSD-3-Clause torchvision)",
        "dataset": "D-Fire CC0; source-held-out test_public (PublicDataset)",
        "config": vars(args) | {"device": str(device)},
        "versions": {
            "torch": torch.__version__,
            "torchvision": __import__("torchvision").__version__,
            "python": sys.version.split()[0],
        },
        "history": history,
        "best_val_loss": round(best_loss, 4),
        "metrics": results,
        "onnx_bytes": onnx_path.stat().st_size,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{run_id}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("results:", RESULTS / f"{run_id}.json")


if __name__ == "__main__":
    main()
