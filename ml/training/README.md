# Обучение CV-модели болезней растений

Baseline для карточки поля: MobileNetV3-Small, transfer learning, канонический
сплит PlantVillage. Веса и датасет в Git не попадают.

## Данные

- Источник: `mohanty/PlantVillage` на Hugging Face.
- Лицензия: **CC-BY-SA-3.0** — при распространении производных нужна та же
  лицензия и атрибуция.
- Сплиты: `splits/color_train.txt` (43 596) и `splits/color_test.txt` (10 709).
- Изображения: `data/agro/plantvillage/raw/color/<класс>/*.JPG`.

Скачивание:

```powershell
New-Item -ItemType Directory -Force data\agro | Out-Null
curl.exe -L --fail -o data\agro\plantvillage.zip `
  https://huggingface.co/datasets/mohanty/PlantVillage/resolve/main/data.zip
tar -xf data\agro\plantvillage.zip -C data\agro\plantvillage
```

## Запуск

```powershell
.venv\Scripts\python.exe ml\training\plant_classifier.py `
  --data data\agro\plantvillage `
  --epochs 4 --batch 64 --limit-train 150 --limit-test 60 `
  --out models\agro\plantvillage-mobilenetv3 --onnx
```

`--limit-train` и `--limit-test` ограничивают число изображений на класс, чтобы
первый прогон занимал минуты, а не часы. Для полного обучения поставьте `0`
(без ограничения) и увеличьте эпохи.

## Результат

- `model.pt` — state dict + классы + версия архитектуры.
- `classes.json` — упорядоченный список классов.
- `metrics.json` — accuracy, macro-F1, история эпох, матрица ошибок, пик VRAM.
- `model.onnx` — опциональный экспорт для CPU-inference.

Метрики на лабораторных снимках не доказывают качество на полевых фотографиях:
PlantVillage снят в контролируемых условиях. Для реального поля нужен отдельный
набор (PlantDoc и собственные снимки) и проверка специалиста.

## Проверка на PlantDoc

PlantDoc — полевые фотографии, лицензия CC-BY-4.0. Скрипт сопоставляет 27
классов PlantDoc с ближайшими классами PlantVillage и считает accuracy,
macro-F1 и top-3 на тестовом сплите.

```powershell
curl.exe -L --fail -o data\agro\plantdoc.zip `
  https://github.com/pratikkayal/PlantDoc-Dataset/archive/refs/heads/master.zip
tar -xf data\agro\plantdoc.zip -C data\agro\plantdoc
.venv\Scripts\python.exe ml\training\evaluate_plantdoc.py
```

Результат: `ml/training/results/plantdoc-mobilenetv3.json`. Это измерение
доменного разрыва, а не замена полевой валидации.

## Fine-tune на PlantDoc

Адаптация полевой модели к 27 классам PlantDoc:

```powershell
.venv\Scripts\python.exe ml\training\finetune_plantdoc.py
```

Веса: `models/agro/plantdoc-mobilenetv3/`. Результат на официальном тесте:
accuracy 0,5593, macro-F1 0,5384 против 0,2076 / 0,1416 zero-shot.

## Чистый протокол PlantDoc (2.0.0-rc.3, рекомендуется)

Официальный сплит содержит точные и near-дубликаты между train/test и
конфликтующие метки. Для новой полевой модели используется производный
групповой бенчмарк (SHA-256 + dHash ≤ 8, исключены 35 групп с конфликтом меток
и редкий класс; train/val/test = 1619/377/502, без пересечения групп):

```powershell
.venv\Scripts\python.exe ml\training\prepare_plantdoc_clean.py
.venv\Scripts\python.exe ml\training\build_plantdoc_cache.py
.venv\Scripts\python.exe ml\training\finetune_plantdoc.py `
  --manifest ml\datasets\plantdoc-clean.json `
  --cache-root data\agro\plantdoc\clean_cache `
  --out models\agro\plantdoc-mobilenetv3-clean `
  --epochs 12 --batch 32 --workers 4 --lr 2e-4 --seed 42
.venv\Scripts\python.exe ml\training\calibrate_plantdoc.py `
  --model-dir models\agro\plantdoc-mobilenetv3-clean `
  --manifest ml\datasets\plantdoc-clean.json --write-calibration
```

Результат: accuracy 0.5817 (95% ДИ 0.5381–0.6240), macro-F1 0.5509,
T=0.8648, NLL 1.2779→1.2595, ECE 0.0453→0.0475 на 502 независимых тестовых
фото. Старые метрики v2/v3 относятся к официальному сплиту с утечками и
несопоставимы с новыми; подробности — `docs/agro/ML_EVALUATION.md`.


## Финальные протоколы 2.0.0

### PlantDoc Clean · EfficientNet-B0 (активная полевая модель)

```powershell
.venv\Scripts\python.exe ml\training\prepare_plantdoc_clean.py
.venv\Scripts\python.exe ml\training\build_plantdoc_cache.py
.venv\Scripts\python.exe ml\training\finetune_plantdoc.py `
  --arch efficientnet_b0 --imagenet `
  --manifest ml\datasets\plantdoc-clean.json `
  --cache-root data\agro\plantdoc\clean_cache `
  --out models\agro\plantdoc-efficientnet-b0-clean `
  --epochs 12 --batch 32 --workers 4 --lr 2e-4 --seed 42
.venv\Scripts\python.exe ml\training\calibrate_plantdoc.py `
  --model-dir models\agro\plantdoc-efficientnet-b0-clean `
  --manifest ml\datasets\plantdoc-clean.json --write-calibration
```

Выбор по validation macro-F1 0.7079 (эпоха 10); тест 502 фото: accuracy 0.7032,
macro-F1 0.6834, T=0.9166, NLL 0.9479→0.9371, ECE 0.0354→0.0405. Тест уже
использовался ранее — развивающая оценка, см. `docs/agro/ML_EVALUATION.md`.
Прежняя `plantdoc-mobilenetv3-clean` (MobileNetV3-Small, accuracy 0.5817,
macro-F1 0.5509, T=0.8648) сохранена в истории.

### PlantVillage Clean · MobileNetV3-Small (лабораторная модель)

```powershell
.venv\Scripts\python.exe ml\training\prepare_plantvillage_clean.py
.venv\Scripts\python.exe ml\training\train_plantvillage_clean.py `
  --out models\agro\plantvillage-mobilenetv3
.venv\Scripts\python.exe ml\training\calibrate_plantdoc.py `
  --model-dir models\agro\plantvillage-mobilenetv3 `
  --data data\agro\plantvillage `
  --manifest ml\datasets\plantvillage-clean.json --write-calibration
```

Clean-сплит 28 963/6 820/8 949 (dHash≤8, 1 025 конфликтных групп исключены):
accuracy 0.9921, macro-F1 0.9890, T=0.5494, ECE 0.0633→0.0013. Только лаборатория.

### Классические baseline · PlantDoc Clean

```powershell
.venv\Scripts\python.exe ml\training\evaluate_baselines.py
```

Обучает DummyClassifier (most_frequent) и HOG + LinearSVC на train, выбирает C по
validation macro-F1, один раз проверяет на тесте 502 фото и перепроверяет
ONNX-предсказания EfficientNet-B0 / MobileNetV3-Small clean. Результат:
`ml/training/results/plantdoc-baselines.json`; сводная таблица —
`docs/agro/MODEL_COMPARISON.md` (Dummy 0.0737/0.0051, HOG+SVM 0.1394/0.1033,
MobileNetV3-Small 0.5817/0.5510, EfficientNet-B0 0.7032/0.6834).
