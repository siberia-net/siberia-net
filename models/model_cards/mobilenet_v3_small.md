# pyronear/mobilenet_v3_small

| Поле | Значение |
|---|---|
| Архитектура | `mobilenet_v3_small` |
| Версия (HF revision) | `a6a0b39ca1f5` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/mobilenet_v3_small |
| Веса (ONNX) | `models/pyro_mobilenet_v3_small.onnx` |
| sha256 | `8fd451f919499e30e879eda19bfd2b249ceec77e4f1c02f7b022730e365ae897` |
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
| OpenFire validation (web/surveillance) | 73 | 0.904 | 0.933 | 0.849 | 0.889 | 0.050 | 0.087 | 0.111 | 28.47 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.517 | 0.529 | 0.300 | 0.383 | 0.267 | 0.401 | 0.373 | 13.13 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
