"""Field-model error analysis and confidence calibration on PlantDoc.

Runs the exported ONNX model over the validation split (15% of train, same seed
as ``finetune_plantdoc.py``) and the official test split. Fits Temperature
Scaling on validation only; reports NLL, Brier, ECE and selective accuracy on
the untouched test split before and after calibration.
"""

from __future__ import annotations

import argparse
import json
import math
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


def plantdoc_split(
    data: Path,
    seed: int = 42,
    val_share: float = 0.15,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if manifest is not None:
        classes = list(manifest['classes'])
        index = {name: i for i, name in enumerate(classes)}
        buckets: dict[str, list[tuple[Path, int]]] = {'train': [], 'val': [], 'test': []}
        for item in manifest['files']:
            split = str(item.get('split'))
            if split not in buckets:
                continue
            path = (data / str(item['path'])).resolve()
            if not path.is_file():
                raise SystemExit(f'Missing manifest image: {path}')
            buckets[split].append((path, index[str(item['class'])]))
        return {
            'classes': classes,
            'train': buckets['train'],
            'val': buckets['val'],
            'test': buckets['test'],
            'protocol': f"group-disjoint {manifest['name']}@{manifest['version']}",
            'manifest_name': manifest.get('name'),
            'manifest_version': manifest.get('version'),
            'manifest_digest': manifest.get('content_digest'),
            'groups': manifest.get('files', []),
        }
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
        'protocol': '15% of official train (seed 42) validation; official test',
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


def duplicate_check(data: Path, split: dict[str, Any], manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    import hashlib

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    train_hashes = {digest(path) for path, _ in split['train']}
    val_hashes = {digest(path) for path, _ in split['val']}
    test = split['test']
    exact = [path for path, _ in test if digest(path) in train_hashes | val_hashes]
    result: dict[str, Any] = {
        'test_images': len(test),
        'exact_duplicates_with_train_or_val': len(exact),
        'files': [str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path) for path in exact[:10]],
    }
    if manifest is not None:
        groups: dict[str, set[str]] = {}
        for item in manifest.get('files', []):
            groups.setdefault(str(item.get('group')), set()).add(str(item.get('split')))
        result['groups_crossing_splits'] = sum(1 for values in groups.values() if len(values) > 1)
        result['manifest_digest'] = manifest.get('content_digest')
        result['hamming_threshold'] = (manifest.get('audit') or {}).get('hamming_threshold')
    return result


def wilson_interval(correct: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total <= 0:
        return None
    p = correct / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return [round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)]


def risk_coverage(probabilities: np.ndarray, labels: np.ndarray,
                  coverages: tuple[float, ...] = (0.1, 0.25, 0.5, 0.75, 0.9, 1.0)) -> list[dict[str, Any]]:
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    order = np.argsort(-confidence, kind='stable')
    rows: list[dict[str, Any]] = []
    n = len(labels)
    for coverage in coverages:
        accepted = max(1, int(round(n * coverage))) if n else 0
        chosen = order[:accepted]
        rows.append({
            'coverage': round(accepted / n, 4) if n else 0.0,
            'accepted': accepted,
            'accuracy': round(float(correct[chosen].mean()), 4) if accepted else None,
            'risk': round(float(1 - correct[chosen].mean()), 4) if accepted else None,
        })
    return rows


def reliability_bins(
    probabilities: np.ndarray,
    labels: np.ndarray,
    n_bins: int = 10,
) -> list[dict[str, Any]]:
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    rows: list[dict[str, Any]] = []
    for index in range(n_bins):
        low, high = float(edges[index]), float(edges[index + 1])
        if index == n_bins - 1:
            mask = (confidence >= low) & (confidence <= high)
        else:
            mask = (confidence >= low) & (confidence < high)
        count = int(mask.sum())
        accuracy = round(float(correct[mask].mean()), 4) if count else None
        mean_conf = round(float(confidence[mask].mean()), 4) if count else None
        rows.append({
            'low': round(low, 2),
            'high': round(high, 2),
            'count': count,
            'accuracy': accuracy,
            'confidence': mean_conf,
            'gap': round(accuracy - mean_conf, 4) if accuracy is not None and mean_conf is not None else None,
        })
    return rows


def band_accuracy(probabilities: np.ndarray, labels: np.ndarray) -> list[dict[str, Any]]:
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    rows = []
    for name, low, high in (('low', 0.0, 0.55), ('medium', 0.55, 0.70), ('high', 0.70, 1.0001)):
        mask = (confidence >= low) & (confidence < high)
        count = int(mask.sum())
        rows.append({
            'band': name,
            'low': low,
            'high': min(high, 1.0),
            'images': count,
            'coverage': round(count / len(labels), 4) if len(labels) else 0.0,
            'accuracy': round(float(correct[mask].mean()), 4) if count else None,
            'errors': int((~correct & mask).sum()),
        })
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description='PlantDoc error analysis and calibration')
    parser.add_argument('--model-dir', type=Path, default=Path('models/agro/plantdoc-mobilenetv3-v2'))
    parser.add_argument('--data', type=Path, default=Path('data/agro/plantdoc/PlantDoc-Dataset-master'))
    parser.add_argument('--manifest', type=Path, default=None)
    parser.add_argument('--out', type=Path, default=None)
    parser.add_argument('--write-calibration', action='store_true')
    args = parser.parse_args()

    model_dir = args.model_dir.resolve()
    args.data = args.data.resolve()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8')) if args.manifest else None
    classes = json.loads((model_dir / 'classes.json').read_text(encoding='utf-8'))
    import onnxruntime as ort

    session = ort.InferenceSession(str(model_dir / 'model.onnx'), providers=['CPUExecutionProvider'])
    input_name = session.get_inputs()[0].name
    split = plantdoc_split(args.data, manifest=manifest)
    assert split['classes'] == classes, 'class order differs from metrics.json'

    val_logits, val_labels, _ = run_logits(session, input_name, split['val'], classes)
    test_logits, test_labels, test_files = run_logits(session, input_name, split['test'], classes)

    temperature = fit_temperature(val_logits, val_labels)
    raw_test = model_metrics(softmax(test_logits, 1.0), test_labels)
    cal_test = model_metrics(softmax(test_logits, temperature), test_labels)
    raw_val = model_metrics(softmax(val_logits, 1.0), val_labels)
    cal_val = model_metrics(softmax(val_logits, temperature), val_labels)
    cal_probs = softmax(test_logits, temperature)
    analysis = per_class_analysis(cal_probs, test_labels, classes)
    duplicates = duplicate_check(args.data, split, manifest)
    correct_test = int((cal_test['accuracy'] * len(test_labels)))
    calibration_payload = {
        'method': 'temperature_scaling',
        'temperature': temperature,
        'fitted_on': (
            f"{split['manifest_name']}@{split['manifest_version']} validation split"
            if manifest else 'PlantDoc 15% train validation split (seed 42)'
        ),
        'val_images': len(val_labels),
        'note': (
            'Temperature scaling changes confidence only; predicted class is unchanged. '
            'Calibrate on validation, evaluate on independent test.'
        ),
        'test': {
            'accuracy': cal_test['accuracy'],
            'accuracy_ci95': wilson_interval(correct_test, len(test_labels)),
            'nll_before': raw_test['nll'],
            'nll_after': cal_test['nll'],
            'brier_before': raw_test['brier'],
            'brier_after': cal_test['brier'],
            'ece_before': raw_test['ece']['ece'],
            'ece_after': cal_test['ece']['ece'],
            'test_images': len(test_labels),
            'selective': cal_test['selective'],
            'risk_coverage': risk_coverage(cal_probs, test_labels),
            'reliability': reliability_bins(cal_probs, test_labels),
            'band_accuracy': band_accuracy(cal_probs, test_labels),
            'errors': int((cal_probs.argmax(axis=1) != test_labels).sum()),
        },
        'dataset': split.get('manifest_name') or 'plantdoc-official',
        'manifest_digest': split.get('manifest_digest'),
    }

    # Confidence of wrong predictions: how often high confidence is wrong.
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
        'dataset': split.get('manifest_name') or 'pratikkayal/PlantDoc-Dataset',
        'manifest_digest': split.get('manifest_digest'),
        'license': 'CC-BY-4.0',
        'protocol': f"Temperature Scaling fitted on validation only ({split['protocol']}); evaluated on independent test",
        'val_images': len(val_labels),
        'test_images': len(test_labels),
        'temperature': temperature,
        'accuracy_ci95': wilson_interval(correct_test, len(test_labels)),
        'validation': {'raw': raw_val, 'calibrated': cal_val},
        'test': {'raw': raw_test, 'calibrated': cal_test},
        'risk_coverage': risk_coverage(cal_probs, test_labels),
        'band_accuracy': band_accuracy(cal_probs, test_labels),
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
        (model_dir / 'calibration.json').write_text(
            json.dumps(calibration_payload, ensure_ascii=False, indent=2), encoding='utf-8'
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
