# Статус проекта

Обновлено: 2026-11-27 (итерация 09). История — `docs/DEVELOPMENT_LOG.md`,
подробные логи — `progress/logs/`.

## Версия и репозиторий

- Версия: **0.8.0**.
- Репозиторий: https://github.com/siberia-net/siberia-net (private).
- Ветка разработки: `refactor/project-structure` → `main` через PR.
- Релиз: https://github.com/siberia-net/siberia-net/releases/tag/v0.8.0
- Пользовательский ZIP: `Siberia-Net-Windows.zip` (~455 МБ) в релизе

## Что работает

- Анализ фотографии: wildfire, 4-class fire/smoke, рамки fire/smoke, PDF/JSON.
- Сегментация растительности DPT-Large (если модель установлена).
- Раздел объектов YOLOS-tiny (COCO, ONNX).
- Архив, поиск, CSV, PDF/JSON, аннотированный кадр.
- CPU-режим; GPU-режим при наличии `.venv-gpu`.
- START.bat: первичная установка, загрузка весов, запуск браузера.

## Ограничения

- AP50 fire 0.676 на 39 боксах held-out; ночные блики дают ложные рамки.
- DPT не NDVI и не агродиагноз.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- DPT-веса (~1.3 ГБ) не входят в пользовательский ZIP.
- Карта использует интернет-подложку.

## Следующие действия

1. Второй source-held-out набор и ночные негативы для детектора.
2. Калибровка confidence детектора.
3. Проверка Linux/macOS на реальной машине.
