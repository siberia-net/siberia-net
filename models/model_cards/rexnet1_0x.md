# pyronear/rexnet1_0x

| Поле | Значение |
|---|---|
| Архитектура | `rexnet1_0x` |
| Версия (HF revision) | `983c33f0b1aa` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/rexnet1_0x |
| Веса (ONNX) | `models/pyro_rexnet1_0x.onnx` |
| sha256 | `6c1e38fdb8d2dea16a53eeb789d5e503992b2d04a9c1338f895ddd7b697750a9` |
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
| OpenFire validation (web/surveillance) | 73 | 0.863 | 0.871 | 0.818 | 0.844 | 0.100 | 0.092 | 0.069 | 80.11 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.533 | 0.542 | 0.433 | 0.481 | 0.367 | 0.329 | 0.324 | 35.14 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
