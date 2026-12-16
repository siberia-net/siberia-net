# KARDON 3.0 — технический ответник для команды

Краткая версия для изучения за 2–3 часа + справка по файлам. Проект — локальная информационная платформа предприятия; KARDON не управляет физическими аппаратами, полётами и исполнительными механизмами.

## 1. Архитектура в одном абзаце

`Desktop` (Tauri + Rust) или `KARDON BOX` (локальный Python backend + веб-интерфейс) запускают FastAPI-сервер `kardon/api/server.py`, который отдаёт собранный React-интерфейс из `static/` и REST API. Платформенные данные хранятся в SQLite (`data/results.db`, таблицы `platform_*`) или в PostgreSQL (корпоративный режим, диалектный слой в `kardon/core/platform.py`). Анализ растений выполняется локально ONNX-моделями, OCR — RapidOCR/PP-OCRv5, поиск памяти — FTS5 (SQLite) или `to_tsvector('russian', …)` (PostgreSQL), без обязательного Ollama.

## 2. Направления: что это, зачем, где, ограничения

| Направление | Что это и зачем | Где в коде | Ограничение / вопрос комиссии |
|---|---|---|---|
| Python backend | FastAPI-сервер, бизнес-логика, REST API | `kardon/api/server.py`, `kardon/api/platform_api.py`, `kardon/core/platform*.py` | Один процесс; не микросервисы; запускается локально. |
| React + TypeScript | Интерфейс рабочего пространства, ленивые разделы | `frontend/src/App.tsx`, `components/WorkspacePage.tsx`, `features/platform/*.tsx`, `lib/platformApi.ts` | Требует сборки Vite; в поставке уже собран в `static/`. |
| Rust + Tauri | Нативное окно Desktop и sidecar | `desktop/src-tauri/src/*.rs`, `desktop/src-tauri/tauri.conf.json` | BOX работает без Tauri; Rust не переписывает backend. |
| C++ | Нативные ускорители/зависимости прежних версий | `native/` (если собрано), используется существующими модулями | В новой платформенной логике C++ не добавлялся; нет управления железом. |
| SQLite | Автономная БД по умолчанию, один файл | `kardon/core/storage.py`, `platform.py::get_db/_q/_x` | Один узел; для нескольких пользователей — PostgreSQL. |
| PostgreSQL | Корпоративный режим хранения `platform_*` | `platform.py` (диалектный слой), `platform_integrations.py` (`postgres_*`) | Реально проверен на PostgreSQL 16.2 (локальный изолированный экземпляр), включая миграцию, FTS, backup/restore. |
| REST API | Обмен UI и внешних интеграций с backend | `/api/platform/*`, `/api/health`, `/api/agro/*` | Не является интерфейсом управления техникой. |
| ONNX Runtime | Локальный инференс моделей на CPU | `kardon/agro/vision.py`, `kardon/core/platform.py::diagnose_plant_file` | CPU-режим; GPU-провайдеры не обязательны. |
| EfficientNet-B0 | Полевая диагностика растений (PlantDoc Clean, 27 классов) | `models/agro/plantdoc-efficientnet-b0-clean/`, `kardon/agro/` | Accuracy 0.7032 на clean-тесте (502 фото, развивающая оценка); проверка специалистом обязательна. |
| MobileNetV3 | Лабораторная альтернатива (PlantVillage Clean, 38 классов) | `models/agro/plantvillage-mobilenetv3/` | Accuracy 0.9921 — лабораторные условия, не поле. Модели не переобучались. |
| Компьютерное зрение | Диагностика растений, OCR, изображения наблюдений | `platform.py::diagnose_plant_file`, `platform_demo/plants/`, `kardon/core/documents.py` | Нет универсального распознавания людей/объектов и пожаров в поставке 3.0. |
| Полнотекстовый поиск | Поиск по памяти без LLM | `platform.py::list_memory`, `_ensure_memory_fts`, `platform_genesis.py::global_search` | SQLite FTS5 unicode61 / PostgreSQL russian FTS + ILIKE; без семантических обещаний. |
| OCR | Текст PDF/сканов для памяти и поиска | `kardon/core/documents.py`, `platform_api.py::document_upload`, `platform_genesis.py::batch_import_confirm` | RapidOCR/PP-OCRv5 Cyrillic; качество зависит от скана; оригинал сохраняется. |
| Корпоративная память | Записи 5 типов, связи, история, архив, контекст, передача опыта | `platform.py::create_memory/list_memory/get_memory`, `platform_genesis.py::object_context/onboarding_pack/duplicate_candidates` | Не заменяет эксперта; предположения явно отделены от фактов; дубликаты не удаляются автоматически. |
| Информационные интеграции | 1С (стенд/OData), таблицы, адаптеры | `platform_integrations.py`, `platform_adapters.py`, `platform_genesis.py::batch_*` | Реальная 1С не подключалась; проверен учебный стенд; обмен только информационный. |
| KARDON BOX | Тот же backend + веб-интерфейс без обязательного Tauri | `tools/start_box.ps1`, `START-BOX.bat`, `docker-compose.box.yml`, `platform_api.py::box_*`, `SettingsSection.tsx` | Реализована программная редакция; физический корпус — концепт (`docs/BOX_CONCEPT.md`). |
| Экономические расчёты | Смета освоения, маржа, окупаемость, чувствительность, сравнение участков | `platform_genesis.py::parcel_economics/compare_parcels`, `LandSection.tsx`, `GenesisPanels.tsx::LandGenesisPanel` | Только введённые допущения пользователя; не рыночная стоимость и не финансовый прогноз. |
| Резервное копирование | ZIP + manifest + SHA-256 + platform-backup.json; проверка и восстановление в новое предприятие | `platform.py::backup_data`, `platform_genesis.py::verify_backup/restore_backup_new_enterprise/export_bundle` | Не облако; восстановление не перезаписывает рабочую базу. |

