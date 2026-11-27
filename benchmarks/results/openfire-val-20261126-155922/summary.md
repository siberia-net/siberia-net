# Benchmark openfire-val-20261126-155922

Датасет: openfire-validation-smoke · Apache-2.0 (dataset card; images originate from web searches) · split=validation · 33 fire / 40 no-fire

Smoke benchmark, не промышленная валидация. Модели обучались на train-сплите; validation мог использоваться при выборе модели.

| Модель | Размер | Accuracy | Precision | Recall | F1 | FPR | Brier | ECE | Latency p95 | RAM Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rexnet1_5x | 29.79 MB | 0.931 | 0.938 | 0.909 | 0.923 | 0.050 | 0.058 | 0.065 | 52.29 ms | 134.1 MB |
| resnet18 | 42.62 MB | 0.904 | 0.906 | 0.879 | 0.892 | 0.075 | 0.076 | 0.077 | 34.83 ms | 55.8 MB |
| mobilenet_v3_small | 5.79 MB | 0.904 | 0.933 | 0.849 | 0.889 | 0.050 | 0.087 | 0.111 | 28.47 ms | 18.7 MB |
| rexnet1_3x | 22.5 MB | 0.890 | 0.903 | 0.849 | 0.875 | 0.075 | 0.077 | 0.054 | 60.72 ms | 100.8 MB |
| resnet34 | 81.17 MB | 0.890 | 0.903 | 0.849 | 0.875 | 0.075 | 0.087 | 0.062 | 44.62 ms | 99.7 MB |
| rexnet1_0x | 13.45 MB | 0.863 | 0.871 | 0.818 | 0.844 | 0.100 | 0.092 | 0.069 | 80.11 ms | 117.1 MB |
| mobilenet_v3_large | 16.01 MB | 0.863 | 0.871 | 0.818 | 0.844 | 0.100 | 0.105 | 0.102 | 30.17 ms | 32.2 MB |

**Выбор:** выбран pyronear/rexnet1_5x: F1 0.923 против 0.844 у baseline (порог 0.5, smoke benchmark)
