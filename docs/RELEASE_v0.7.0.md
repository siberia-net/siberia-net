# SIBERIA / NET v0.7.0 — гражданский офлайн-анализ изображений

Приватный релиз исследовательского прототипа. Не является сертифицированной
системой пожаротушения и не выдаёт экспериментальные метрики за промышленную
точность.

## Что реализовано

- Офлайн-анализ одной фотографии: wildfire-вероятность, 4-class fire/smoke,
  человеческое заключение и предупреждения о неопределённости.
- Реальная локализация огня и дыма: RetinaNet-ResNet50-FPN, обученный на
  D-Fire (CC0), с аннотированным кадром.
- Семантическая сегментация растительности DPT-Large (ADE20K, Apache-2.0):
  маска и доля кадра; RGB-индексы ExG/VARI/GLI сохранены.
- Независимый раздел «Объекты»: YOLOS-tiny (COCO) через ONNX, категории
  person/car/truck/bus/motorcycle/bicycle.
- Архив с поиском, фильтрами, PDF/JSON/CSV и аннотированным изображением.
- CPU и NVIDIA GPU-режимы; фактические замеры ускорения от 1.8 до 10.4 раза.
- SQLite-память разработки, гибридный RAG и MCP (необязательны для продукта).

## Модели

| Модель | Задача | Лицензия |
|---|---|---|
| PyroVision RexNet1.0x | wildfire, кадр | Apache-2.0 |
| ViT-B/16 4-class, T=1.7 | none/fire/smoke/both | Apache-2.0 |
| RetinaNet-R50-FPN | bbox fire/smoke | BSD-3-Clause + CC0 D-Fire |
| DPT-Large ADE20K | маска растительности | Apache-2.0 |
| YOLOS-tiny | объекты COCO | Apache-2.0 |

Метрики детектора на source-held-out PublicDataset (102 кадра, 39 fire-боксов):
AP50 smoke 0.802, fire 0.676, FPR@0.5 6.5%. Выборка небольшая — это учебная,
не промышленная оценка.

## Системные требования

- Windows 10/11 (проверено), Python 3.14 через `uv`, 8 ГБ RAM.
- CPU-режим: без NVIDIA GPU.
- GPU-режим: NVIDIA + драйвер, CUDA 13/cuDNN 9 из pip (`onnxruntime-gpu`).
- Диск: ~1.5 ГБ продукт + веса; DPT-сегментация ~1.3 ГБ опционально.

## Установка

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.\start.ps1

# GPU
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu
.\start.ps1 -Gpu
```

Linux/macOS: `./setup.sh --objects`, `./start.sh` (синтаксис проверен, реальный
запуск не выполнялся).

## Известные ограничения

- AP fire 0.676 на 39 боксах: широкий доверительный интервал.
- Ночные блики дают ложные fire-рамки; слабый дым обнаруживается не всегда.
- DPT — не NDVI, не диагноз болезней и не оценка урожайности.
- Linux/macOS и GPU кроме RTX 3050 не проверялись.
- Нет видео, управления БПЛА, роевой логики, трекинга людей/транспорта.

## Документация

- `README.md` — установка и обзор.
- `docs/ARCHITECTURE.md`, `docs/RESEARCH.md`, `docs/ML_EXPERIMENTS.md`.
- `docs/MODEL_INVENTORY.md` — веса, SHA-256, восстановление.
- `README_SULTAN.md` — история вклада.

## Авторы

Sultan Galeev ([@Leis4](https://github.com/Leis4)) — co-founder, ML/CV,
архитектура, AI-assisted development. Партнёр-соучредитель —
[@superbelka228](https://github.com/superbelka228); зона `swarm/`/`security/`
в этот репозиторий не входит. Подробно — `AUTHORS.md`.
