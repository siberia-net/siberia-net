# ML-оценка моделей KARDON 4.0.0-rc.1

Дата: 2026-12-17 (актуализировано для KARDON 4.0.0-rc.1; протоколы от 2026-12-15).
Документ описывает два очищенных протокола: **PlantDoc Clean** (полевая диагностика)
и **PlantVillage Clean** (лабораторная альтернатива), а также историю прежних метрик.
Сводное сравнение с Dummy и HOG + LinearSVC — в `docs/agro/MODEL_COMPARISON.md`.
Изображения датасетов остаются локально и в Git не входят; в репозитории — только
манифесты с контрольными суммами.

## 1. Полевая модель: EfficientNet-B0 · PlantDoc Clean

- **Модель по умолчанию:** `plantdoc-efficientnet-b0-clean` (EfficientNet-B0,
  torchvision BSD-3-Clause, инициализация ImageNet-1K, 27 классов, ONNX CPU).
- **Данные:** `pratikkayal/PlantDoc-Dataset` (CC-BY-4.0).
- **Манифест:** `ml/datasets/plantdoc-clean.json`, digest
  `5a1c6a0c33d3777416e71b828e9dc1e255fa0dbbe220c790774cfbad8e670797`.
- **Подготовка:** `ml/training/prepare_plantdoc_clean.py`.

### 1.1. Очищенный протокол

- SHA-256 + детерминированный 64-битный dHash (PIL LANCZOS 9×8, не зависит от
  ОС-кодека); группы — связные компоненты при равном SHA-256 или Hamming(dHash) ≤ 8.
- Исключены 35 групп (72 фото) с конфликтующими метками (один/почти одинаковый кадр
  размечен разными болезнями) и редкий класс (2 фото).
- Групповой стратифицированный split (seed 42):
  **train 1619 / val 377 / test 502**; групп, пересекающих сплиты, — **0**.
- Проверка целостности: `python -m kardon.core.datasets verify --manifest
  ml/datasets/plantdoc-clean.json --root data/agro/plantdoc/PlantDoc-Dataset-master`.

### 1.2. Обучение и выбор модели

- Архитектура: EfficientNet-B0, ImageNet-1K init; 12 эпох, batch 32, AdamW
  lr 2e-4, cosine schedule, label smoothing 0.05, `RandomResizedCrop(224, 0.55–1.0)`,
  HorizontalFlip, Rotation ±18°, ColorJitter. Тот же рецепт, что у базовой
  MobileNetV3-Small clean-модели; подбор гиперпараметров по тесту не выполнялся.
- Ускорение обучения: локальный кэш 512 px (`build_plantdoc_cache.py`) для train/val;
  итоговая оценка и калибровка — по оригиналам через ONNX + `kardon.agro.vision.preprocess`.
- Выбор контрольной точки: по macro-F1 на **val**. Лучшая эпоха — 10,
  **val macro-F1 = 0.7079** (у MobileNetV3-Small clean — 0.5684).
- Калибровка Temperature Scaling обучена **только на val** (377 фото): **T = 0.9166**.
- GPU-пик обучения: 1461.8 МБ (RTX 3050, `metrics.json`).

### 1.3. Результаты на тесте 502 фото (27 классов)

> Clean test уже использовался при разработке моделей (сравнение с MobileNetV3-Small
> clean). Поэтому эти числа — **развивающая оценка**, а не свежий независимый тест
> для бесконечного выбора моделей. Выбор архитектуры и эпохи сделан по validation.

| Метрика | MobileNetV3-Small clean (baseline) | EfficientNet-B0 clean (активная) |
|---|---:|---:|
| Accuracy | 0.5817 | **0.7032** |
| 95% ДИ accuracy (Wilson) | 0.5381–0.6240 | **0.6618–0.7415** |
| Macro-F1 | 0.5509 | **0.6834** |
| NLL (до → после T) | 1.2779 → 1.2595 | **0.9479 → 0.9371** |
| Brier (до → после T) | 0.5334 → 0.5326 | **0.4069 → 0.4053** |
| ECE (до → после T) | 0.0453 → 0.0475 | **0.0354 → 0.0405** |
| Ошибок из 502 | 210 | **149** |

Честное чтение: калибровка улучшила NLL/Brier и надёжность на validation
(ECE 0.0601 → 0.0292), но ECE на тесте чуть выросла (0.0354 → 0.0405); T оставлена
обученной на validation без подгонки по тесту. Сырая модель уже была неплохо
откалибрована. Прирост к baseline большой (+12.1 п.п. accuracy, +13.2 п.п. macro-F1),
но тест остаётся ограниченным (502 фото, 27 классов, PlantDoc).

### 1.4. Selective classification и risk–coverage (EfficientNet-B0, после T)