## 3. Как проходит ключевой сценарий

1. **Демо-хозяйство:** `POST /api/platform/demo/seed` (сценарий `mixed|crop|livestock|poultry|land|education`) создаёт отдельное `is_demo=1` предприятие; реальные данные не затрагиваются. Удаление — `POST /api/platform/demo/remove`.
2. **Контекст объекта:** `GET /api/platform/knowledge/context/{field|equipment|parcel|department}/{id}` собирает память, документы, наблюдения, производство, обслуживание и инциденты в хронологию. Карточка поля/оборудования также возвращает `timeline`.
3. **Передача опыта:** `GET /api/platform/knowledge/handover?enterprise_id=...&department_id=...` и `.pdf` — подборка объектов, истории, повторяющихся проблем, открытых вопросов, подтверждённых рекомендаций, документов и ответственных. Ничего не генерируется.
4. **Поиск:** `Ctrl+K` в интерфейсе → `GET /api/platform/search`; память — `GET /api/platform/memory?query=...&author=...&date_from=...`.
5. **Импорт:** одиночная таблица (`/import/table/preview|confirm`) или пакет (`/import/batch/preview|confirm`, `/import/jobs`, `/import/jobs/{id}/cancel`) с SHA-256 и отменой созданных записей.
6. **Backup/export:** `/box/backup`, `/box/backups/verify`, `/box/backups/restore`, `/export/bundle` (открытый `kardon.farm-archive/1.0`: `manifest.json`, `open-farm.json`, документы, изображения).
7. **PostgreSQL:** `platform_integrations.py::postgres_save` → `postgres_migrate(preview=True)` показывает новые строки → `postgres_migrate()` сохраняет копию SQLite и переносит аддитивно без перезаписи → `postgres_switch("postgres")`.
8. **Корпоративный вход:** опционален (`platform_users.py`); выключен по умолчанию. Пароли — scrypt, сессии — случайный токен, хранится как SHA-256. При включении middleware `corporate_guard` в `server.py` проверяет Bearer/сессию и права по ролям.

## 4. Вопросы комиссии и короткие ответы

