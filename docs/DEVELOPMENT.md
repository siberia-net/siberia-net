# Разработка KARDON 2.0

## 1. Быстрый старт

Требования для разработки: Windows 10/11 x64, Python 3.12–3.14, Node.js 20+, Rust/Tauri CLI и NSIS (для установщика). Для работы установленного приложения Python/Node не нужны.

```powershell
# окружение Python (один раз)
powershell -ExecutionPolicy Bypass -File tools\setup.ps1

# backend (FastAPI + статический frontend)
.venv\Scripts\python.exe -m kardon.api --port 8000

# frontend dev-сервер (Vite, прокси /api на 8000)
cd frontend
npm install
npm run dev            # http://127.0.0.1:5173/workspace
```

Открыть приложение целиком: `START.bat` или `pwsh -File start.ps1`. Сборка frontend в `static/`:

```powershell
cd frontend; npm run build
# скопировать frontend/dist/* в static/ (это делает build.ps1)
```

## 2. Где находится основная логика

### Frontend

```text
frontend/src/App.tsx                 маршруты /, /workspace, /agro, /app, /documents, /console; View Transitions
frontend/src/components/WorkspacePage.tsx  оболочка рабочего пространства 2.0 (навигация, URL-состояние, мастер, палитра)
frontend/src/features/
  Overview.tsx        «что происходит / что требует внимания / что делать сейчас»
  Fields.tsx          список полей и карточка поля (обзор, наблюдения, съёмки, экономика, отчёты)
  Surveys.tsx         библиотека съёмок, карта/3D (MapPanel), детали проекта
  SurveyImport.tsx    пошаговый импорт: поле → файлы → анализ → результат
  Analysis.tsx        диагностика листа и разбор кадра, доказательный статус
  Tasks.tsx           очередь проверки и поручения
  QueueDetail.tsx     карточка наблюдения: доказательства, приоритет, действия, история
  BioLab.tsx          исследования, группы, загрузка снимков, график, сравнение, экспорт
  Reports.tsx         полевые/период/экономика/съёмка/BioLab, история и подпись
  Settings.tsx        организация, модели, данные/обучение, интерфейс, обновления, расширенные
  EconomicsPanel.tsx  измеренные данные, допущения, сценарии, план/факт
  Frames.tsx          сетка кадров серии
  shared.tsx          примитивы: Icon, Modal, Tabs, EvidenceBadge, PriorityBadge, Notice, EmptyState, Disclosure
  workApi.ts          типы и вызовы /api/intelligence, /api/tasks, /api/biolab
frontend/src/lib/api.ts              общий API-клиент (проекты, модели, карта, отчёты и т.д.)
frontend/src/lib/format.ts           форматирование, friendlyError
frontend/src/styles/kardon/          tokens.css + work.css (рабочие экраны 2.0) + стили совместимых компонентов
```

Дизайн-правила: новые рабочие экраны используют только классы `.k2-*` и токены `--k2-*`/общие токены; не добавлять глобальные переопределения вне `.k2-shell`. Прогрессивное раскрытие: основное действие и понятный вывод — на первом плане, технические детали — в `Disclosure`. Новые строки интерфейса — на русском, без декоративных английских подписей и выдуманных метрик.

### Backend

```text
kardon/api/server.py          сборка FastAPI, проекты/серии/загрузка/анализ/отчёты, раздача static/
kardon/api/core_api.py        /api/intelligence/* и /api/tasks/*
kardon/api/biolab_api.py      /api/biolab/*
kardon/api/agro_api.py        /api/agro/* (поля, диагностика, наблюдения, планы, техника, 1С)
kardon/api/intelligence_api.py модели, онбординг, документы, шаблоны
kardon/api/product_api.py     бэкапы, организация, плагины, диагностика
kardon/api/studio_api.py      импорт папок, карта/GeoJSON, terrain, датасеты, подписи
kardon/core/intelligence.py   доказательные статусы, очередь, карточки полей, learning
kardon/core/economics.py      экономика и допущения
kardon/core/biolab.py         метрики растений, статистика, CSV
kardon/core/tasks.py          поручения
kardon/core/workspace.py      проекты, серии, кадры, проверки, задания импорта, аудит
kardon/core/storage.py        SQLite анализов; connect() — единая точка подключения
kardon/vision/                пайплайн анализа, растительность, качество
kardon/agro/                  диагностика листьев, паспорта, планировщик, БД, 1С, PDF
kardon/reports/               PDF-отчёты (intelligence.py — новые отчёты 2.0)
native/kardon_metrics.cpp     C++/WIC префлайт
```

