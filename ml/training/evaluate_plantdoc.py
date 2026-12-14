"""Zero-shot evaluation of the PlantVillage model on PlantDoc (field photos).

PlantDoc is CC-BY-4.0. The mapping below sends each PlantDoc folder to the
closest PlantVillage class; classes without a match are skipped and reported.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.vision import AgroVisionModel

MAPPING = {
    'Apple Scab Leaf': 'Apple___Apple_scab',
    'Apple leaf': 'Apple___healthy',
    'Apple rust leaf': 'Apple___Cedar_apple_rust',
    'Bell_pepper leaf spot': 'Pepper,_bell___Bacterial_spot',
    'Bell_pepper leaf': 'Pepper,_bell___healthy',
    'Blueberry leaf': 'Blueberry___healthy',
    'Cherry leaf': 'Cherry_(including_sour)___healthy',
    'Corn Gray leaf spot': 'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot',
    'Corn leaf blight': 'Corn_(maize)___Northern_Leaf_Blight',
    'Corn rust leaf': 'Corn_(maize)___Common_rust_',
    'Peach leaf': 'Peach___healthy',
    'Potato leaf early blight': 'Potato___Early_blight',
    'Potato leaf late blight': 'Potato___Late_blight',
    'Raspberry leaf': 'Raspberry___healthy',
    'Soyabean leaf': 'Soybean___healthy',
    'Squash Powdery mildew leaf': 'Squash___Powdery_mildew',
    'Strawberry leaf': 'Strawberry___healthy',
    'Tomato Early blight leaf': 'Tomato___Early_blight',
    'Tomato Septoria leaf spot': 'Tomato___Septoria_leaf_spot',
    'Tomato leaf bacterial spot': 'Tomato___Bacterial_spot',
    'Tomato leaf late blight': 'Tomato___Late_blight',
    'Tomato leaf mosaic virus': 'Tomato___Tomato_mosaic_virus',
    'Tomato leaf yellow virus': 'Tomato___Tomato_Yellow_Leaf_Curl_Virus',
    'Tomato leaf': 'Tomato___healthy',
    'Tomato mold leaf': 'Tomato___Leaf_Mold',
    'grape leaf black rot': 'Grape___Black_rot',
    'grape leaf': 'Grape___healthy',
}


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


def main() -> int:
    parser = argparse.ArgumentParser(description='PlantDoc zero-shot evaluation')
    parser.add_argument('--data', type=Path, default=Path('data/agro/plantdoc'))
    parser.add_argument(
        '--model',
        type=Path,
        default=Path('models/agro/plantvillage-mobilenetv3/model.onnx'),
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=Path('ml/training/results/plantdoc-mobilenetv3.json'),
    )
    args = parser.parse_args()

    classes_path = args.model.with_name('classes.json')
    classes = json.loads(classes_path.read_text(encoding='utf-8'))
    model = AgroVisionModel(args.model)
    test_root = args.data / 'test'
    if not test_root.exists():
        # archive layout: PlantDoc-Dataset-master/test
        candidates = list(args.data.glob('*/test'))
        if not candidates:
            raise SystemExit(f'Нет каталога test в {args.data}')
        test_root = candidates[0]

    class_index = {name: i for i, name in enumerate(classes)}
    mapped = {k: v for k, v in MAPPING.items() if v in class_index}
    skipped = sorted(set(MAPPING) - set(mapped))
    confusion = np.zeros((len(classes), len(classes)), dtype=np.int64)
    total = 0
    correct = 0
    top3 = 0
    failures: list[dict[str, str]] = []
    per_class: dict[str, int] = {}

    for folder, target in mapped.items():
        directory = test_root / folder
        if not directory.exists():
            continue
        truth = class_index[target]
        for path in sorted(directory.rglob('*')):
            if path.suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp'}:
                continue
            with Image.open(path) as image:
                probabilities = model.probabilities(image)
            predicted = int(np.argmax(probabilities))
            top = np.argsort(probabilities)[::-1][:3]
            total += 1
            per_class[folder] = per_class.get(folder, 0) + 1
            confusion[truth, predicted] += 1
            if predicted == truth:
                correct += 1
            if truth in top:
                top3 += 1
            if predicted != truth and len(failures) < 20:
                failures.append(
                    {
                        'file': str(path.relative_to(args.data)),
                        'truth': target,
                        'predicted': classes[predicted],
                        'confidence': f'{float(probabilities[predicted]):.3f}',
                    }
                )

    accuracy = correct / max(1, total)
    metrics = {
        'dataset': 'pratikkayal/PlantDoc-Dataset',
        'license': 'CC-BY-4.0',
        'split': 'test',
        'model': str(args.model),
        'images': total,
        'classes_mapped': len(mapped),
        'classes_skipped': skipped,
        'accuracy': accuracy,
        'macro_f1': macro_f1(confusion),
        'top3_accuracy': top3 / max(1, total),
        'per_class_images': per_class,
        'failures': failures,
        'confusion': confusion.tolist(),
        'note': 'PlantDoc — полевые фото; метрика показывает доменный разрыв.',
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'images={total} accuracy={accuracy:.4f} macro_f1={metrics["macro_f1"]:.4f} top3={metrics["top3_accuracy"]:.4f}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
