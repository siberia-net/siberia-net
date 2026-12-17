# Сравнение моделей PlantDoc Clean

Дата: 2026-12-17 (KARDON 4.0.0-rc.1). Источник чисел:
`ml/training/results/plantdoc-baselines.json`.

Все модели оценены на одном group-disjoint тесте PlantDoc Clean: **502 изображения,
27 классов** (манифест `ml/datasets/plantdoc-clean.json`, digest
`5a1c6a0c33d3777416e71b828e9dc1e255fa0dbbe220c790774cfbad8e670797`).
Обучение baseline — только на train (1619 изображений), выбор C — по validation
(377 изображений), тест использован один раз. Тест ранее применялся при разработке
CNN-моделей, поэтому числа ниже — развивающая оценка, а не свежий независимый тест.

| Модель | Роль | Accuracy | Macro-F1 | Ошибок из 502 | Inference median, мс/фото (CPU) |
|---|---|---:|---:|---:|---:|
| DummyClassifier (most_frequent) | нижняя граница | 0.0737 | 0.0051 | 465 | 0.13 (без обработки изображения) |
| HOG + LinearSVC | классический baseline | 0.1394 | 0.1033 | 432 | 1.88 (p95 12.6) |
| MobileNetV3-Small clean | CNN baseline | 0.5817 | 0.5510 | 210 | 5.19 (p95 34.0) |
| **EfficientNet-B0 clean (active)** | полевая модель | **0.7032** | **0.6834** | **149** | 9.25 (p95 37.2) |

## Что это значит

- HOG + LinearSVC на 1764 признаках (64×64 grayscale, ячейки 8×8, блоки 2×2,
  9 ориентаций, L2-Hys) дал accuracy 0.1394 и macro-F1 0.1033 — заметно лучше
  Dummy (0.0737 / 0.0051), но далеко от CNN на естественных фото с фоном,
  освещением и несколькими культурами.
- Переход от MobileNetV3-Small clean к EfficientNet-B0 clean поднял accuracy
  на 12.1 п.п. и macro-F1 на 13.2 п.п. при 149 ошибках против 210.
- Время инференса — разовое измерение на CPU текущей машины, по одному
  изображению, с предобработкой и без открытия файла с диска. Значения зависят
  от железа и не являются гарантией на другом ПК; порядок величин — единицы и
  десятки миллисекунд на фото.
- ONNX-предсказания обеих CNN-моделей перепроверены на тех же 502 тестовых
  изображениях: accuracy и macro-F1 совпали с сохранёнными метриками.

## Воспроизведение

```powershell
.venv\Scripts\python.exe ml\training\evaluate_baselines.py
```

Скрипт: `ml/training/evaluate_baselines.py`. Он обучает Dummy и HOG + LinearSVC
(выбор C из 0.01, 0.1, 1, 10 по validation macro-F1), пересчитывает ONNX-метрики
и замеряет время; результат пишется в `ml/training/results/plantdoc-baselines.json`.

Подробные калибровка, selective classification и анализ ошибок — в
`docs/agro/ML_EVALUATION.md`. Карточка активной модели — `docs/agro/MODEL_CARD.md`.
