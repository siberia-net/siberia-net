"""Field-model error analysis and confidence calibration on PlantDoc.

Runs the exported ONNX model over the validation split (15% of train, same seed
as ``finetune_plantdoc.py``) and the official test split. Fits Temperature
Scaling on validation only; reports NLL, Brier, ECE and selective accuracy on
the untouched test split before and after calibration.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.vision import preprocess  # noqa: E402
from kardon.core.calibration import (  # noqa: E402
    fit_temperature,
    model_metrics,
    softmax,
)

IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp'}


def collect(root: Path, classes: list[str]) -> list[tuple[Path, int]]:
    samples: list[tuple[Path, int]] = []
    for index, name in enumerate(classes):
        folder = root / name
        if not folder.exists():
            continue
        for path in sorted(folder.rglob('*')):
            if path.suffix.lower() in IMAGE_SUFFIXES:
                samples.append((path, index))
    return samples


def plantdoc_split(data: Path, seed: int = 42, val_share: float = 0.15) -> dict[str, Any]:
    train_root = data / 'train'
    test_root = data / 'test'
    classes = sorted(
        name for name in (item.name for item in train_root.iterdir() if item.is_dir())
        if len(list((train_root / name).iterdir())) >= 5
    )
    all_samples = collect(train_root, classes)
    rng = random.Random(seed)
    train_samples: list[tuple[Path, int]] = []
    val_samples: list[tuple[Path, int]] = []
    for label in range(len(classes)):
        bucket = [sample for sample in all_samples if sample[1] == label]
        rng.shuffle(bucket)
        cut = max(1, int(len(bucket) * val_share))
        val_samples.extend(bucket[:cut])
        train_samples.extend(bucket[cut:])
    test_samples = collect(test_root, classes)
    return {
        'classes': classes,
        'train': train_samples,
        'val': val_samples,
        'test': test_samples,
    }


def run_logits(session: Any, input_name: str, samples: list[tuple[Path, int]],
               classes: list[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    logits: list[np.ndarray] = []
    labels: list[int] = []
    files: list[str] = []
    for path, label in samples:
        with Image.open(path) as image:
            tensor = preprocess(image.convert('RGB'))
        out = session.run(None, {input_name: tensor})[0][0]
        logits.append(np.asarray(out, dtype=np.float64))
        labels.append(label)
        files.append(path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path))
    return np.stack(logits), np.asarray(labels, dtype=np.int64), files


def per_class_analysis(probabilities: np.ndarray, labels: np.ndarray,
                       classes: list[str]) -> dict[str, Any]:
    predicted = probabilities.argmax(axis=1)
    rows = []
    for index, name in enumerate(classes):
        tp = int(((labels == index) & (predicted == index)).sum())
        fp = int(((labels != index) & (predicted == index)).sum())
        fn = int(((labels == index) & (predicted != index)).sum())
        support = int((labels == index).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({
            'class': name,
            'support': support,
            'tp': tp,
            'fp': fp,
            'fn': fn,
            'precision': round(precision, 3),
            'recall': round(recall, 3),
            'f1': round(f1, 3),
        })
    rows.sort(key=lambda row: (row['f1'], row['support']))
    confusions: dict[tuple[int, int], int] = {}
    for truth, pred in zip(labels.tolist(), predicted.tolist()):
        if truth != pred:
            confusions[(truth, pred)] = confusions.get((truth, pred), 0) + 1
    pairs = [
        {'truth': classes[a], 'predicted': classes[b], 'count': count,
         'share_of_errors': round(count / max(1, int((labels != predicted).sum())), 3)}
        for (a, b), count in sorted(confusions.items(), key=lambda kv: -kv[1])[:10]
    ]
    return {
        'macro_f1': round(float(np.mean([row['f1'] for row in rows])), 4),
        'worst_classes': rows[:10],
        'top_confusions': pairs,
        'errors': int((labels != predicted).sum()),
    }


def duplicate_check(data: Path, split: dict[str, Any]) -> dict[str, Any]:
    import hashlib

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    train_hashes = {digest(path) for path, _ in split['train']}
    val_hashes = {digest(path) for path, _ in split['val']}
    test = split['test']
    exact = [path for path, _ in test if digest(path) in train_hashes | val_hashes]
    return {
        'test_images': len(test),
        'exact_duplicates_with_train_or_val': len(exact),
        'files': [str(path.relative_to(ROOT)) for path in exact[:10]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description='PlantDoc error analysis and calibration')
    parser.add_argument('--model-dir', type=Path, default=Path('models/agro/plantdoc-mobilenetv3-v2'))
    parser.add_argument('--data', type=Path, default=Path('data/agro/plantdoc/PlantDoc-Dataset-master'))
    parser.add_argument('--out', type=Path, default=None)
    parser.add_argument('--write-calibration', action='store_true')
    args = parser.parse_args()

    model_dir = args.model_dir.resolve()
    args.data = args.data.resolve()
    classes = json.loads((model_dir / 'classes.json').read_text(encoding='utf-8'))
    import onnxruntime as ort

    session = ort.InferenceSession(str(model_dir / 'model.onnx'), providers=['CPUExecutionProvider'])
    input_name = session.get_inputs()[0].name
    split = plantdoc_split(args.data)
    assert split['classes'] == classes, 'class order differs from metrics.json'

    val_logits, val_labels, _ = run_logits(session, input_name, split['val'], classes)
    test_logits, test_labels, test_files = run_logits(session, input_name, split['test'], classes)

    temperature = fit_temperature(val_logits, val_labels)
    raw_test = model_metrics(softmax(test_logits, 1.0), test_labels)
    cal_test = model_metrics(softmax(test_logits, temperature), test_labels)
    raw_val = model_metrics(softmax(val_logits, 1.0), val_labels)
    cal_val = model_metrics(softmax(val_logits, temperature), val_labels)
    analysis = per_class_analysis(softmax(test_logits, temperature), test_labels, classes)
    duplicates = duplicate_check(args.data, split)

    # Confidence of wrong predictions: how often high confidence is wrong.
    cal_probs = softmax(test_logits, temperature)
    wrong = cal_probs.argmax(axis=1) != test_labels
    wrong_high = int((wrong & (cal_probs.max(axis=1) >= 0.7)).sum())
    high_total = int((cal_probs.max(axis=1) >= 0.7).sum())
    error_rows = []
    for path, truth, prob in zip(test_files, test_labels.tolist(), cal_probs):
        if int(prob.argmax()) != truth:
            error_rows.append({
                'file': path,
                'truth': classes[truth],
                'predicted': classes[int(prob.argmax())],
                'confidence': round(float(prob.max()), 3),
            })
    error_rows.sort(key=lambda row: -row['confidence'])

    result = {
        'model': model_dir.name,
        'dataset': 'pratikkayal/PlantDoc-Dataset',
        'license': 'CC-BY-4.0',
        'protocol': 'Temperature Scaling fitted on 15% of train (seed 42); evaluated on official test',
        'val_images': len(val_labels),
        'test_images': len(test_labels),
        'temperature': temperature,
        'validation': {'raw': raw_val, 'calibrated': cal_val},
        'test': {'raw': raw_test, 'calibrated': cal_test},
        'error_analysis': analysis,
        'high_confidence_errors': {
            'threshold': 0.7,
            'high_confidence_predictions': high_total,
            'wrong_among_high': wrong_high,
            'errors_above_threshold': [row for row in error_rows if row['confidence'] >= 0.7],
        },
        'top_errors_by_confidence': error_rows[:12],
        'duplicates': duplicates,
    }
    out = args.out or (ROOT / 'ml' / 'training' / 'results' / f'{model_dir.name}-calibration.json')
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

    if args.write_calibration:
        payload = {
            'method': 'temperature_scaling',
            'temperature': temperature,
            'fitted_on': 'PlantDoc 15% train validation split (seed 42)',
            'val_images': len(val_labels),
            'note': (
                'Temperature scaling changes confidence only; predicted class is unchanged. '
                'Calibrate on validation, evaluate on test.'
            ),
            'test': {
                'accuracy': cal_test['accuracy'],
                'nll_before': raw_test['nll'],
                'nll_after': cal_test['nll'],
                'brier_before': raw_test['brier'],
                'brier_after': cal_test['brier'],
                'ece_before': raw_test['ece']['ece'],
                'ece_after': cal_test['ece']['ece'],
            },
        }
        (model_dir / 'calibration.json').write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8'
        )

    print(f"model={model_dir.name} T={temperature}")
    print(f"val  nll {raw_val['nll']} -> {cal_val['nll']}  ece {raw_val['ece']['ece']} -> {cal_val['ece']['ece']}")
    print(f"test acc={cal_test['accuracy']} nll {raw_test['nll']} -> {cal_test['nll']} brier {raw_test['brier']} -> {cal_test['brier']} ece {raw_test['ece']['ece']} -> {cal_test['ece']['ece']}")
    print(f"macro_f1={analysis['macro_f1']} errors={analysis['errors']} wrong_high={wrong_high}/{high_total}")
    print('selective:', [(row['threshold'], row['coverage'], row['accuracy']) for row in cal_test['selective']])
    print('written', out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
