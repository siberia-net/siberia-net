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
from torchvision.models import (
    EfficientNet_B0_Weights,
    MobileNet_V3_Large_Weights,
    MobileNet_V3_Small_Weights,
    efficientnet_b0,
    mobilenet_v3_large,
    mobilenet_v3_small,
)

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


def collect_manifest(root: Path, manifest: dict, split: str, classes: list[str]) -> list[tuple[Path, int]]:
    index = {name: i for i, name in enumerate(classes)}
    samples: list[tuple[Path, int]] = []
    for item in manifest['files']:
        if item.get('split') != split:
            continue
        path = root / str(item['path'])
        if not path.is_file():
            raise SystemExit(f'Missing manifest image: {path}')
        samples.append((path, index[str(item['class'])]))
    return samples


def build_model(arch: str, n_classes: int, pretrained: bool = False) -> tuple[nn.Module, str]:
    if arch == 'mobilenet_v3_small':
        model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None)
        model.classifier[3] = nn.Linear(model.classifier[3].in_features, n_classes)
        return model, 'classifier.3'
    if arch == 'mobilenet_v3_large':
        model = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.IMAGENET1K_V1 if pretrained else None)
        model.classifier[3] = nn.Linear(model.classifier[3].in_features, n_classes)
        return model, 'classifier.3'
    if arch == 'efficientnet_b0':
        model = efficientnet_b0(weights=EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None)
        model.classifier[1] = nn.Linear(model.classifier[1].in_features, n_classes)
        return model, 'classifier.1'
    raise SystemExit(f'Unknown architecture: {arch}')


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
    parser.add_argument('--manifest', type=Path, default=None, help='group-disjoint clean manifest (split_list)')
    parser.add_argument('--cache-root', type=Path, default=None, help='optional 512px training cache built by build_plantdoc_cache.py')
    parser.add_argument('--init', type=Path, default=Path('models/agro/plantvillage-mobilenetv3/model.pt'))
    parser.add_argument('--out', type=Path, default=Path('models/agro/plantdoc-mobilenetv3'))
    parser.add_argument('--arch', choices=['mobilenet_v3_small', 'mobilenet_v3_large', 'efficientnet_b0'], default='mobilenet_v3_small')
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
    parser.add_argument('--imagenet', action='store_true', help='initialize from ImageNet weights instead of PlantVillage checkpoint')
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    manifest = None
    if args.manifest:
        manifest_path = args.manifest.resolve()
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        data_root = args.data.resolve()
        classes = list(manifest['classes'])
        train_samples = collect_manifest(data_root, manifest, 'train', classes)
        val_samples = collect_manifest(data_root, manifest, 'val', classes)
        test_samples = collect_manifest(data_root, manifest, 'test', classes)
        split_description = (
            f"group-disjoint {manifest['name']}@{manifest['version']} "
            f"(test 20%, val 15%, seed {manifest.get('audit', {}).get('seed', args.seed)})"
        )
        manifest_digest = manifest.get('content_digest', '')
        if not (train_samples and val_samples and test_samples):
            raise SystemExit('Manifest split is empty; rebuild plantdoc-clean.json')
    else:
        data_root = args.data.resolve()
        train_root = args.data / 'train'
        test_root = args.data / 'test'
        classes = sorted(
            name
            for name in (item.name for item in train_root.iterdir() if item.is_dir())
            if len(list((train_root / name).iterdir())) >= 5
        )
        all_samples = collect(train_root, classes)
        rng = random.Random(args.seed)
        train_samples = []
        val_samples = []
        for label in range(len(classes)):
            bucket = [sample for sample in all_samples if sample[1] == label]
            rng.shuffle(bucket)
            cut = max(1, int(len(bucket) * args.val_share))
            val_samples.extend(bucket[:cut])
            train_samples.extend(bucket[cut:])
        test_samples = collect(test_root, classes)
        split_description = 'official test, model selected on 15% of train'
        manifest_digest = ''
    print(f'classes={len(classes)} train={len(train_samples)} val={len(val_samples)} test={len(test_samples)}')
    if args.cache_root:
        cache_root = args.cache_root.resolve()

        def cached(samples: list[tuple[Path, int]]) -> list[tuple[Path, int]]:
            mapped = []
            for path, label in samples:
                try:
                    relative = path.resolve().relative_to(data_root)
                except ValueError:
                    mapped.append((path, label))
                    continue
                target = cache_root / relative.with_suffix('.jpg')
                mapped.append((target if target.is_file() else path, label))
            return mapped

        train_samples = cached(train_samples)
        val_samples = cached(val_samples)
    # Correctness guard for the clean protocol: every duplicate group lives in one split.
    train_paths = {str(path.resolve()) for path, _ in train_samples}
    val_paths = {str(path.resolve()) for path, _ in val_samples}
    test_paths = {str(path.resolve()) for path, _ in test_samples}
    if train_paths & val_paths or train_paths & test_paths or val_paths & test_paths:
        raise SystemExit('Split overlap detected')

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
        FolderDataset(data_root, train_samples, train_transform),
        batch_size=args.batch,
        shuffle=sampler is None,
        sampler=sampler,
        num_workers=args.workers,
        pin_memory=torch.cuda.is_available(),
        persistent_workers=args.workers > 0,
    )
    val_loader = DataLoader(
        FolderDataset(data_root, val_samples, test_transform),
        batch_size=args.batch,
        shuffle=False,
        num_workers=args.workers,
        persistent_workers=args.workers > 0,
    )
    test_loader = DataLoader(
        FolderDataset(data_root, test_samples, test_transform),
        batch_size=args.batch,
        shuffle=False,
        num_workers=0,
    )

    model, head_key = build_model(args.arch, len(classes), pretrained=args.imagenet)
    init_used = ''
    if args.imagenet:
        init_used = f'{args.arch} ImageNet-1K'
    elif args.init.exists() and args.arch == 'mobilenet_v3_small':
        payload = torch.load(args.init, map_location='cpu')
        state = {
            key: value
            for key, value in payload['state_dict'].items()
            if not key.startswith(head_key)
        }
        missing, unexpected = model.load_state_dict(state, strict=False)
        init_used = 'PlantVillage MobileNetV3-Small'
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
                    'architecture': args.arch,
                    'dataset': manifest['name'] if manifest else 'pratikkayal/PlantDoc-Dataset',
                    'license': 'CC-BY-4.0',
                    'init': init_used,
                    'manifest_digest': manifest_digest,
                },
                args.out / 'model.pt',
            )

    model.load_state_dict(torch.load(args.out / 'model.pt', map_location=device)['state_dict'])
    accuracy, f1, confusion = evaluate(model, test_loader, device, len(classes))
    per_class: dict[str, dict[str, float | int]] = {}
    for i in range(len(classes)):
        tp = int(confusion[i, i])
        fp = int(confusion[:, i].sum() - tp)
        fn = int(confusion[i, :].sum() - tp)
        support = int(confusion[i].sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        class_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[classes[i]] = {
            'support': support,
            'total': support,
            'correct': tp,
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(class_f1, 4),
        }
    metrics = {
        'dataset': 'pratikkayal/PlantDoc-Dataset' if not manifest else manifest.get('source', 'pratikkayal/PlantDoc-Dataset'),
        'manifest': manifest['name'] if manifest else 'plantdoc@official',
        'manifest_version': manifest.get('version') if manifest else None,
        'manifest_digest': manifest_digest or None,
        'license': 'CC-BY-4.0',
        'split': split_description,
        'architecture': f'{args.arch}{", init from " + init_used if init_used else ""}',
        'classes': classes,
        'train_images': len(train_samples),
        'val_images': len(val_samples),
        'test_images': len(test_samples),
        'epochs': args.epochs,
        'batch': args.batch,
        'device': str(device),
        'torch': torch.__version__,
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