| Полоса уверенности | Фото | Точность | Ошибок |
|---|---:|---:|---:|
| < 0.55 (низкая) | 132 | 37.1% | 83 |
| 0.55–0.70 (предположение) | 70 | 68.6% | 22 |
| ≥ 0.70 (более уверенно) | 300 | **85.3%** | 44 |

| Порог уверенности | Покрытие | Принято | Точность принятых | Отклонено на проверку |
|---:|---:|---:|---:|---:|
| 0.50 | 78.9% | 396 | 80.1% | 106 |
| 0.55 | 73.7% | 370 | 82.2% | 132 |
| 0.60 | 70.1% | 352 | 83.2% | 150 |
| 0.70 | 59.8% | 300 | 85.3% | 202 |
| 0.80 | 46.8% | 235 | 89.4% | 267 |
| 0.90 | 27.5% | 138 | 97.8% | 364 |

Risk–coverage: при покрытии 10% точность 96.0%, 25% — 97.6%, 50% — 88.5%,
75% — 81.7%, 90% — 75.4%, 100% — 70.3%. Даже при уверенности ≥ 0.70 ошибочны
44 из 300 прогнозов; порог 0.70 — правило интерфейса, а не гарантия.
Проверка специалистом обязательна во всех полосах.

### 1.5. Где модель ошибается

Худшие классы по F1: Tomato leaf bacterial spot 0.256 (support 21),
Potato leaf early blight 0.333 (20), Tomato Early blight leaf 0.387 (15),
Bell_pepper leaf 0.50 (12), Potato leaf late blight 0.50 (19),
Tomato mold leaf 0.50 (18), Bell_pepper leaf spot 0.516 (14),
Corn Gray leaf spot 0.571 (13). Ошибки концентрируются на визуально близких болезнях
и классах с малой поддержкой. Полная per-class таблица, confusion matrix и
reliability bins — в `models/agro/plantdoc-efficientnet-b0-clean/` и
`ml/training/results/plantdoc-efficientnet-b0-clean-calibration.json`;
в интерфейсе «Анализ → Научная аналитика модели» показаны матрица ошибок,
надёжность калибровки, worst-class precision/recall и risk–coverage.

### 1.6. Воспроизведение

```powershell
python ml/training/finetune_plantdoc.py --arch efficientnet_b0 --imagenet `
  --manifest ml/datasets/plantdoc-clean.json --cache-root data/agro/plantdoc/clean_cache `
  --out models/agro/plantdoc-efficientnet-b0-clean --epochs 12 --batch 32 --workers 4 --lr 2e-4 --seed 42
python ml/training/calibrate_plantdoc.py --model-dir models/agro/plantdoc-efficientnet-b0-clean `
  --manifest ml/datasets/plantdoc-clean.json --write-calibration
