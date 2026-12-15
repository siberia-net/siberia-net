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
| `shawnmichael/vit-base-fire-smoke-detection-v6` | ViT-B/16, 4-class | 224×224 | ~343 MB (ONNX) |

ViT — отдельный компонент: none/fire/smoke/fire_and_smoke. Baseline PyroVision
остаётся бинарным wildfire-классификатором. Веса скачиваются/экспортируются
командой `tools/fetch_model.py`; ViT ONNX лежит в `models/vit_fire_smoke.onnx`
(вне Git).

## Дополнительные модели (итерация 07)

| Файл | Происхождение | Лицензия | Назначение |
|---|---|---|---|
| `fire_smoke_retinanet.onnx` | обучен в репозитории на D-Fire (CC0) | BSD-3-Clause (torchvision) + CC0 данные | рамки fire/smoke; AP50 0.68/0.80, FPR@0.5 6.5% |
| `fire_smoke_fasterrcnn.pt` | негативный эксперимент (ONNX не экспортируется) | BSD-3-Clause | сравнение, не продукт |
| `yolos_tiny.onnx` | `hustvl/yolos-tiny` (COCO), экспорт | Apache-2.0 | раздел «Объекты» |
| `dpt_large_ade20k.onnx` | `Intel/dpt-large-ade` (ADE20K), экспорт | Apache-2.0 | семантическая маска растительности (опционально) |

Все три файла не коммитятся. Детектор воспроизводится командами:

```powershell
python ml/prepare_dfire_det.py --download
python ml/train_dfire_detector.py --epochs 20
```

YOLOS и DPT экспортируются скриптами `export_yolos_onnx.py` и
`fetch_segmentation_model.py` (нужны torch/transformers; продукт потом работает
только на onnxruntime).

Веса скачиваются командой `python tools/fetch_model.py --all` и не коммитятся.
`vision/model_registry.py` проверяет SHA-256 перед загрузкой в ONNX Runtime.

Карточки моделей: `model_cards/<architecture>.md`. Результаты сравнения —
`benchmarks/results/` и `benchmarks/README.md`.


## Комплект поставки KARDON 2.0.0

`models/release-manifest.json` — единый манифест полного офлайн-комплекта
(схема `kardon.model-pack/1`, собирается `tools/build_model_pack.py`):
8 компонентов, 533,8 МБ, SHA-256 каждого файла, лицензии и происхождение.

| Компонент | Назначение | Размер (ONNX + JSON) | Лицензия |
|---|---|---:|---|
| `plantdoc-efficientnet-b0-clean` | полевая диагностика листьев, 27 классов (по умолчанию) | 16,2 МБ + JSON | PlantDoc CC-BY-4.0; веса обучены KARDON |
| `plantvillage-mobilenetv3` | лабораторная альтернатива, 38 классов (clean-протокол) | 6,2 МБ + JSON | PlantVillage CC-BY-SA-3.0 |
| `pyronear/rexnet1_0x` | бинарный wildfire на кадре | 14,1 МБ | Apache-2.0 |
| `shawnmichael/vit-base-fire-smoke-detection-v6` | 4 класса огня/дыма | 343,3 МБ | Apache-2.0 |
| `kardon/fire-smoke-retinanet` | учебные рамки огня/дыма | 145,7 МБ | BSD-3-Clause + D-Fire CC0 |
| `hustvl/yolos-tiny` | гражданские объекты (без трекинга) | 26,1 МБ | Apache-2.0 |
| `ocr/pp-ocrv5-cyrillic` | распознавание кириллицы | 8,1 МБ + словари | Apache-2.0 |
| `rapidocr/pp-ocrv4-dict` | детектор строк OCR (внутри пакета) | встроено | Apache-2.0 |

Итого 533,8 МБ весов/словарей. Исторические `plantdoc-mobilenetv3-v2`,
`plantdoc-mobilenetv3-clean` (MobileNetV3-Small) и
`plantvillage-mobilenetv3-historical` остаются локально для сравнения и в поставку
не входят. Проверка: `python tools/build_model_pack.py --verify models`.
