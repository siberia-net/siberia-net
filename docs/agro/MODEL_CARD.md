# Модель: PlantVillage MobileNetV3-Small

Состояние: **Experimental**. Не является производственной системой.

## Что делает

Классифицирует снимок листа в один из 38 классов PlantVillage (культура +
болезнь/здоров). Возвращает культуру, заболевание, уверенность, топ-3
альтернативы и флаг `needs_review` при уверенности ниже 0,55.

## Данные

- `mohanty/PlantVillage`, Hugging Face.
- Лицензия датасета: **CC-BY-SA-3.0**.
- Канонический сплит `splits/color_train.txt` / `color_test.txt`.
- В обучении: 150 изображений на класс, 5 670 всего.
- В тесте: 60 изображений на класс, 2 244 всего.

## Конфигурация

| Параметр | Значение |
|---|---|
| Архитектура | `mobilenet_v3_small`, ImageNet-веса |
| Вход | 224×224, ImageNet-нормализация |
| Эпохи | 5 |
| Batch | 64 |
| Оптимизатор | AdamW, lr 3e-4, cosine |
| Аугментации | crop, flip, rotation 12° |
| Устройство | RTX 3050, CUDA 12.8, mixed precision |
| Пик VRAM | 584,6 МБ |
| Время обучения | ~85 с (5 эпох) |

## Метрики на тесте (2 244 изображения)

| Метрика | Значение |
|---|---:|
| Accuracy | 0,9661 |
| Macro-F1 | 0,9654 |

Матрица ошибок и история эпох — `ml/training/results/plantvillage-mobilenetv3.json`.

## Проверка на полевых фото (PlantDoc)

PlantDoc — 236 тестовых фото, 27 классов, лицензия CC-BY-4.0.

| Модель | Accuracy | Macro-F1 | Top-3 |
|---|---:|---:|---:|
| PlantVillage, zero-shot | 0,2076 | 0,1416 | 0,3814 |
| Fine-tune v1, 6 эпох | 0,5593 | 0,5384 | — |
| Fine-tune v2, 12 эпох | **0,6059** | **0,5965** | — |

- v2: 12 эпох, 1 997 train / 337 val, старт с PlantVillage, RTX 3050,
  314,4 МБ VRAM, ONNX 6,2 МБ.
- Пилот приложения на тех же 236 фото (PIL resize 256 + center crop):
  accuracy 0,5890, macro-F1 0,5747. Небольшая разница с 0,6059 объясняется
  реализацией ресайза, не утечкой данных.
- Артефакты: `models/agro/plantdoc-mobilenetv3-v2/` (локально); модель
  появляется в реестре и выбирается в UI.
- Вывод: лабораторные 0,97 не переносятся на поле. Адаптация поднимает
  accuracy до 0,61 и macro-F1 до 0,60, но модель остаётся Experimental.
- Метрики: `ml/training/results/plantdoc-mobilenetv3.json` (zero-shot) и
  `plantdoc-finetuned.json`.

## Артефакты (локально, вне Git)

- `models/agro/plantvillage-mobilenetv3/model.pt` — 6,35 МБ.
- `models/agro/plantvillage-mobilenetv3/model.onnx` — 6,24 МБ.
- `classes.json` — 38 классов.

## Ограничения

- PlantVillage снят в лабораторных условиях: однородный фон, хороший свет.
  На полевых фотографиях качество будет ниже; нужен PlantDoc и собственные
  снимки хозяйства.
- 38 классов не покрывают все болезни и культуры; неизвестный класс модель
  всё равно отнесёт к ближайшему.
- Низкая уверенность — сигнал на проверку человеком, а не отказ.
- Модель не определяет степень поражения и не назначает препараты.

## Лицензия и атрибуция

Датасет распространяется по CC-BY-SA-3.0. При публикации производных
артефактов нужна атрибуция и та же лицензия; юридическую применимость к весам
проверить отдельно перед коммерческим релизом.

## Воспроизведение

```powershell
.venv\Scripts\python.exe ml\training\plant_classifier.py `
  --data data\agro\plantvillage --epochs 5 --batch 64 `
  --limit-train 150 --limit-test 60 `
  --out models\agro\plantvillage-mobilenetv3
.venv\Scripts\python.exe ml\training\export_onnx.py
```


## Актуальные модели (KARDON 4.0.0-rc.1)

- **Полевая модель по умолчанию:** `plantdoc-efficientnet-b0-clean`
  (`models/agro/plantdoc-efficientnet-b0-clean`, EfficientNet-B0, 27 классов).
  Clean-протокол PlantDoc, тест 502 фото: accuracy 0.7032, macro-F1 0.6834,
  T=0.9166; метрики и ограничения — `docs/agro/ML_EVALUATION.md`. Старые
  `plantdoc-mobilenetv3-clean`, `-v2` и `-v1` остаются локальной историей и в
  поставку 2.0.0 не входят.
- **Лабораторная модель:** `plantvillage-mobilenetv3` переобучена на очищенном
  PlantVillage (group-disjoint, 44 732 фото): accuracy 0.9921, macro-F1 0.9890,
  T=0.5494. Только лабораторные условия; для поля не рекомендуется.
  Историческая подвыборка 150/60 на класс — в `plantvillage-mobilenetv3-historical/`
  и `ml/training/results/plantvillage-mobilenetv3.json`.

## Сравнение на PlantDoc Clean (502 теста, 27 классов)

| Модель | Accuracy | Macro-F1 | Ошибок |
|---|---:|---:|---:|
| DummyClassifier (most_frequent) | 0.0737 | 0.0051 | 465 |
| HOG + LinearSVC | 0.1394 | 0.1033 | 432 |
| MobileNetV3-Small clean | 0.5817 | 0.5510 | 210 |
| EfficientNet-B0 clean (active) | **0.7032** | **0.6834** | **149** |

Классические baseline обучены скриптом `ml/training/evaluate_baselines.py` на том
же group-disjoint сплите; подробности и время инференса —
`docs/agro/MODEL_COMPARISON.md`. Модель остаётся инструментом поддержки решения:
уверенность — не диагноз, проверка специалистом обязательна.
