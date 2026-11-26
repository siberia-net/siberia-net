"""Обучение multi-label fire/smoke классификатора на D-Fire (CC0).

Огонь и дым — независимые бинарные метки (могут быть одновременно).
Train/val: D-Fire test-00002 (1435 изображений), evaluation — отдельный
test-00001 (не используется при обучении).

Модель: torchvision MobileNetV3-Small (ImageNet), заменена голова на 2 логита.
Экспорт в ONNX: models/dfire_multilabel_mobilenet.onnx.

Usage:
  python scripts/train_multilabel_fire_smoke.py --epochs 3
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from collections import Counter
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

ROOT = Path(__file__).resolve().parents[1]
PARQUETS = [
    ROOT / "data" / "benchmark" / "dfire" / "test-00000.parquet",
    ROOT / "data" / "benchmark" / "dfire" / "test-00002.parquet",
]
OUT_ONNX = ROOT / "models" / "dfire_multilabel_mobilenet.onnx"
OUT_PT = ROOT / "models" / "dfire_multilabel_mobilenet.pt"
META = ROOT / "benchmarks" / "results" / "dfire-multilabel-train.json"
SEED = 42


def label_from_annotations(text: str) -> tuple[int, int]:
    classes = set()
    for line in (text or "").strip().splitlines():
        parts = line.split()
        if parts:
            classes.add(int(parts[0]))
    return int(1 in classes), int(0 in classes)  # fire, smoke


def load_items(paths: list[Path] | None = None) -> list[dict]:
    frames = [pd.read_parquet(p) for p in (paths or PARQUETS)]
    df = pd.concat(frames, ignore_index=True)
    items = []
    for row in df.itertuples(index=False):
        fire, smoke = label_from_annotations(row.label)
        data = row.image["bytes"] if isinstance(row.image, dict) else row.image
        items.append(
            {
                "filename": row.filename,
                "bytes": data,
                "fire": fire,
                "smoke": smoke,
                "class4": (fire and smoke) * 3 + (not fire and smoke) * 2 + (fire and not smoke) * 1,
            }
        )
    return items


def split(items: list[dict], val_ratio: float = 0.2) -> tuple[list[dict], list[dict]]:
    rng = random.Random(SEED)
    by_class: dict[int, list[dict]] = {}
    for item in items:
        by_class.setdefault(item["class4"], []).append(item)
    train, val = [], []
    for cls, group in by_class.items():
        group = group[:]
        rng.shuffle(group)
        n_val = max(1, int(len(group) * val_ratio))
        val.extend(group[:n_val])
        train.extend(group[n_val:])
    rng.shuffle(train)
    rng.shuffle(val)
    return train, val


class FireSmokeDataset(Dataset):
    def __init__(self, items: list[dict], train: bool) -> None:
        self.items = items
        self.train = train
        if train:
            self.tf = transforms.Compose(
                [
                    transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
                    transforms.RandomHorizontalFlip(),
                    transforms.ColorJitter(0.2, 0.2, 0.2),
                    transforms.ToTensor(),
                    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
                ]
            )
        else:
            self.tf = transforms.Compose(
                [
                    transforms.Resize(256),
                    transforms.CenterCrop(224),
                    transforms.ToTensor(),
                    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
                ]
            )

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int):
        item = self.items[idx]
        img = Image.open(io.BytesIO(item["bytes"])).convert("RGB")
        return self.tf(img), torch.tensor([item["fire"], item["smoke"]], dtype=torch.float32)


def batch_metrics(y_true: np.ndarray, probs: np.ndarray, thresholds: np.ndarray) -> dict:
    pred = (probs >= thresholds).astype(int)
    out = {}
    f1s = []
    for i, name in enumerate(("fire", "smoke")):
        tp = int(((pred[:, i] == 1) & (y_true[:, i] == 1)).sum())
        fp = int(((pred[:, i] == 1) & (y_true[:, i] == 0)).sum())
        fn = int(((pred[:, i] == 0) & (y_true[:, i] == 1)).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        tn = int(((pred[:, i] == 0) & (y_true[:, i] == 0)).sum())
        out[name] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
        }
        f1s.append(f1)
    out["macro_f1"] = round(float(np.mean(f1s)), 4)
    out["exact_match"] = round(float((pred == y_true).all(axis=1).mean()), 4)
    out["hamming"] = round(float((pred != y_true).mean()), 4)
    return out


def evaluate(model, loader, device, thresholds: np.ndarray) -> tuple[dict, np.ndarray, np.ndarray]:
    model.eval()
    ys, ps = [], []
    with torch.no_grad():
        for x, y in loader:
            logits = model(x.to(device))
            ps.append(torch.sigmoid(logits).cpu().numpy())
            ys.append(y.numpy())
    y_true = np.concatenate(ys)
    probs = np.concatenate(ps)
    return batch_metrics(y_true, probs, thresholds), y_true, probs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--max-fpr", type=float, default=0.15)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4)
    args = ap.parse_args()
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(max(1, __import__("os").cpu_count() or 4))

    items = load_items()
    train_items, val_items = split(items)
    print(f"train={len(train_items)} val={len(val_items)} device={device}", flush=True)
    counts = Counter(item["class4"] for item in train_items)
    weights = [1.0 / counts[item["class4"]] for item in train_items]
    sampler = WeightedRandomSampler(weights, num_samples=len(train_items), replacement=True)
    train_loader = DataLoader(
        FireSmokeDataset(train_items, True), batch_size=args.batch, sampler=sampler, num_workers=0
    )
    val_loader = DataLoader(
        FireSmokeDataset(val_items, False), batch_size=args.batch, shuffle=False, num_workers=0
    )

    model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, 2)
    model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    criterion = nn.BCEWithLogitsLoss()

    best_f1 = -1.0
    history = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        started = time.perf_counter()
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            loss = criterion(model(x), y)
            loss.backward()
            optimizer.step()
            total += float(loss.item()) * len(x)
        thresholds = np.array([0.5, 0.5])
        metrics, _, _ = evaluate(model, val_loader, device, thresholds)
        history.append({"epoch": epoch, "loss": round(total / len(train_items), 4), "val": metrics})
        print(
            f"epoch {epoch}: loss={total / len(train_items):.4f} "
            f"val macroF1={metrics['macro_f1']:.3f} fireF1={metrics['fire']['f1']:.3f} "
            f"smokeF1={metrics['smoke']['f1']:.3f} ({time.perf_counter() - started:.0f}s)",
            flush=True,
        )
        if metrics["macro_f1"] > best_f1:
            best_f1 = metrics["macro_f1"]
            torch.save(model.state_dict(), OUT_PT)

    # threshold tuning on validation (not test)
    model.load_state_dict(torch.load(OUT_PT, map_location=device))
    _, y_val, p_val = evaluate(model, val_loader, device, np.array([0.5, 0.5]))
    best_thresholds = []
    for i, name in enumerate(("fire", "smoke")):
        best = None
        for thr in np.arange(0.1, 0.96, 0.05):
            m = batch_metrics(y_val, p_val, np.array([thr, thr]))
            if m[name]["fpr"] <= args.max_fpr:
                if best is None or m[name]["f1"] > best[1]:
                    best = (float(thr), m[name]["f1"], m[name]["fpr"])
        if best is None:
            # fallback: минимальный FPR
            candidates = []
            for thr in np.arange(0.1, 0.96, 0.05):
                m = batch_metrics(y_val, p_val, np.array([thr, thr]))
                candidates.append((m[name]["fpr"], float(thr), m[name]["f1"]))
            fpr, thr, f1 = min(candidates)
            best = (thr, f1, fpr)
        best_thresholds.append(best[0])
        print(f"threshold {name}: {best[0]:.2f} (val F1 {best[1]:.3f}, FPR {best[2]:.3f})", flush=True)
    thresholds = np.array(best_thresholds)
    val_metrics, _, _ = evaluate(model, val_loader, device, thresholds)

    model.eval()
    dummy = torch.randn(1, 3, 224, 224, device=device)
    model.to("cpu")
    torch.onnx.export(
        model,
        dummy.cpu(),
        str(OUT_ONNX),
        input_names=["pixel_values"],
        output_names=["logits"],
        opset_version=17,
        do_constant_folding=True,
        dynamo=False,
    )
    sha = hashlib.sha256(OUT_ONNX.read_bytes()).hexdigest()
    print(f"onnx={OUT_ONNX} size={OUT_ONNX.stat().st_size} sha256={sha}")
    meta = {
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dataset": "D-Fire test-00002 (train/val); evaluation on test-00001",
        "train_items": len(train_items),
        "val_items": len(val_items),
        "epochs": args.epochs,
        "thresholds": {"fire": float(thresholds[0]), "smoke": float(thresholds[1])},
        "val_metrics": val_metrics,
        "history": history,
        "onnx_sha256": sha,
        "onnx_bytes": OUT_ONNX.stat().st_size,
    }
    META.parent.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(val_metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
