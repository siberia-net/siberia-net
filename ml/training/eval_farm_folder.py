"""Оценка активной модели на реальных фото хозяйства.

Ожидает папку с подпапками-метками:

    pilot/
      apple_scab/*.jpg
      healthy/*.jpg

или CSV-манифест `file;label`. Метки сопоставляются с классами модели через
`--mapping labels.json` ({"apple_scab": "Apple Scab Leaf"}), по умолчанию —
как есть. Предобработка — та же, что в приложении.

    python ml/training/eval_farm_folder.py data/pilot --mapping labels.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.vision import AgroVisionModel  # noqa: E402

SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp'}
BINS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]


def collect(folder: Path, manifest: Path | None) -> list[tuple[Path, str]]:
    items: list[tuple[Path, str]] = []
    if manifest is not None:
        with manifest.open(encoding='utf-8', newline='') as handle:
            for row in csv.reader(handle, delimiter=';'):
                if not row or row[0].lower() in ('file', 'path'):
                    continue
                path = Path(row[0])
                if not path.is_absolute():
                    path = folder / path
                if path.exists() and len(row) > 1 and row[1].strip():
                    items.append((path, row[1].strip()))
        return items
    for label_dir in sorted(path for path in folder.iterdir() if path.is_dir()):
        for path in sorted(label_dir.rglob('*')):
            if path.is_file() and path.suffix.lower() in SUFFIXES:
                items.append((path, label_dir.name))
    return items


def summarize(rows: list[tuple[str, str, float]], labels: list[str]) -> dict[str, object]:
    """rows: (истинная метка, прогноз, уверенность)."""
    total = len(rows)
    correct = sum(1 for truth, pred, _ in rows if truth == pred)
    per_label: dict[str, dict[str, float]] = {}
    for label in labels:
        tp = sum(1 for truth, pred, _ in rows if truth == label and pred == label)
        fp = sum(1 for truth, pred, _ in rows if truth != label and pred == label)
        fn = sum(1 for truth, pred, _ in rows if truth == label and pred != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
        per_label[label] = {
            'support': tp + fn,
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4),
        }
    ece = 0.0
    bins = []
    for low, high in zip(BINS, BINS[1:]):
        chunk = [(pred == truth, conf) for truth, pred, conf in rows if low <= conf < high]
        if not chunk:
            continue
        accuracy = sum(1 for ok, _ in chunk if ok) / len(chunk)
        mean_conf = sum(conf for _, conf in chunk) / len(chunk)
        ece += len(chunk) / total * abs(accuracy - mean_conf) if total else 0.0
        bins.append(
            {
                'range': f'{low:.1f}-{min(high, 1.0):.1f}',
                'count': len(chunk),
                'accuracy': round(accuracy, 4),
                'mean_confidence': round(mean_conf, 4),
            }
        )
    confusions = Counter((truth, pred) for truth, pred, _ in rows if truth != pred)
    return {
        'images': total,
        'accuracy': round(correct / total, 4) if total else 0.0,
        'macro_f1': round(
            sum(item['f1'] for item in per_label.values()) / len(per_label), 4
        )
        if per_label
        else 0.0,
        'ece': round(ece, 4),
        'per_label': per_label,
        'calibration': bins,
        'confusions': [
            {'truth': truth, 'predicted': pred, 'count': count}
            for (truth, pred), count in confusions.most_common(8)
        ],
    }


def evaluate(
    folder: Path,
    model: AgroVisionModel,
    mapping: dict[str, str],
    manifest: Path | None = None,
) -> dict[str, object]:
    rows: list[tuple[str, str, float]] = []
    skipped = 0
    classes = model.classes
    for path, label in collect(folder, manifest):
        truth = mapping.get(label, label)
        try:
            with Image.open(path) as image:
                probabilities = model.probabilities(image)
        except (OSError, ValueError):
            skipped += 1
            continue
        index = int(np.argmax(probabilities))
        rows.append((truth, classes[index], float(probabilities[index])))
    labels = sorted({truth for truth, _, _ in rows})
    summary = summarize(rows, labels)
    summary['skipped'] = skipped
    summary['model'] = model.model_name
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description='Оценка модели на фото хозяйства')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--model', type=Path, default=None, help='путь к ONNX')
    parser.add_argument('--mapping', type=Path, default=None, help='метка → класс модели')
    parser.add_argument('--manifest', type=Path, default=None, help='CSV: file;label')
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'ml' / 'training' / 'results')
    args = parser.parse_args()
    if not args.folder.exists():
        raise SystemExit(f'Нет папки: {args.folder}')

    model_path = args.model
    if model_path is None:
        from kardon.agro.models import active_model_id, model_dir

        model_path = model_dir(active_model_id()) / 'model.onnx'
    if not model_path.exists():
        raise SystemExit(f'Нет ONNX-модели: {model_path}')
    mapping: dict[str, str] = {}
    if args.mapping:
        mapping = json.loads(args.mapping.read_text(encoding='utf-8'))

    model = AgroVisionModel(model_path)
    summary = evaluate(args.folder, model, mapping, args.manifest)
    stamp = datetime.now(UTC).strftime('%Y%m%d-%H%M%S')
    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.out_dir / f'farm-{stamp}.json'
    md_path = args.out_dir / f'farm-{stamp}.md'
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    lines = [
        '# Оценка на фото хозяйства',
        '',
        f"- Модель: `{summary['model']}`",
        f"- Фото: {summary['images']} (пропущено {summary['skipped']})",
        f"- Accuracy: **{summary['accuracy']:.4f}**",
        f"- Macro-F1: **{summary['macro_f1']:.4f}**",
        f"- ECE: {summary['ece']:.4f}",
        '',
        '| Класс | Поддержка | Precision | Recall | F1 |',
        '|---|---:|---:|---:|---:|',
    ]
    for label, item in summary['per_label'].items():
        lines.append(
            f"| {label} | {item['support']} | {item['precision']:.3f} | "
            f"{item['recall']:.3f} | {item['f1']:.3f} |"
        )
    if summary['images'] < 30:
        lines += ['', '> Меньше 30 фото: оценка предварительная, не для отчёта.']
    md_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({**summary, 'json': str(json_path), 'md': str(md_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
