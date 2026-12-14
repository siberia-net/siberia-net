"""Pilot report: PlantDoc v2 on real field photos.

Runs the exported ONNX model over the official PlantDoc test split and writes a
human-readable report with per-class accuracy, top confusions and calibration.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.vision import AgroVisionModel

MODEL_DIR = ROOT / 'models' / 'agro' / 'plantdoc-mobilenetv3-v2'
DATA = ROOT / 'data' / 'agro' / 'plantdoc' / 'PlantDoc-Dataset-master' / 'test'
REPORT = ROOT / 'docs' / 'agro' / 'PILOT_PLANTDOC.md'
RESULT = ROOT / 'ml' / 'training' / 'results' / 'plantdoc-v2-pilot.json'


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
    classes = json.loads((MODEL_DIR / 'classes.json').read_text(encoding='utf-8'))
    index = {name: i for i, name in enumerate(classes)}
    model = AgroVisionModel(MODEL_DIR / 'model.onnx')
    confusion = np.zeros((len(classes), len(classes)), dtype=np.int64)
    confidences: list[tuple[float, bool]] = []
    total = 0

    for folder in classes:
        directory = DATA / folder
        if not directory.exists():
            continue
        for path in sorted(directory.rglob('*')):
            if path.suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp'}:
                continue
            with Image.open(path) as image:
                probabilities = model.probabilities(image)
            truth = index[folder]
            predicted = int(np.argmax(probabilities))
            confusion[truth, predicted] += 1
            confidences.append((float(probabilities[predicted]), predicted == truth))
            total += 1

    correct = int(np.trace(confusion))
    accuracy = correct / max(1, total)
    per_class = []
    for i, name in enumerate(classes):
        count = int(confusion[i].sum())
        if count:
            per_class.append((name, count, int(confusion[i, i]), int(confusion[i, i]) / count))
    per_class.sort(key=lambda item: item[3])

    pairs: Counter[tuple[str, str]] = Counter()
    for i, name in enumerate(classes):
        for j, other in enumerate(classes):
            if i != j and confusion[i, j]:
                pairs[(name, other)] = int(confusion[i, j])

    bins = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)]
    calibration = []
    for low, high in bins:
        selected = [item for item in confidences if low <= item[0] < high]
        if selected:
            calibration.append(
                (low, high, len(selected), sum(1 for _, ok in selected if ok) / len(selected))
            )

    result = {
        'model': str(MODEL_DIR),
        'dataset': 'pratikkayal/PlantDoc-Dataset test',
        'license': 'CC-BY-4.0',
        'images': total,
        'accuracy': accuracy,
        'macro_f1': macro_f1(confusion),
        'per_class': [
            {'class': name, 'images': count, 'correct': hit, 'accuracy': acc}
            for name, count, hit, acc in per_class
        ],
        'top_confusions': [
            {'truth': truth, 'predicted': predicted, 'count': count}
            for (truth, predicted), count in pairs.most_common(5)
        ],
        'calibration': [
            {'low': low, 'high': high, 'images': count, 'accuracy': acc}
            for low, high, count, acc in calibration
        ],
    }
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

    lines = [
        '# Пилот: PlantDoc v2 на полевых фото',
        '',
        f'Дата: {date.today().isoformat()}. Модель: `plantdoc-mobilenetv3-v2`.',
        'Данные: `pratikkayal/PlantDoc-Dataset`, тестовый сплит, лицензия CC-BY-4.0.',
        'Это измерение доменного разрыва, а не полевая приёмка хозяйства.',
        '',
        '## Итог',
        '',
        f'- Изображений: **{total}**',
        f'- Accuracy: **{accuracy:.4f}**',
        f'- Macro-F1: **{macro_f1(confusion):.4f}**',
        '',
        '## Худшие классы',
        '',
        '| Класс | Фото | Верно | Accuracy |',
        '|---|---:|---:|---:|',
    ]
    for name, count, hit, acc in per_class[:8]:
        lines.append(f'| {name} | {count} | {hit} | {acc:.2f} |')

    lines += [
        '',
        '## Частые ошибки',
        '',
        '| Истина | Предсказано | Раз |',
        '|---|---|---:|',
    ]
    for (truth, predicted), count in pairs.most_common(5):
        lines.append(f'| {truth} | {predicted} | {count} |')

    lines += [
        '',
        '## Калибровка уверенности',
        '',
        '| Уверенность | Фото | Точность |',
        '|---|---:|---:|',
    ]
    for low, high, count, acc in calibration:
        lines.append(f'| {low:.2f}–{high:.2f} | {count} | {acc:.2f} |')

    lines += [
        '',
        '## Вывод',
        '',
        '- Модель пригодна как черновой помощник, не как автоматическое решение.',
        '- Ошибки концентрируются в похожих классах; решение принимает специалист.',
        '- Нужны собственные фото хозяйства и подтверждённая разметка.',
        '',
        f'Машиночитаемый результат: `{RESULT.relative_to(ROOT)}`.',
        '',
    ]
    REPORT.write_text('\n'.join(lines), encoding='utf-8')
    print(f'images={total} accuracy={accuracy:.4f} f1={macro_f1(confusion):.4f}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
