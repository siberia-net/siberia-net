# Реестр моделей

`registry.json` — источник истины о ML-моделях: архитектура, версия, задача,
URL и SHA-256 весов, лицензии, происхождение данных, препроцессинг, ограничения,
статус и результаты benchmark.

Модели в реестре (PyroVision, Apache-2.0, ONNX):

| model_id | Архитектура | Вход | Размер |
|---|---|---|---|
| `pyronear/rexnet1_0x` | RexNet 1.0x | 384×256 | ~13.5 MB |
| `pyronear/rexnet1_3x` | RexNet 1.3x | 384×256 | ~22.5 MB |
| `pyronear/rexnet1_5x` | RexNet 1.5x | 384×256 | ~29.8 MB |
| `pyronear/mobilenet_v3_small` | MobileNetV3-Small | 224×224 | ~5.8 MB |
| `pyronear/mobilenet_v3_large` | MobileNetV3-Large | 224×224 | ~16.0 MB |
| `pyronear/resnet18` | ResNet-18 | 224×224 | ~42.6 MB |
| `pyronear/resnet34` | ResNet-34 | 224×224 | ~81.2 MB |

Веса скачиваются командой `python scripts/fetch_model.py --all` и не коммитятся.
`vision/model_registry.py` проверяет SHA-256 перед загрузкой в ONNX Runtime.

Карточки моделей: `model_cards/<architecture>.md`. Результаты сравнения —
`benchmarks/results/` и `benchmarks/README.md`.
