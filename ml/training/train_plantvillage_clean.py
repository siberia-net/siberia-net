"""Train the PlantVillage MobileNetV3-Small on the clean group-disjoint split.

The historical model used 150 train / 60 test images per class from the
canonical color split, which contained duplicate and near-duplicate images
across train and test.  This script trains from ImageNet-initialized
MobileNetV3-Small on the clean train split (``plantvillage-clean`` manifest),
selects the best checkpoint by validation macro-F1 and reports the untouched
group-disjoint test split only once.

Run:
    python ml/training/train_plantvillage_clean.py
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "agro" / "plantvillage"
MANIFEST = ROOT / "ml" / "datasets" / "plantvillage-clean.json"
OUT = ROOT / "models" / "agro" / "plantvillage-mobilenetv3"


class CleanDataset(Dataset[tuple[torch.Tensor, int]]):
    def __init__(self, root: Path, samples: list[tuple[str, int]], transform: transforms.Compose) -> None:
        self.root = root
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, int]:
        relative, label = self.samples[index]
        with Image.open(self.root / relative) as image:
            tensor = self.transform(image.convert("RGB"))
        return tensor, label


def macro_f1(confusion: np.ndarray) -> float:
    scores: list[float] = []
    for index in range(confusion.shape[0]):
        tp = confusion[index, index]
        fp = confusion[:, index].sum() - tp
        fn = confusion[index, :].sum() - tp
        if tp + fp + fn == 0:
            continue
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall))
    return float(np.mean(scores)) if scores else 0.0


def evaluate(model: nn.Module, loader: DataLoader, device: torch.device, n_classes: int) -> tuple[float, float, np.ndarray]:
    model.eval()
    confusion = np.zeros((n_classes, n_classes), dtype=np.int64)
    correct = 0
    total = 0
    with torch.inference_mode():
        for images, labels in loader:
            images = images.to(device, non_blocking=True)
            logits = model(images)
            predictions = logits.argmax(dim=1).cpu()
            for truth, predicted in zip(labels.tolist(), predictions.tolist()):
                confusion[truth, predicted] += 1
            correct += int((predictions == labels).sum())
            total += labels.numel()
    return correct / max(1, total), macro_f1(confusion), confusion


def main() -> int:
    parser = argparse.ArgumentParser(description="Train PlantVillage MobileNetV3 on clean split")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--no-balance", action="store_true")
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
        torch.cuda.reset_peak_memory_stats()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    classes = list(manifest["classes"])
    index = {name: position for position, name in enumerate(classes)}
    buckets: dict[str, list[tuple[str, int]]] = {"train": [], "val": [], "test": []}
    for item in manifest["files"]:
        split = str(item["split"])
        if split in buckets:
            buckets[split].append((str(item["path"]), index[str(item["class"])]))
    print(f"clean split: train={len(buckets['train'])} val={len(buckets['val'])} test={len(buckets['test'])} classes={len(classes)}", flush=True)

    weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1
    normalize = weights.transforms()
    train_transform = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(12),
            transforms.ToTensor(),
            transforms.Normalize(normalize.mean, normalize.std),
        ]
    )
    test_transform = transforms.Compose(
        [
            transforms.Resize(224 + 32),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(normalize.mean, normalize.std),
        ]
    )
    train_dataset = CleanDataset(args.data, buckets["train"], train_transform)
    val_dataset = CleanDataset(args.data, buckets["val"], test_transform)
    test_dataset = CleanDataset(args.data, buckets["test"], test_transform)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    pin = device.type == "cuda"
    sampler = None
    if not args.no_balance:
        counts = np.bincount([label for _, label in buckets["train"]], minlength=len(classes))
        sample_weights = [1.0 / max(1, int(counts[label])) for _, label in buckets["train"]]
        generator = torch.Generator().manual_seed(args.seed)
        sampler = WeightedRandomSampler(sample_weights, num_samples=len(buckets["train"]), replacement=True, generator=generator)
    train_loader = DataLoader(
        train_dataset,
        batch_size=args.batch,
        shuffle=sampler is None,
        sampler=sampler,
        num_workers=args.workers,
        pin_memory=pin,
        persistent_workers=args.workers > 0,
    )
    val_loader = DataLoader(val_dataset, batch_size=args.batch, shuffle=False, num_workers=args.workers, pin_memory=pin)
    test_loader = DataLoader(test_dataset, batch_size=args.batch, shuffle=False, num_workers=args.workers, pin_memory=pin)

    model = mobilenet_v3_small(weights=weights)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(classes))
    model.to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    args.out.mkdir(parents=True, exist_ok=True)
    best_f1 = -1.0
    history: list[dict[str, float]] = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        started = time.perf_counter()
        running = 0.0
        seen = 0
        for images, labels in train_loader:
            images = images.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
                logits = model(images)
                loss = criterion(logits, labels)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            running += float(loss.detach()) * labels.numel()
            seen += labels.numel()
        scheduler.step()
        seconds = time.perf_counter() - started
        val_accuracy, val_f1, _ = evaluate(model, val_loader, device, len(classes))
        history.append(
            {
                "epoch": epoch,
                "loss": round(running / max(1, seen), 5),
                "val_accuracy": round(val_accuracy, 5),
                "val_macro_f1": round(val_f1, 5),
                "seconds": round(seconds, 2),
            }
        )
        print(f"epoch {epoch}: loss={running / max(1, seen):.4f} val_acc={val_accuracy:.4f} val_f1={val_f1:.4f} {seconds:.0f}s", flush=True)
        if val_f1 > best_f1:
            best_f1 = val_f1
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "classes": classes,
                    "image_size": 224,
                    "architecture": "mobilenet_v3_small",
                    "dataset": manifest["source"],
                    "license": manifest["license"],
                    "manifest_digest": manifest["content_digest"],
                },
                args.out / "model.pt",
            )

    checkpoint = torch.load(args.out / "model.pt", map_location=device)
    model.load_state_dict(checkpoint["state_dict"])
    accuracy, f1, confusion = evaluate(model, test_loader, device, len(classes))
    per_class: dict[str, dict[str, float | int]] = {}
    for position, name in enumerate(classes):
        tp = int(confusion[position, position])
        fp = int(confusion[:, position].sum() - tp)
        fn = int(confusion[position, :].sum() - tp)
        support = int(confusion[position].sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        class_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[name] = {
            "support": support,
            "total": support,
            "correct": tp,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(class_f1, 4),
        }
    metrics = {
        "dataset": manifest["source"],
        "manifest": manifest["name"],
        "manifest_version": manifest["version"],
        "manifest_digest": manifest["content_digest"],
        "license": manifest["license"],
        "split": f"group-disjoint {manifest['name']}@{manifest['version']}",
        "architecture": "mobilenet_v3_small, ImageNet initialization, trained from scratch on clean train",
        "classes": classes,
        "train_images": len(buckets["train"]),
        "val_images": len(buckets["val"]),
        "test_images": len(buckets["test"]),
        "epochs": args.epochs,
        "batch": args.batch,
        "device": str(device),
        "torch": torch.__version__,
        "training": {
            "lr": args.lr,
            "label_smoothing": 0.05,
            "balanced_sampling": not args.no_balance,
            "seed": args.seed,
            "checkpoint_selection": "best validation macro-F1",
        },
        "best_val_macro_f1": round(best_f1, 5),
        "test_accuracy": accuracy,
        "test_macro_f1": f1,
        "per_class": per_class,
        "history": history,
        "confusion": confusion.tolist(),
        "gpu_peak_mb": round(torch.cuda.max_memory_allocated() / 1048576, 1) if torch.cuda.is_available() else 0,
        "note": (
            "Experimentally clean laboratory benchmark: group-disjoint split excludes exact and near-duplicate images "
            "(dHash <= 8) and label-conflict groups. Laboratory conditions only; not a field benchmark."
        ),
    }
    (args.out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "classes.json").write_text(json.dumps(classes, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"test accuracy={accuracy:.4f} macro_f1={f1:.4f}", flush=True)

    model.eval()
    dummy = torch.randn(1, 3, 224, 224)
    torch.onnx.export(
        model.cpu(),
        dummy,
        args.out / "model.onnx",
        input_names=["image"],
        output_names=["logits"],
        dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )
    print("onnx:", args.out / "model.onnx", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
