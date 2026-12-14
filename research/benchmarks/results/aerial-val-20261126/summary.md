# Benchmark aerial-val-20261126

Датасет: vanrakshak-aerial-smoke · Apache-2.0 (dataset card; negatives include VisDrone scenes) · split=validation fire + train no-fire · 30 fire / 30 no-fire

Smoke benchmark, не промышленная валидация. Модели обучались на train-сплите; validation мог использоваться при выборе модели.

| Модель | Размер | Accuracy | Precision | Recall | F1 | FPR | Brier | ECE | Latency p95 | RAM Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rexnet1_3x | 22.5 MB | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.290 | 0.309 | 35.19 ms | 92.1 MB |
| rexnet1_0x | 13.45 MB | 0.533 | 0.542 | 0.433 | 0.481 | 0.367 | 0.329 | 0.324 | 35.14 ms | 111.5 MB |
| mobilenet_v3_small | 5.79 MB | 0.517 | 0.529 | 0.300 | 0.383 | 0.267 | 0.401 | 0.373 | 13.13 ms | 18.5 MB |
| mobilenet_v3_large | 16.01 MB | 0.500 | 0.500 | 0.233 | 0.318 | 0.233 | 0.420 | 0.390 | 14.22 ms | 32.7 MB |
| rexnet1_5x | 29.79 MB | 0.467 | 0.438 | 0.233 | 0.304 | 0.300 | 0.407 | 0.404 | 37.79 ms | 125.9 MB |
| resnet18 | 42.62 MB | 0.417 | 0.353 | 0.200 | 0.255 | 0.367 | 0.424 | 0.462 | 22.0 ms | 54.3 MB |
| resnet34 | 81.17 MB | 0.333 | 0.273 | 0.200 | 0.231 | 0.533 | 0.431 | 0.459 | 33.17 ms | 97.8 MB |

**Выбор:** baseline сохранён: альтернативы не дали измеримого прироста F1 ≥ 0.02