- **Это облако?** Нет: ядро и данные локальны; интернет нужен только для необязательных подложек карт, Ollama и обновлений.
- **Вы управляете дроном?** Нет. Только информационный паспорт, импортированные измерения/журналы и учебная программная симуляция инцидента с подтверждением специалиста.
- **Почему 1С не подключена?** У нас нет доступа к реальной конфигурации; реализованы профили, маппинг, предпросмотр/подтверждение/дубли/журнал и явно помеченный учебный стенд; пилот подключается по OData/обмену.
- **PostgreSQL проверен?** Да, на изолированном PostgreSQL 16.2: схема, миграция SQLite→PG с предпросмотром и копией, запись сущностей, русский FTS, backup/verify/restore, возврат на SQLite.
- **Откуда цифры экономики?** Из допущений пользователя; интерфейс показывает структуру, ₽/га, маржу, чувствительность и предупреждает, что это не рыночная оценка.
- **Почему 29 МБ моделей?** В 3.0 исключены универсальные детекторы людей/объектов и пожаров; оставлены 2 модели растений и OCR.
- **Что такое KARDON BOX?** Программная редакция того же ядра без обязательного окна Tauri; физический мини-ПК — концепт с тремя классами Start/Pro/Enterprise.
- **Использовался ли ИИ?** Да, ассистенты применялись для разработки под контролем команды; ответственность и проверка — на команде.

## 4a. Foundation: что добавлено в rc.3

- **Цифровой паспорт предприятия:** `platform_genesis.py::enterprise_passport` и `enterprise_passport_pdf`, API `GET /api/platform/enterprise/passport` и `/api/platform/reports/enterprise-passport.pdf`. Собирается автоматически из сохранённых данных (без повторного ручного ввода): профиль, подразделения, земля и экономика участков, оборудование/состояния/стоимость обслуживания, производство, документы, память, события истории. UI — ссылки «Паспорт PDF/JSON» в «Хозяйстве».
- **Разрешение сущностей:** `platform_genesis.py::entity_resolution_candidates`, `_entity_key`, `_similarity` + таблица `platform_entity_links`. Нормализует регистр/кавычки/№/слова «поле/участок», сравнивает названия (difflib) и предлагает возможные совпадения (например «Поле №3» и «Поле 3»), но не объединяет автоматически. Пользователь подтверждает связь через `POST /api/platform/knowledge/entity-links/confirm`; исходные записи и названия сохраняются. UI — блок в «Память → Передача опыта».
- **Память решений:** в `platform_memory_entries` добавлены аддитивные поля `context_json` и `outcome_json` (миграция `MIGRATION_COLUMNS`). `create_memory/update_memory` принимают `context` (проблема, материалы) и `outcome` (результат позже); они возвращаются в `MemoryEntry`, попадают в историю изменений и отображаются в карточке записи. В форме создания памяти появились поля «проблема», «материалы», «результат позже».
- **Универсальные адаптеры оборудования/отчётов:** `platform_adapters.py` — `schema_version`, `required_fields`, `unit_map`, проверка обязательных полей и единиц, нормализация названий (`normalize_name`), дубли по external_id/inventory_no (существующие и внутри файла), отчёт `validation`, запрет импорта при ошибках валидации, экспорт нормализованных данных `GET /api/platform/adapters/export` (`kardon.normalized/1.0`). Исходные названия пользователя не изменяются, `normalized_name` — ключ сравнения.
- **Опциональный GPU в продукте:** `kardon/agro/vision.py` теперь использует общий `kardon.vision.runtime.onnx_providers()` (CUDA/DirectML при наличии, иначе CPU); `KARDON_DEVICE=cpu` принудительно включает CPU. NVIDIA не обязательна. Глобальный ремонт Ollama/CUDA выполняет VERITAS; KARDON не создаёт вторую копию GPU-инфраструктуры и не заявляет GPU-инференс без фактической проверки.
- **1С:** добавлен пакет документации `docs/INTEGRATION_1C.md`; код профилей/стенда не переписывался.
- **Локальные инструкции:** в `AGENTS.md` закреплён компактный раздел «Локальная вычислительная инфраструктура (Foundation)».

## 5. Быстрый маршрут изучения кода

1. `docs/DEFENSE_GUIDE.md` — концепция и ограничения.
2. `kardon/core/platform.py` — схема, память, объекты, backup.
3. `kardon/core/platform_genesis.py` — поиск, контекст, handover, экономика, batch, restore, сценарии.
4. `kardon/core/platform_integrations.py` — PostgreSQL и 1С.
5. `kardon/api/platform_api.py` — HTTP-контракт.
6. `frontend/src/lib/platformApi.ts` → `WorkspacePage.tsx` → `features/platform/*`.
7. `tools/start_box.ps1`, `START-BOX.bat`, `docker-compose.box.yml` — запуск BOX.
