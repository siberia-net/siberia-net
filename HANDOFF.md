# KARDON · передача работы (2026-12-14)

Ветка `main` (запушена), релиз опубликован.

## Где что лежит

- `kardon/` — backend: `api/` (FastAPI), `agro/` (продукт), `core/` (SQLite,
  поиск, отчёты), `vision/`, `lab/`, `reports/`.
- `frontend/` — исходники интерфейса; `static/` — собранная версия; стили —
  `frontend/src/styles/`.
- `research/` — изолированные исследования (swarm, security, benchmarks,
  deploy, старый Streamlit UI).
- `docs/README.md` — индекс; `progress/` — статус и задачи;
  `docs/agro/TZ_COVERAGE.md` — сверка с ТЗ.

## Что работает

- `/agro`: вкладки Обзор · Поле · Диагностика · Техника · Экономика · Отчёты
  (состояние в адресе), карта, план под бак и ветер, утверждение, журнал ТО с
  сервисным PDF, отчёты, экономика, обмен с 1С (dry-run).
- Модели: PlantVillage 0,9654 macro-F1 (лаборатория), PlantDoc v2 0,6059
  (обучение) / 0,5890 (пилот приложения).
- SQLite: поля, наблюдения (изображения по SHA-256), планы, обмен, техника,
  измерения, журнал ТО, роли.
- 181 тест, ruff чистый; браузерные проверки вкладок, клавиатуры и мобильного.

## Релиз

- `v1.5.0-agro.20261214` (prerelease) — визуальная реконструкция LIVING MATTER:
  https://github.com/siberia-net/siberia-net/releases/tag/v1.5.0-agro.20261214
- 135 071 478 байт (128,81 МиБ), SHA-256
  `0257B97FC3A60EEAA7BD91B319BC202223CAD1A93D195FABF7103935AAD2A317`
  (совпадает с digest на GitHub).
- Предыдущие `v1.4.2-agro.20261214` и `v1.4.1-agro.20261214` сохранены.
- Запуск: `START.bat`; сборка: `BUILD.bat` (одна команда, печатает SHA-256).

## Известные ограничения

- Нет Authenticode; установка на чистом профиле Windows не проверялась.
- 1С не сверена с реальной конфигурацией; OData по умолчанию dry-run.
- Полевая точность PlantDoc ≈0,59; решение принимает агроном.

## Следующее действие

1. Реальные фото хозяйства → `ml/training/eval_farm_folder.py`, обновить
   `docs/agro/MODEL_CARD.md`.
2. Конфигурация 1С → `data/agro/one_c.json` (шаблон `docs/agro/one_c.example.json`).
3. Чистый профиль Windows + решение по Authenticode; чек-лист —
   `docs/ops/RELEASE_CHECKLIST.md`.
