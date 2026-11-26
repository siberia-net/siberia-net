# pyronear/rexnet1_5x

| Поле | Значение |
|---|---|
| Архитектура | `rexnet1_5x` |
| Версия (HF revision) | `0b1d1e5d5c31` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/rexnet1_5x |
| Веса (ONNX) | `models/pyro_rexnet1_5x.onnx` |
| sha256 | `fe1c9cb11a7ae87efe7ca1627c14b21a7d23c49bfb6885f4a4a26175ad1b9755` |
| Лицензия кода | Apache-2.0 |
| Лицензия весов | Apache-2.0 |
| Данные | PyroVision OpenFire: 7143 train / 792 validation, web-sourced wildfire images; binary is_wildfire label |
| Вход | RGB image; resize to WxH; ImageNet normalization; NCHW float32 |
| Выход | single logit -> sigmoid wildfire probability |
| Runtime | onnxruntime CPUExecutionProvider |
| Статус | CANDIDATE |

## Ограничения

- binary wildfire/clear; fire and smoke are not separated
- no localization; cannot produce bounding boxes
- trained on web-sourced OpenFire images, not aerial drone footage
- validation split is not an independent test; model selection may have used it

## Benchmark

| Датасет | N | Accuracy | Precision | Recall | F1 | FPR | Brier | ECE | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OpenFire validation (web/surveillance) | 73 | 0.931 | 0.938 | 0.909 | 0.923 | 0.050 | 0.058 | 0.065 | 52.29 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.467 | 0.438 | 0.233 | 0.304 | 0.300 | 0.407 | 0.404 | 37.79 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
