# ML-эксперименты: воспроизводимость

Документ описывает, как второй разработчик может повторить учебные эксперименты
на независимых гражданских данных. Все команды выполняются из корня репозитория.
Тяжёлые веса и датасеты не коммитятся.

## Окружения

| Задача | Окружение | Файл зависимостей |
|---|---|---|
| Продукт (CPU) | `.venv` | `requirements.txt` |
| Продукт (GPU) | `.venv-gpu` | `requirements-gpu.txt` (отдельно!) |
| Экспорт ViT/YOLOS/DPT | `.venv-ml` | `requirements-objects.txt`, `requirements-benchmark.txt` |
| Обучение детектора | `.venv-ml` (torch CUDA) | `requirements-benchmark.txt` |
| Память/MCP | `.venv` + extra | `requirements-memory.txt` |

CUDA-сборка torch и CPU-сборка onnxruntime не ставятся в одно окружение:
для GPU используется `.venv-gpu` с `onnxruntime-gpu[cuda,cudnn]`.
`vision/runtime.py` сам подхватывает DLL из pip-пакетов `nvidia-*`;
`SIBERIA_DEVICE=cpu` принудительно отключает GPU.

## 1. Классификация wildfire (PyroVision)

```powershell
.venv\Scripts\python.exe scripts\fetch_model.py --all
.venv\Scripts\python.exe scripts\benchmark_models.py --manifest benchmarks\manifest_openfire_val_smoke.json
```

Данные: PyroVision OpenFire (Apache-2.0), веб-кадры. Метрики — accuracy,
precision/recall, F1, latency, размер. Результаты: `benchmarks/results/`.

## 2. 4-class fire/smoke (ViT)

```powershell
.venv\Scripts\python.exe scripts\export_fire_smoke.py    # ONNX из safetensors
.venv\Scripts\python.exe scripts\benchmark_fire_smoke.py
.venv\Scripts\python.exe scripts\calibrate_fire_smoke.py
```

Данные: D-Fire (CC0) через зеркало `badsaarow/d-fire`. Важно: шарды D-Fire
содержат cross-shard near-duplicates (см. `benchmarks/results/dfire-audit.json`),
поэтому метрики считаются «smoke-оценкой», а не независимой валидацией.

## 3. Аудит данных D-Fire

```powershell
.venv\Scripts\python.exe scripts\audit_dfire.py
```

Считает точные дубликаты, near-duplicates (dHash, Hamming ≤ 5), источники
(AoF/WEB/PublicDataset). Результат: `benchmarks/results/dfire-audit.json`.

## 4. Детектор огня/дыма (учебный, FasterRCNN MobileNetV3-FPN)

Подготовка данных (скачивает 3 parquet-шарда, ~615 МБ):

```powershell
.venv\Scripts\python.exe scripts\prepare_dfire_det.py --download
```

Сплиты фиксированы в `benchmarks/manifest_dfire_det.json`:

- train: test-00000 (AoF) + test-00002 (WEB), 88%;
- val: те же шарды, детерминированные 12%;
- test_mixed: test-00001 после удаления near-duplicates с train;
- test_public: только PublicDataset из test-00001 (held-out источник).

Обучение (GPU). Основная модель — RetinaNet:

```powershell
.venv-ml\Scripts\python.exe scripts\train_dfire_retinanet.py --epochs 10 --batch-size 4 --size 512
```

FasterRCNN (негативный эксперимент; ONNX-экспорт в torch 2.9.1 сломан):

```powershell
.venv-ml\Scripts\python.exe scripts\train_dfire_detector.py --epochs 20 --batch-size 4 --workers 0
```

RetinaNet сохраняет `models/fire_smoke_retinanet.pt` и `.onnx`, пишет
`benchmarks/results/dfire-retinanet-<timestamp>.json` с AP@50, AP@50:95,
FPR@0.3/0.5, latency и конфигом. Фактические результаты (10 эпох):
test_public AP50 smoke 0.802 / fire 0.676, FPR@0.5 6.5%; test_mixed
0.782 / 0.637, FPR@0.5 0.7%. FasterRCNN: 0.688 / 0.506, FPR@0.5 32%. Архитектура и COCO-инициализация —
torchvision (BSD-3-Clause), данные — D-Fire (CC0).

Ограничение: даже при честном source-held-out тесте набор небольшой,
поэтому метрики — учебные, а не промышленная валидация.

## 5. Семантическая сегментация растительности (DPT-Large, ADE20K)

```powershell
.venv-ml\Scripts\python.exe scripts\fetch_segmentation_model.py
```

Скачивает `Intel/dpt-large-ade` (Apache-2.0), экспортирует ONNX.
Классы растительности: tree, grass, plant, flower, palm. «earth» и «field»
не считаются растительностью. Это не NDVI и не агрономический диагноз.

## 6. Сравнение CPU/GPU

```powershell
.venv\Scripts\python.exe     scripts\benchmark_runtime.py --label cpu
.venv-gpu\Scripts\python.exe scripts\benchmark_runtime.py --label gpu
```

Скрипт пишет фактический провайдер сессии, mean/median latency, RSS и
занятую память GPU. Результаты: `benchmarks/results/runtime-*.json`.

## 7. Объекты (YOLOS-tiny, COCO)

```powershell
.venv\Scripts\python.exe scripts\export_yolos_onnx.py
```

Экспорт `hustvl/yolos-tiny` (Apache-2.0) в ONNX; продукт работает на
onnxruntime, torch/transformers нужны только для экспорта. Разрешённые
категории: person, car, truck, bus, motorcycle, bicycle. Без трекинга,
распознавания личности и геолокации.