Правила backend: маршрут валидирует вход и вызывает доменный модуль; хранение — через `storage.connect()`/доменные функции; ошибки пользователю — понятные русские сообщения без traceback; существующие таблицы расширять миграциями (`ALTER TABLE ... ADD COLUMN`), не удаляя данные. Новые сущности 2.0 уже имеют таблицы: `agro_review_history`, `field_tasks`, `review_notes`, `biolab_studies`, `biolab_groups`, `biolab_observations`; в `agro_fields` добавлен `project_id`, в `agro_observations` — `review_note`.

## 3. Как добавить новую функцию

1. **Определить домен:** поле/наблюдение → `agro/store.py`/`intelligence.py`; съёмки → `workspace.py`/`jobs.py`; модель → `vision/`, `model_manager.py`; BioLab → `biolab.py`; экономика → `economics.py`; отчёт → `reports/intelligence.py`.
2. **Добавить хранение и миграцию** в соответствующем модуле. Проверить, что путь БД берётся из `storage.connect()` (уважает `KARDON_RESULTS_DB`), а файлы — из `KARDON_DATA_DIR` (см. `_data_dir()` в `biolab.py`/`intelligence.py`).
3. **Добавить функцию и API-маршрут** в `core_api.py`/`biolab_api.py`/профильном роутере. Использовать Pydantic-модели и `HTTPException` с понятным `detail`.
4. **Добавить вызов в `frontend/src/features/workApi.ts`** и использовать его в компоненте функциональной области. Не класть бизнес-логику в общий `shared.tsx`.
5. **Добавить тест** в `tests/` (API через `TestClient`, логика — напрямую). Примеры — `tests/test_kardon2.py`.
6. **Проверить UI в браузере** (Playwright) на десктопе и мобильном; проверить отсутствие горизонтального переполнения и ошибок консоли.
7. **Обновить документацию:** `README.md`, `ARCHITECTURE.md`/`ALGORITHMS.md` при изменении логики, `docs/DEVELOPMENT_LOG.md`, при выпуске — release notes.

Примеры типовых задач:

- **Новый фактор очереди:** добавить правило в `_priority`/`review_queue` в `intelligence.py`, вес и понятную подпись; проверить, что UI показывает факторы автоматически (`QueueDetail`).
- **Новый отчёт:** собрать данные в `core_api.py`, рендер PDF/CSV в `reports/intelligence.py` (fpdf2, кириллица), кнопки — в `Reports.tsx`.
- **Новый признак BioLab:** добавить вычисление в `analyze_image_bytes` (`biolab.py`), ключ в `TRAITS`/`COMPARE_TRAITS`, подпись в `TRAIT_LABELS`; UI-таблица и график подхватят его.
- **Новая модель:** описать в `models/registry.json`, добавить загрузчик/инференс, отметить лицензию и ограничения; не включать веса в Git.

## 4. Проверки

```powershell
# Python-тесты
.venv\Scripts\python.exe -m pytest -q

# линтеры
C:\Users\Sultan\.local\bin\ruff.exe check kardon tests tools
C:\Users\Sultan\.local\bin\uvx.exe vulture kardon tests --min-confidence 80 --exclude "static,frontend,desktop,models,data,research/benchmarks"

# frontend
cd frontend
npm run build            # tsc --noEmit + vite build
npx --yes knip --no-progress
npx --yes jscpd --min-tokens 70 --reporters console ...   # см. docs/TOOLING.md

# нативный модуль (MSVC)
powershell -File native\build.ps1
```

Тесты используют отдельные `KARDON_DATA_DIR`/`KARDON_RESULTS_DB` из `tests/conftest.py`; не запускайте разрушающие эксперименты на реальном `data/results.db`.

## 5. Сборка установщика

Одна команда:

```powershell
pwsh -File build.ps1
# или BUILD.bat
```

Шаги: сборка frontend → копирование в `static/` → сборка sidecar PyInstaller (`desktop/build_sidecar.ps1`) → Tauri/NSIS → печать пути, размера и SHA-256. Результат: `desktop\src-tauri\target\release\bundle\nsis\KARDON_<версия>_x64-setup.exe`. Портативный запуск: `desktop\src-tauri\target\release\kardon-desktop.exe`.

Версия хранится в `kardon/version.py`; после изменения запустить:

