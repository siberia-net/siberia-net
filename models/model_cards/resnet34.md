# pyronear/resnet34

| Поле | Значение |
|---|---|
| Архитектура | `resnet34` |
| Версия (HF revision) | `1f22eff410ee` |
| Задача | binary wildfire / clear |
| Источник | https://huggingface.co/pyronear/resnet34 |
| Веса (ONNX) | `models/pyro_resnet34.onnx` |
| sha256 | `be4f02c3bb75cd4b5b1cb99b4f87a61c9290d4554e5ac4acab213f7fba49b918` |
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
| OpenFire validation (web/surveillance) | 73 | 0.890 | 0.903 | 0.849 | 0.875 | 0.075 | 0.087 | 0.062 | 44.62 ms |
| VanRakshak aerial (fire + VisDrone negatives) | 60 | 0.333 | 0.273 | 0.200 | 0.231 | 0.533 | 0.431 | 0.459 | 33.17 ms |

Оба прогона — smoke benchmark, не промышленная валидация. На аэроснимках модели близки к случайному уровню; классификация не является операционным заключением. Полные результаты: `benchmarks/results/`.