```

Прежняя `plantdoc-mobilenetv3-clean` (accuracy 0.5817, macro-F1 0.5509, T=0.8648)
сохранена локально и в истории `ml/experiments.json`; профили rc.3 с её выбором
мигрируют на `plantdoc-efficientnet-b0-clean` один раз (STATE_SCHEMA = 3).

### 1.7. Классические baseline и единая таблица

`ml/training/evaluate_baselines.py` обучен и проверен на том же сплите:

| Модель | Accuracy | Macro-F1 | Ошибок из 502 |
|---|---:|---:|---:|
| DummyClassifier (most_frequent) | 0.0737 | 0.0051 | 465 |
| HOG + LinearSVC | 0.1394 | 0.1033 | 432 |
| MobileNetV3-Small clean | 0.5817 | 0.5510 | 210 |
| EfficientNet-B0 clean (active) | **0.7032** | **0.6834** | **149** |

Полные настройки, время инференса и воспроизведение — в
`docs/agro/MODEL_COMPARISON.md` и `ml/training/results/plantdoc-baselines.json`.
Активная CNN-модель заметно превосходит классический HOG + SVM, а Dummy задаёт
честную нижнюю границу; при этом 149 ошибок из 502 напоминают, что модель не
является готовым диагнозом без проверки специалистом.

## 2. Лабораторная альтернатива: PlantVillage Clean

- **Модель:** `plantvillage-mobilenetv3` (MobileNetV3-Small, ImageNet-1K init,
  переобучена с нуля на очищенном train; 38 классов, ONNX CPU).
- **Данные:** `mohanty/PlantVillage` (CC-BY-SA-3.0), цветовой канонический набор,
  54 305 изображений в исходных сплитах 43 596 train / 10 709 test.
- **Манифест:** `ml/datasets/plantvillage-clean.json`, digest
  `40af9cd8213955033c85bb61be009504dcb22803b992388b77182507fb7efdf1`.
- **Подготовка:** `ml/training/prepare_plantvillage_clean.py`.

### 2.1. Очищенный протокол

Тот же метод SHA-256 + dHash ≤ 8, что для PlantDoc (векторизованный поиск пар
для 54 тыс. изображений; `kardon.core.datasets`):

- 44 029 перцептивных групп; 2 187 многоснимковых групп; 10 276 «лишних» копий
  (в т.ч. 18 точных SHA-дубликатов);
- **1 025 групп (9 573 фото) с конфликтом меток исключены** — на однородном фоне
  PlantVillage 64-битный dHash консервативно связывает похожие листья разных классов;
  это ограничение метода, а не ошибка модели;
- редких классов нет; итог: **44 732 фото**, 38 классов;
- групповой стратифицированный split (seed 42): **train 28 963 / val 6 820 / test 8 949**,
  пересечений групп между сплитами — **0**;
- проверка целостности: `python -m kardon.core.datasets verify --manifest
  ml/datasets/plantvillage-clean.json --root data/agro/plantvillage`.

Историческая модель обучалась на подвыборке 150 train / 60 test фото на класс из
канонического сплита с дубликатами (5 точных дубликатов test→train), поэтому её
метрики (accuracy 0.9661, macro-F1 0.9654) не сопоставимы напрямую с новыми и
сохранены только как история (`ml/training/results/plantvillage-mobilenetv3.json`,
`models/agro/plantvillage-mobilenetv3-historical/`).

### 2.2. Результаты новой clean-модели (тест 8 949 фото, 38 классов)

Обучение: 5 эпох, batch 64, AdamW lr 3e-4, cosine, label smoothing 0.05,
class-balanced sampling по полному clean train; выбор по val macro-F1 (лучшая эпоха 4,
0.9920); T = 0.5494 обучена на val (6 820).

| Метрика | Значение |
|---|---:|
| Accuracy | **0.9921** (95% ДИ 0.9900–0.9937) |
| Macro-F1 | **0.9890** |
| NLL (до → после T) | 0.0884 → **0.0242** |
| Brier (до → после T) | 0.0197 → **0.0120** |
| ECE (до → после T) | 0.0633 → **0.0013** |
| Ошибок из 8 949 | 71 |
| GPU-пик обучения | 584.6 МБ |

При уверенности ≥ 0.70: 8 886 прогнозов, 39 ошибок (точность 99.6%). Selective:
порог 0.9 — покрытие 98.1%, точность 99.8%. Risk–coverage: покрытие 90% — 99.98%,
100% — 99.21%. Это **лабораторный** датасет (однородный фон, студийные условия):
в поле качество существенно ниже (zero-shot PlantVillage на PlantDoc — 0.2373
accuracy / 0.1732 macro-F1 по исторической оценке); для полевых фото используйте
полевую модель и проверку специалистом.

Воспроизведение:

```powershell
python ml/training/prepare_plantvillage_clean.py
python ml/training/train_plantvillage_clean.py --out models/agro/plantvillage-mobilenetv3
python ml/training/calibrate_plantdoc.py --model-dir models/agro/plantvillage-mobilenetv3 `
  --data data/agro/plantvillage --manifest ml/datasets/plantvillage-clean.json --write-calibration
```

## 3. История прежних результатов (не смешивать с новыми протоколами)

- `plantdoc-mobilenetv3-v2`: официальный тест 236 фото с 11 точными дубликатами
  test→train; accuracy 0.6102, macro-F1 0.6005, ECE 0.1049 → 0.0708, T=0.9166.
  Статус в `ml/experiments.json`: `historical_leaky_protocol`.
- `plantdoc-mobilenetv3-v3` (отклонённый эксперимент со strong augmentation и
  balanced sampling на leaky-протоколе): accuracy 0.5932, macro-F1 0.5839.
- `plantdoc-mobilenetv3-clean` (MobileNetV3-Small на clean-сплите): accuracy 0.5817,
  macro-F1 0.5509, T=0.8648; заменена на EfficientNet-B0 clean по validation.
- `plantvillage-mobilenetv3` (историческая): accuracy 0.9661, macro-F1 0.9654 на
  подвыборке с дубликатами; заменена clean-моделью.

## 4. Ограничения и правила интерпретации

- Нет собственной размеченной полевой выборки хозяйства; PlantDoc — публичный
  домен с ограниченным объёмом (502 тестовых фото), 95% ДИ ±4 п.п.
- Тест PlantDoc уже использовался ранее; новые архитектуры выбирать только по
  validation или group-aware CV, а при отсутствии свежего теста честно обозначать
  ограничение.
- dHash — эвристика; на PlantVillage она даёт консервативное исключение 1 025
  конфликтных групп; на PlantDoc — 35 групп.
- Калибровка Temperature Scaling улучшает вероятности, но не меняет предсказанный
  класс; перенос на другие камеры/условия ограничен.
- Уверенность модели — не диагноз; проверка специалистом обязательна всегда.