```powershell
.venv\Scripts\python.exe tools\sync_version.py
```

Скрипт обновляет `frontend/package.json`, `package-lock.json`, `desktop/package.json`, `tauri.conf.json`, `Cargo.toml`/`Cargo.lock`, `pyproject.toml`. Не публиковать GitHub Release без разрешения владельца.

## 6. Проверка пользовательских сценариев

Для проверки разделов запустите `python tools/ui_final_audit.py --base http://127.0.0.1:8000` на отдельной тестовой базе. Завершите первый запуск и откройте учебное хозяйство перед проверкой. Проверять:

1. новый пользователь понимает назначение (обзор/первый запуск);
2. создание поля;
3. импорт съёмки и диагностика листа → результат;
4. подтверждение/исправление наблюдения в очереди;
5. отчёт по полю/съёмке и проверка подписи;
6. BioLab: исследование → группы → снимки → сравнение → экспорт;
7. Model Manager / мастер первого запуска.

Автоматические проверки не заменяют тестирование с реальным агроном и чистую установку на отдельном профиле Windows.

## 7. Совместимость и границы

- Не удалять старые маршруты `/agro`, `/app`, `/documents`, `/console` без переноса их функций в расширенный режим.
- Не менять формат существующих таблиц разрушающе; новые поля — с значениями по умолчанию.
- Не ослаблять LAN-токен и проверки путей файлов.
- Гражданский офлайн-анализ; никакого управления БПЛА, телеметрии и трекинга людей/транспорта.
- Секреты, веса, датасеты, БД и пользовательские файлы не коммитить.


## 7. Дополнения 2.0.0-rc.2

### Новые модули и команды

- `kardon/core/calibration.py` — калибровка и словесные градации уверенности.
- `ml/training/calibrate_plantdoc.py` — воспроизводимая оценка PlantDoc с
  калибровкой: `.venv\Scripts\python.exe ml\training\calibrate_plantdoc.py --model-dir models\agro\plantdoc-mobilenetv3-v2 --write-calibration`.
- `ml/training/finetune_plantdoc.py` — добавлены `--strong-aug`, `--balanced`,
  `--lr`, `--label-smoothing` (эксперимент v3 сохранён как отклонённый).
- `kardon/core/datasets.py` — манифесты датасетов и журнал экспериментов:
  `python -m kardon.core.datasets build ...`, `verify ...`, `list --provenance`.
- `kardon/core/project_export.py` — экспорт/импорт проекта ZIP (API
  `/api/intelligence/projects/{id}/export.zip` и `POST /api/intelligence/projects/import`).
- `tools/profile_runtime.py` — компактный профиль запуска, памяти, инференса,
  API и PDF; результаты — в `docs/PERFORMANCE.md`.
- `tests/test_science.py`, `tests/test_project_export.py` — тесты калибровки,
  статистики BioLab, динамики поля, манифестов и переноса проекта.

### Что изменилось в модели по умолчанию

`kardon/agro/models.py` предпочитает полевую модель `plantdoc-mobilenetv3-v2`,
если она установлена; `desktop/build_sidecar.ps1` включает в sidecar и
PlantVillage, и PlantDoc v2 вместе с `calibration.json`. Состояние выбранной
модели хранится в `KARDON_DATA_DIR` (а не в общей папке проекта), поэтому
тесты и разные профили не перезаписывают выбор друг друга.

## 8. Дополнения 2.0.0-rc.3

- **Чистый ML-протокол:**
  `python ml/training/prepare_plantdoc_clean.py` (создаёт `ml/datasets/plantdoc-clean.json`),
  `python ml/training/build_plantdoc_cache.py` (локальный кэш 512 px в `data/agro/plantdoc/clean_cache`),
  `python ml/training/finetune_plantdoc.py --manifest ml/datasets/plantdoc-clean.json --cache-root data/agro/plantdoc/clean_cache --out models/agro/plantdoc-mobilenetv3-clean --epochs 12 --batch 32 --workers 4 --lr 2e-4 --seed 42`,
  `python ml/training/calibrate_plantdoc.py --model-dir models/agro/plantdoc-mobilenetv3-clean --manifest ml/datasets/plantdoc-clean.json --write-calibration`.
  Кэш используется только для train/val; итоговая оценка идёт по оригиналам.
- **Проверка BioLab:** `python research/verify_biolab_stats.py` (нужен SciPy в среде
  разработки; в продукт не импортируется) → `research/biolab_stats_verification.json`.
