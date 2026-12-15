"""Fine-tune the plant classifier on PlantDoc field photos.

PlantDoc is CC-BY-4.0. The model starts from the PlantVillage checkpoint, gets a
new 27-class head and adapts to real field conditions. Metrics on the official
test split are reported separately from the lab benchmark.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import mobilenet_v3_small

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class FolderDataset(Dataset[tuple[torch.Tensor, int]]):
    def __init__(
        self,
        root: Path,
        samples: list[tuple[Path, int]],
        transform: transforms.Compose,
    ) -> None:
        self.root = root
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, item: int) -> tuple[torch.Tensor, int]:
        path, label = self.samples[item]
        with Image.open(path) as image:
            tensor = self.transform(image.convert('RGB'))
        return tensor, label


def collect(root: Path, classes: list[str]) -> list[tuple[Path, int]]:
    index = {name: i for i, name in enumerate(classes)}
    samples: list[tuple[Path, int]] = []
    for name in classes:
        for path in sorted((root / name).rglob('*')):
            if path.suffix.lower() in {'.jpg', '.jpeg', '.png', '.webp'}:
                samples.append((path, index[name]))
    return samples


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
        scores.append(0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall))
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
            predictions = model(images).argmax(dim=1).cpu()
            for truth, pred in zip(labels.tolist(), predictions.tolist()):
                confusion[truth, pred] += 1
            correct += int((predictions == labels).sum())
            total += labels.numel()
    return correct / max(1, total), macro_f1(confusion), confusion


def main() -> int:
    parser = argparse.ArgumentParser(description='PlantDoc fine-tuning')
    parser.add_argument('--data', type=Path, default=Path('data/agro/plantdoc/PlantDoc-Dataset-master'))
    parser.add_argument('--init', type=Path, default=Path('models/agro/plantvillage-mobilenetv3/model.pt'))
    parser.add_argument('--out', type=Path, default=Path('models/agro/plantdoc-mobilenetv3'))
    parser.add_argument('--epochs', type=int, default=6)
    parser.add_argument('--batch', type=int, default=32)
    parser.add_argument('--image-size', type=int, default=224)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--val-share', type=float, default=0.15)
    parser.add_argument('--lr', type=float, default=2e-4)
    parser.add_argument('--label-smoothing', type=float, default=0.05)
    parser.add_argument('--strong-aug', action='store_true', help='stronger field-style augmentation')
    parser.add_argument('--balanced', action='store_true', help='class-balanced sampling')
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    train_root = args.data / 'train'
    test_root = args.data / 'test'
    classes = sorted(
        name
        for name in (item.name for item in train_root.iterdir() if item.is_dir())
        if len(list((train_root / name).iterdir())) >= 5
    )
    all_samples = collect(train_root, classes)
    rng = random.Random(args.seed)
    train_samples: list[tuple[Path, int]] = []
    val_samples: list[tuple[Path, int]] = []
    for label in range(len(classes)):
        bucket = [sample for sample in all_samples if sample[1] == label]
        rng.shuffle(bucket)
        cut = max(1, int(len(bucket) * args.val_share))
        val_samples.extend(bucket[:cut])
        train_samples.extend(bucket[cut:])
    test_samples = collect(test_root, classes)
    print(f'classes={len(classes)} train={len(train_samples)} val={len(val_samples)} test={len(test_samples)}')

    mean = [0.485, 0.456, 0.406]
    std = [0.229, 0.224, 0.225]
    if args.strong_aug:
        train_transform = transforms.Compose(
            [
                transforms.RandomResizedCrop(args.image_size, scale=(0.45, 1.0)),
                transforms.RandomHorizontalFlip(),
                transforms.RandomRotation(25),
                transforms.ColorJitter(0.3, 0.3, 0.25, 0.06),
                transforms.RandomApply([transforms.GaussianBlur(3, sigma=(0.1, 1.0))], p=0.15),
                transforms.ToTensor(),
                transforms.Normalize(mean, std),
                transforms.RandomErasing(p=0.1, scale=(0.02, 0.12)),
            ]
        )
    else:
        train_transform = transforms.Compose(
            [
                transforms.RandomResizedCrop(args.image_size, scale=(0.55, 1.0)),
                transforms.RandomHorizontalFlip(),
                transforms.RandomRotation(18),
                transforms.ColorJitter(0.25, 0.25, 0.2, 0.05),
                transforms.ToTensor(),
                transforms.Normalize(mean, std),
            ]
        )
    test_transform = transforms.Compose(
        [
            transforms.Resize(args.image_size + 32),
            transforms.CenterCrop(args.image_size),
            transforms.ToTensor(),
            transforms.Normalize(mean, std),
        ]
    )
    sampler = None
    if args.balanced:
        counts = np.bincount([label for _, label in train_samples], minlength=len(classes))
        weights = [1.0 / max(1, int(counts[label])) for _, label in train_samples]
        generator = torch.Generator().manual_seed(args.seed)
        sampler = torch.utils.data.WeightedRandomSampler(
            weights, num_samples=len(train_samples), replacement=True, generator=generator
        )
    train_loader = DataLoader(
        FolderDataset(train_root, train_samples, train_transform),
        batch_size=args.batch,
        shuffle=sampler is None,
        sampler=sampler,
        num_workers=args.workers,
        pin_memory=torch.cuda.is_available(),
    )
    val_loader = DataLoader(
        FolderDataset(train_root, val_samples, test_transform),
        batch_size=args.batch,
        shuffle=False,
        num_workers=args.workers,
    )
    test_loader = DataLoader(
        FolderDataset(test_root, test_samples, test_transform),
        batch_size=args.batch,
        shuffle=False,
        num_workers=args.workers,
    )

    model = mobilenet_v3_small(weights=None)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(classes))
    if args.init.exists():
        payload = torch.load(args.init, map_location='cpu')
        state = {
            key: value
            for key, value in payload['state_dict'].items()
            if not key.startswith('classifier.3')
        }
        missing, unexpected = model.load_state_dict(state, strict=False)
        print(f'init from PlantVillage: missing={len(missing)} unexpected={len(unexpected)}')
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=args.label_smoothing)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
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
        val_acc, val_f1, _ = evaluate(model, val_loader, device, len(classes))
        history.append(
            {'epoch': epoch, 'loss': running / len(train_samples), 'val_accuracy': val_acc, 'val_macro_f1': val_f1, 'seconds': seconds}
        )
        print(f'epoch {epoch}: loss={running / len(train_samples):.4f} val_acc={val_acc:.4f} val_f1={val_f1:.4f} {seconds:.0f}s')
        if val_f1 > best_f1:
            best_f1 = val_f1
            torch.save(
                {
                    'state_dict': model.state_dict(),
                    'classes': classes,
                    'image_size': args.image_size,
                    'architecture': 'mobilenet_v3_small',
                    'dataset': 'pratikkayal/PlantDoc-Dataset',
                    'license': 'CC-BY-4.0',
                },
                args.out / 'model.pt',
            )

    model.load_state_dict(torch.load(args.out / 'model.pt', map_location=device)['state_dict'])
    accuracy, f1, confusion = evaluate(model, test_loader, device, len(classes))
    per_class = {
        classes[i]: {
            'total': int(confusion[i].sum()),
            'correct': int(confusion[i, i]),
        }
        for i in range(len(classes))
    }
    metrics = {
        'dataset': 'pratikkayal/PlantDoc-Dataset',
        'license': 'CC-BY-4.0',
        'split': 'official test, model selected on 15% of train',
        'architecture': 'mobilenet_v3_small, init from PlantVillage',
        'classes': classes,
        'train_images': len(train_samples),
        'val_images': len(val_samples),
        'test_images': len(test_samples),
        'epochs': args.epochs,
        'batch': args.batch,
        'device': str(device),
        'training': {
            'lr': args.lr,
            'label_smoothing': args.label_smoothing,
            'strong_aug': args.strong_aug,
            'balanced_sampling': args.balanced,
            'seed': args.seed,
        },
        'best_val_macro_f1': best_f1,
        'test_accuracy': accuracy,
        'test_macro_f1': f1,
        'per_class': per_class,
        'history': history,
        'confusion': confusion.tolist(),
        'gpu_peak_mb': round(torch.cuda.max_memory_allocated() / 1048576, 1) if torch.cuda.is_available() else 0,
    }
    (args.out / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding='utf-8')
    (args.out / 'classes.json').write_text(json.dumps(classes, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'test accuracy={accuracy:.4f} macro_f1={f1:.4f}')

    model.eval()
    dummy = torch.randn(1, 3, args.image_size, args.image_size)
    torch.onnx.export(
        model.cpu(),
        dummy,
        args.out / 'model.onnx',
        input_names=['image'],
        output_names=['logits'],
        dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
        opset_version=17,
        dynamo=False,
    )
    print('onnx:', args.out / 'model.onnx')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
