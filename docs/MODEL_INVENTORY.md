# Инвентаризация весов и артефактов

Обновлено: 2026-11-27 (итерация 08). Веса не коммитятся в Git. SHA-256
фиксирует конкретные файлы; часть из них — воспроизводимые экспорты.

## Продуктовые модели

| Файл | Размер | SHA-256 (12) | Источник | Лицензия | Восстановление | Уникальность |
|---|---:|---|---|---|---|---|
| `models/pyro_rexnet1_0x.onnx` | 13.4 MB | `6c1e38fdb8d2` | PyroVision | Apache-2.0 | `tools/fetch_model.py --all` | публичная |
| `models/pyro_rexnet1_3x.onnx` | 22.5 MB | `5332bcb6bdf9` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/pyro_rexnet1_5x.onnx` | 29.8 MB | `fe1c9cb11a7a` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/pyro_mobilenet_v3_small.onnx` | 5.8 MB | `8fd451f91949` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/pyro_mobilenet_v3_large.onnx` | 16.0 MB | `f42407787d3a` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/pyro_resnet18.onnx` | 42.6 MB | `45c7829db12e` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/pyro_resnet34.onnx` | 81.2 MB | `be4f02c3bb75` | PyroVision | Apache-2.0 | тот же | публичная |
| `models/vit_fire_smoke.onnx` | 327.4 MB | `953d91859af4` | `shawnmichael/vit-base-fire-smoke-detection-v6` | Apache-2.0 | `ml/export_fire_smoke.py` | производная |
| `models/yolos_tiny.onnx` | 24.9 MB | `7d48c854f29b` | `hustvl/yolos-tiny` (COCO) | Apache-2.0 | `ml/export_yolos_onnx.py` | производная |
| `models/dpt_large_ade20k.onnx` | 1305.4 MB | `731e3d2d3340` | `Intel/dpt-large-ade` (ADE20K) | Apache-2.0 | `ml/fetch_segmentation_model.py` | производная |
| **`models/fire_smoke_retinanet.onnx`** | **139.0 MB** | **`99224fe26ec6`** | обучен в репозитории на D-Fire (CC0) | BSD-3-Clause (torchvision) + CC0 | `ml/train_dfire_retinanet.py` (~2.5 ч GPU) | **уникальная** |
| **`models/fire_smoke_retinanet.pt`** | **139.1 MB** | **`1ffeb30213e5`** | тот же чекпоинт | то же | то же | **уникальная** |

## Экспериментальные / негативные

| Файл | Размер | SHA-256 (12) | Назначение | Лицензия |
|---|---:|---|---|---|
| `models/fire_smoke_fasterrcnn.pt` | 72.5 MB | `04b9be36481b` | негативный эксперимент; ONNX-экспорт сломан | BSD-3-Clause + CC0 |
| `models/fire_smoke_fasterrcnn_last.pt` | 72.5 MB | `edcfa193a6c5` | последняя эпоха | то же |
| `models/dfire_multilabel_mobilenet.onnx/.pt` | 5.8/5.9 MB | `1d259fb9bb37` / `ab82d1c82b94` | отклонён (smoke FPR 0.775) | Apache-2.0 |
| `models/candidates/*.onnx` | 11.6–36.3 MB | см. `docs/internal/RESEARCH.md` | проверенные кандидаты | разные, отклонены |
| `models/rejected/*` | 6.0–11.7 MB | — | отклонённые детекторы | отклонены |

Конфиги обучения и метрики: `models/*.json`,
`benchmarks/results/dfire-retinanet-20261127-004500.json`,
`benchmarks/results/dfire-detector-20261126-215439.json`,
`benchmarks/manifest_dfire_det.json`.

## Где что хранится

| Место | Содержимое |
|---|---|
| GitHub Git | исходники, документация, тесты, скриншоты, манифесты, метрики |
| GitHub Release `v0.9.0` (private assets) | `Kardon-Windows.zip` (455.7 МБ, SHA-256 `d5f81860…7f44`), `SHA256SUMS`, release notes |
| Пользовательский ZIP | RetinaNet ONNX, ViT ONNX, YOLOS ONNX, registry; PyroVision скачивается при первом запуске |
| Локальная резервная копия `E:\Backups\siberia-net` | все веса, оба ONNX/PT, DPT, ViT, базы SQLite, Git bundle |
| Восстанавливается скриптами | PyroVision, ViT, YOLOS, DPT |
| Не публикуется | D-Fire parquet (CC0, но 6 ГБ), приватные фото, `development_tools/local`, `data/results.db` |

## Проверка целостности

```powershell
Get-FileHash models\fire_smoke_retinanet.onnx -Algorithm SHA256
Get-FileHash models\fire_smoke_retinanet.pt -Algorithm SHA256
```

Файл `SHA256SUMS` в Release содержит хэши приложенных артефактов.
