"""Train a compact plant-disease classifier on PlantVillage.

The dataset is CC-BY-SA-3.0 (mohanty/PlantVillage on Hugging Face). We fine-tune
MobileNetV3-Small on the canonical color split and report macro-F1 on the test
split. Checkpoints stay outside Git; metrics and class names are small.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small


class PlantDataset(Dataset[tuple[torch.Tensor, int]]):
    def __init__(
        self,
        root: Path,
        files: list[str],
        classes: list[str],
        transform: transforms.Compose,
    ) -> None:
        self.root = root
        self.files = files
        self.classes = classes
        self.index = {name: i for i, name in enumerate(classes)}
        self.transform = transform

    def __len__(self) -> int:
        return len(self.files)

    def __getitem__(self, item: int) -> tuple[torch.Tensor, int]:
        rel = self.files[item]
        path = self.root / rel
        with Image.open(path) as image:
            tensor = self.transform(image.convert('RGB'))
        label = self.index[path.parent.name]
        return tensor, label


def read_split(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f'Missing split file: {path}')
    return [line.strip() for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def limit_per_class(files: list[str], limit: int | None, seed: int) -> list[str]:
    if limit is None:
        return files
    rng = random.Random(seed)
    buckets: dict[str, list[str]] = {}
    for rel in files:
        buckets.setdefault(Path(rel).parent.name, []).append(rel)
    picked: list[str] = []
    for name in sorted(buckets):
        values = buckets[name]
        rng.shuffle(values)
        picked.extend(values[:limit])
    return picked


def macro_f1(confusion: np.ndarray) -> float:
    scores: list[float] = []
    for i in range(confusion.shape[0]):
        tp = confusion[i, i]
        fp = confusion[:, i].sum() - tp
        fn = confusion[i, :].sum() - tp
        if tp + fp + fn == 0:
            continue
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(
            0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
        )
    return float(sum(scores) / len(scores)) if scores else 0.0


def evaluate(
    model: nn.Module,
    loader: DataLoader[tuple[torch.Tensor, int]],
    device: torch.device,
    n_classes: int,
) -> tuple[float, float, np.ndarray]:
    model.eval()
    confusion = np.zeros((n_classes, n_classes), dtype=np.int64)
    correct = 0
    total = 0
    with torch.inference_mode():
        for images, labels in loader:
            images = images.to(device, non_blocking=True)
            logits = model(images)
            predictions = logits.argmax(dim=1).cpu()
            for truth, pred in zip(labels.tolist(), predictions.tolist()):
                confusion[truth, pred] += 1
            correct += int((predictions == labels).sum())
            total += labels.numel()
    return correct / max(1, total), macro_f1(confusion), confusion


def main() -> int:
    parser = argparse.ArgumentParser(description='PlantVillage MobileNetV3 baseline')
    parser.add_argument('--data', type=Path, default=Path('data/agro/plantvillage'))
    parser.add_argument('--epochs', type=int, default=4)
    parser.add_argument('--batch', type=int, default=64)
    parser.add_argument('--image-size', type=int, default=224)
    parser.add_argument('--limit-train', type=int, default=150)
    parser.add_argument('--limit-test', type=int, default=60)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--out', type=Path, default=Path('models/agro/plantvillage-mobilenetv3'))
    parser.add_argument('--onnx', action='store_true')
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    train_files = limit_per_class(read_split(args.data / 'splits/color_train.txt'), args.limit_train, args.seed)
    test_files = limit_per_class(read_split(args.data / 'splits/color_test.txt'), args.limit_test, args.seed + 1)
    classes = sorted({Path(rel).parent.name for rel in train_files})
    print(f'train={len(train_files)} test={len(test_files)} classes={len(classes)}')
    print('per class train:', Counter(Path(rel).parent.name for rel in train_files).most_common(3))

    weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1
    normalize = weights.transforms()
    train_transform = transforms.Compose(
        [
            transforms.RandomResizedCrop(args.image_size, scale=(0.7, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(12),
            transforms.ToTensor(),
            transforms.Normalize(normalize.mean, normalize.std),
        ]
    )
    test_transform = transforms.Compose(
        [
            transforms.Resize(args.image_size + 32),
            transforms.CenterCrop(args.image_size),
            transforms.ToTensor(),
            transforms.Normalize(normalize.mean, normalize.std),
        ]
    )

    train_dataset = PlantDataset(args.data, train_files, classes, train_transform)
    test_dataset = PlantDataset(args.data, test_files, classes, test_transform)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    pin = device.type == 'cuda'
    train_loader = DataLoader(
        train_dataset, batch_size=args.batch, shuffle=True, num_workers=args.workers, pin_memory=pin
    )
    test_loader = DataLoader(
        test_dataset, batch_size=args.batch, shuffle=False, num_workers=args.workers, pin_memory=pin
    )

    model = mobilenet_v3_small(weights=weights)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(classes))
    model.to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler('cuda', enabled=device.type == 'cuda')

    args.out.mkdir(parents=True, exist_ok=True)
    best_f1 = -1.0
    history: list[dict[str, float]] = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        started = time.perf_counter()
        running = 0.0
        for images, labels in train_loader:
            images = images.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, enabled=device.type == 'cuda'):
                loss = criterion(model(images), labels)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            running += float(loss.detach()) * labels.numel()
        scheduler.step()
        seconds = time.perf_counter() - started
        accuracy, f1, _ = evaluate(model, test_loader, device, len(classes))
        history.append({'epoch': epoch, 'loss': running / len(train_dataset), 'accuracy': accuracy, 'macro_f1': f1, 'seconds': seconds})
        print(f'epoch {epoch}: loss={running / len(train_dataset):.4f} acc={accuracy:.4f} macro_f1={f1:.4f} {seconds:.0f}s')
        if f1 > best_f1:
            best_f1 = f1
            torch.save(
                {
                    'state_dict': model.state_dict(),
                    'classes': classes,
                    'image_size': args.image_size,
                    'architecture': 'mobilenet_v3_small',
                    'dataset': 'mohanty/PlantVillage',
                    'license': 'CC-BY-SA-3.0',
                },
                args.out / 'model.pt',
            )

    accuracy, f1, confusion = evaluate(model, test_loader, device, len(classes))
    metrics = {
        'dataset': 'mohanty/PlantVillage',
        'license': 'CC-BY-SA-3.0',
        'split': 'canonical color_train/color_test',
        'architecture': 'mobilenet_v3_small',
        'classes': classes,
        'train_images': len(train_files),
        'test_images': len(test_files),
        'epochs': args.epochs,
        'batch': args.batch,
        'image_size': args.image_size,
        'device': str(device),
        'torch': torch.__version__,
        'best_macro_f1': best_f1,
        'test_accuracy': accuracy,
        'test_macro_f1': f1,
        'history': history,
        'confusion': confusion.tolist(),
        'gpu_peak_mb': (
            round(torch.cuda.max_memory_allocated() / 1048576, 1)
            if torch.cuda.is_available()
            else 0
        ),
    }
    (args.out / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding='utf-8')
    (args.out / 'classes.json').write_text(json.dumps(classes, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'best_macro_f1={best_f1:.4f} test_accuracy={accuracy:.4f}')

    if args.onnx:
        model.load_state_dict(torch.load(args.out / 'model.pt', map_location='cpu')['state_dict'])
        model.eval()
        dummy = torch.randn(1, 3, args.image_size, args.image_size)
        torch.onnx.export(
            model,
            dummy,
            args.out / 'model.onnx',
            input_names=['image'],
            output_names=['logits'],
            dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
            opset_version=17,
        )
        print('onnx:', args.out / 'model.onnx')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