- **Модель по умолчанию:** `plantdoc-mobilenetv3-clean`; sidecar собирает
  `plantvillage-mobilenetv3` и `plantdoc-mobilenetv3-clean`. Локальная `v2` остаётся
  для истории/сравнения; в чистом профиле она не выбирается.
- **Удалены legacy-страницы:** `AgroPage`, `AnalyzerPage`, `DocumentsPage`,
  `ConsolePage`, `ConsoleScene`, `TerrainScene`, `FlatMap`, `StreetMap`,
  `ObjectWorkspace`, `ResultView`, `DisplayDrone` и CSS `agro/analyzer/console/documents`.
  Их заменяют `features/Plan.tsx`, `features/Documents.tsx`, `features/FrameAnalyzer.tsx`,
  `features/BatchAnalysis.tsx`; маршруты-алиасы обрабатываются в `App.tsx`/`WorkspacePage.tsx`.
- **Frontend-зависимости:** удалены неиспользуемые `@panzoom/panzoom`, `d3-contour`,
  `@types/d3-contour`; `npx knip` и `npx tsc --noEmit` должны быть чистыми.
- **Версия:** 2.0.0-rc.3 синхронизирована в `kardon/version.py`, `pyproject.toml`,
  `frontend/package.json`, `desktop/package.json`, `tauri.conf.json`, `Cargo.toml/lock`.


## KARDON 2.0.0: команды финальной сборки и проверки

```powershell
# Комплект моделей: манифест, staging для sidecar, проверка
.venv\Scripts\python.exe tools\build_model_pack.py --manifest --models models
.venv\Scripts\python.exe tools\build_model_pack.py --verify models

# Полная сборка: frontend -> static -> sidecar (PyInstaller + модели) -> Tauri NSIS
# (WebView2 Offline Installer встраивается; старые установщики сохраняются)
pwsh -File build.ps1
# Результат: desktop/src-tauri/target/release/bundle/nsis/KARDON_2.0.0_x64-full-setup.exe
# (+ KARDON_2.0.0_x64-setup.exe)

# Проверки
.venv\Scripts\python.exe -m pytest -q
C:\Users\Sultan\.local\bin\ruff.exe check kardon tests tools
cd frontend; npx tsc --noEmit; npx --yes knip --no-progress; npm run build
```

- **Полевая модель:** `models/agro/plantdoc-efficientnet-b0-clean` (FIELD_MODEL в
  `kardon/agro/models.py`, STATE_SCHEMA = 3; старые профили мигрируют один раз).
  Обучение: `finetune_plantdoc.py --arch efficientnet_b0 --imagenet --manifest
  ml/datasets/plantdoc-clean.json --cache-root data/agro/plantdoc/clean_cache
  --out models/agro/plantdoc-efficientnet-b0-clean --epochs 12 --batch 32 --workers 4
  --lr 2e-4 --seed 42`; калибровка: `calibrate_plantdoc.py --model-dir ... --manifest
  ml/datasets/plantdoc-clean.json --write-calibration`.
- **Лабораторная модель:** `prepare_plantvillage_clean.py` →
  `train_plantvillage_clean.py --out models/agro/plantvillage-mobilenetv3` →
  `calibrate_plantdoc.py --model-dir models/agro/plantvillage-mobilenetv3 --data
  data/agro/plantvillage --manifest ml/datasets/plantvillage-clean.json --write-calibration`.
- **Frontend-карта:** визуализации — `frontend/src/charts/core.tsx`, 3D — `plots3d.tsx`;
  экономика — `features/EconomicsPanel.tsx`; BioLab — `features/BioLab.tsx` (маски:
  `kardon/core/biolab.py::overlay_png` и API `/observations/{id}/overlay`);
  ML-аналитика — `features/Analysis.tsx`; поля — `features/Fields.tsx`; обзор —
  `features/Overview.tsx`.
- **Первый запуск:** `kardon/core/onboarding.py::bundle_readiness`; экран готовности —
  `frontend/src/components/FirstRunSetup.tsx` (`state.mode === "ready"`).
- **Sidecar:** `desktop/build_sidecar.ps1` вызывает `build_model_pack.py --stage`,
  передаёт один каталог `models/` в PyInstaller и проверяет комплект после копирования.
  `desktop/src-tauri/tauri.conf.json`: `webviewInstallMode.type = "offlineInstaller"`.
