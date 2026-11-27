# pyronear/rexnet1_3x

| Поле | Значение |
|---|---|
| Архитектура | `rexnet1_3x` |
| Версия (HF revision) | `ab8513cb18d0` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/rexnet1_3x |
| Веса (ONNX) | `models/pyro_rexnet1_3x.onnx` |
| sha256 | `5332bcb6bdf9d5296b5604488478b6104316e3aac0d1da96adae6ff13cd36050` |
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
| OpenFire validation (web/surveillance) | 73 | 0.890 | 0.903 | 0.849 | 0.875 | 0.075 | 0.077 | 0.054 | 60.72 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.290 | 0.309 | 35.19 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
