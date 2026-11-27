# pyronear/mobilenet_v3_large

| Поле | Значение |
|---|---|
| Архитектура | `mobilenet_v3_large` |
| Версия (HF revision) | `978a0ff4419d` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/mobilenet_v3_large |
| Веса (ONNX) | `models/pyro_mobilenet_v3_large.onnx` |
| sha256 | `f42407787d3a0be75886b52b90075e58806894156d770f686cd407d931030075` |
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
| OpenFire validation (web/surveillance) | 73 | 0.863 | 0.871 | 0.818 | 0.844 | 0.100 | 0.105 | 0.102 | 30.17 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.500 | 0.500 | 0.233 | 0.318 | 0.233 | 0.420 | 0.390 | 14.22 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
