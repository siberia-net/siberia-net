# Benchmark моделей

## Что это

Воспроизводимая smoke-оценка бинарных классификаторов wildfire на двух наборах:

1. **OpenFire validation** (веб/наблюдение, Apache-2.0): 33 fire / 40 no-fire.
2. **VanRakshak aerial** (аэроснимки, Apache-2.0 карточка; негативы — VisDrone):
   30 fire / 30 no-fire.

Это не промышленная валидация. Модели обучались на train-сплите OpenFire;
validation мог использоваться при выборе архитектур PyroVision. Аэро-набор
показывает domain shift и не является независимым тестом продукта.

## Данные

- OpenFire: `https://huggingface.co/datasets/pyronear/openfire`
- Аэро: `https://huggingface.co/datasets/sanjeevafk/vanrakshak-forest-aerial-thermal`
- Манифесты: `benchmarks/manifest_*.json` (row_idx, URL/ID, метка, sha256).
- Изображения: `data/benchmark/` (вне Git).

## Команды

```powershell
python scripts/prepare_benchmark.py --per-class 40
python scripts/benchmark_models.py
python scripts/prepare_benchmark_fire_smoke.py --per-class 20
python scripts/benchmark_fire_smoke.py
```

Результаты: `benchmarks/results/<run-id>/summary.json`, `summary.md` и
`<architecture>.json` с per-image вероятностями.

Третий набор — D-Fire test 4-class (80 изображений: none/fire/smoke/both).
D-Fire upstream — CC0; HF-зеркало без явной лицензии, возможна утечка train/test.
Результаты: `benchmarks/results/dfire-4class-*`.

## Метрики

- Accuracy с 95% Wilson CI
- Precision, Recall, F1
- Confusion matrix, False Positive Rate, Specificity
- Brier score и ECE (10 bins) — калибровка
- Threshold sensitivity 0.3 / 0.5 / 0.7 (без выбора порога на тесте)
- Latency mean/p95, размер модели, RSS delta (CPU; VRAM не используется)

## Правила интерпретации

- `confidence` модели — не accuracy.
- Успешный inference — не подтверждение качества.
- Результат на 80 изображениях — smoke-сигнал, а не основание для промышленных
  заявлений.
- Модель считается `VERIFIED_RUNTIME` после успешного прогона; `VALIDATED`
  требует независимого набора и большей выборки.
