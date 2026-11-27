# pyronear/resnet18

| Поле | Значение |
|---|---|
| Архитектура | `resnet18` |
| Версия (HF revision) | `a7e4a197a7b5` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/resnet18 |
| Веса (ONNX) | `models/pyro_resnet18.onnx` |
| sha256 | `45c7829db12e0267c3adcf25dea5e2cc436f2d38d0ad6a832ed5f5f05165d61f` |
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
| OpenFire validation (web/surveillance) | 73 | 0.904 | 0.906 | 0.879 | 0.892 | 0.075 | 0.076 | 0.077 | 34.83 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.417 | 0.353 | 0.200 | 0.255 | 0.367 | 0.424 | 0.462 | 22.0 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
