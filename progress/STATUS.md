# Статус проекта

Обновлено: 2026-11-27 (итерация 10). История — `docs/DEVELOPMENT_LOG.md`,
детальные записи — `progress/activity/`, вклад — `progress/contributors/`.

## Версия и репозиторий

- Продукт: **Kardon**, версия **0.9.0**.
- Репозиторий: https://github.com/siberia-net/siberia-net (private).
- Ветка: `feat/kardon-redesign` → `main` через PR.
- Предыдущий релиз: v0.8.0; новый — v0.9.0 (Kardon-Windows.zip).

## Что работает

- Анализ фотографии: пожар, огонь, дым, рамки, PDF/JSON.
- Семантическая маска растительности (если модель установлена).
- Раздел объектов YOLOS-tiny.
- Архив, поиск, CSV, PDF/JSON, аннотированный кадр.
- CPU/GPU режимы; `START.bat` для Windows.
- Локальная RAG-память и MCP для разработки.

## Сделано в итерации 10

- Ребрендинг Kardon; новые имя ZIP и релиз.
- Аудит Impeccable/axe, устранены мелкий текст, контраст и alt изображений.
- Новый визуальный стиль: стальной акцент, текстовые вкладки, меньше карточек.
- `progress/contributors`, `progress/activity`, `sync_progress.py`.
- `development_tools/design/DESIGN.md` и UI-skill.

## Ограничения

- AP50 fire 0.676 на 39 боксах held-out; ночные блики дают ложные рамки.
- DPT не NDVI и не агродиагноз.
- Linux/macOS не проверялись запуском; GPU проверен на RTX 3050.
- Приватный репозиторий требует авторизации для скачивания.
