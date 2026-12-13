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
