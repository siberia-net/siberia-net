# Архитектура KARDON 2.0

## 1. Назначение и границы

KARDON — локальная станция для гражданского агрономического анализа: диагностика растений по фото, разбор съёмок, паспорта полей, BioLab, экономика и отчёты. Всё работает на одном компьютере; обязательных облачных сервисов нет.

Прикладной поток растений (KARDON 4): фото → пакетная диагностика (`/api/platform/plants/diagnose-batch`, 1–20 файлов, ошибки по каждому файлу, антидубль по SHA-256 + поле + модель) → наблюдение в поле/Evidence с моделью, уверенностью, источником и исходным снимком → подтверждение/исправление/отложение специалистом → PDF-паспорт поля и CSV наблюдений. Демо-наблюдения изолированы от рабочего профиля; результат модели — предположение, не диагноз.

Вне границ: управление БПЛА и техникой, полётные задания, телеметрия, трекинг людей/транспорта, роевая логика. `research/` содержит изолированные исследования и не подключён к рабочему API.

## 2. Компоненты

```text
frontend/ (React 19 + TypeScript + Vite)
  src/App.tsx                  маршрутизация и View Transitions; лендинг и рабочие разделы
  src/features/                функциональные области рабочего пространства 2.0
    Overview, Fields, Surveys, Analysis, Tasks, BioLab, Reports, Settings
    SurveyImport, QueueDetail, EconomicsPanel, Frames
    shared.tsx                 примитивы: модальные окна, вкладки, статусы, уведомления
    workApi.ts                 типы и вызовы API Intelligence/BioLab/Tasks
  src/components/              общие и совместимые компоненты (карта, модели, документы,
                               старые страницы /agro, /app, /documents, /console)
  src/lib/                     api.ts, format.ts, i18n.ts, updater.ts, desktop.ts
  src/styles/kardon/           tokens/base/primitives + work.css для рабочих экранов 2.0
  src/features/workApi.ts → /api/intelligence/*, /api/tasks/*, /api/biolab/*

kardon/ (Python 3.12+, FastAPI)
  api/server.py                сборка приложения, проекты/серии/анализ, отчёты, раздача static/
  api/core_api.py              /api/intelligence (обзор, очередь, поля, экономика, отчёты, learning), /api/tasks
  api/biolab_api.py            /api/biolab (исследования, группы, снимки, экспорт)
  api/demo_api.py              /api/demo (каталог, подготовка, видимость, материалы, прокси демо-профиля)
  api/agro_api.py              /api/agro (паспорта полей, диагностика, наблюдения, планы, техника, 1С)
  api/intelligence_api.py      модели, онбординг, документы, шаблоны отчётов
  api/product_api.py           диагностика, бэкапы, организация, плагины, сравнение моделей
  api/studio_api.py            импорт папок, качество серии, карта/GeoJSON, terrain, подписи, датасеты
  api/swarm_api.py             изолированный API симуляции из research/ (не основной контур)

  core/
    intelligence.py            KARDON Intelligence: доказательные статусы, очередь, карточки полей, learning-аудит
    economics.py               экономика: измеренные данные, допущения, сценарии
    biolab.py                  цифровое фенотипирование, статистика, CSV
    tasks.py                   поручения по полям (SQLite)
    workspace.py               проекты, серии, кадры, проверки находок, задания импорта, аудит
    storage.py                 единая SQLite-база результатов анализов
    imaging.py                 префлайт изображений: WIC C++ + Pillow/NumPy fallback
    evidence.py                паспорт кадра, аудит, подпись отчётов Ed25519
    model_manager.py / model_registry.py  реестр, SHA-256, комплекты, загрузка
    onboarding.py / imagery.py / terrain.py / jobs.py / learning.py
    demo_experience.py           встроенный demo_pack, изолированный профиль/воркер, подготовка, сброс/удаление
  agro/                        планировщик, риски, диагностика листьев, БД полей/техники, 1С, PDF
  vision/                      классификаторы, детектор, растительность (ExG/VARI/GLI), качество, агрегация
  lab/                         детектор объектов YOLOS-tiny (совместимый режим)
  reports/                     PDF-отчёты: кадры, поля, экономика, период, BioLab; комплекты ZIP

native/                        C++/WIC DLL: dHash и метрики качества за один проход
desktop/                       Tauri 2 + Rust: окно, sidecar Python, установщик NSIS
static/                        собранный frontend, который отдаёт backend
```

Backend — один процесс FastAPI; интерфейс — статическая сборка, которую он же отдаёт. Отдельного сервера для UI и обязательной СУБД нет: данные лежат в SQLite и файлах в `data/` (каталог переопределяется `KARDON_DATA_DIR`, путь БД — `KARDON_RESULTS_DB`).

**KARDON Demo Experience (2.0.1)** — расширение существующей архитектуры без параллельного стека. Неизменяемый пакет `demo_pack/` (манифест `kardon.demo-pack/1`, 73 материала, SHA-256, лицензии) поставляется внутри sidecar. При первом открытии раздела «Демонстрации» основной backend запускает отдельный процесс того же `kardon-server`/`python -m kardon.api` с `KARDON_DATA_DIR=<данные>/demo-experience/profile`, `KARDON_RESULTS_DB=<...>/results.db` и `KARDON_DEMO_WORKER=1`; воркер получает `KARDON_DEMO_PARENT_PID` и завершается при исчезновении основного процесса. Подготовка (`prepare`) наполняет изолированную БД через обычный HTTP API воркера реальной диагностикой, съёмками, BioLab, OCR, экономикой и отчётом. Запросы интерфейса к демо-профилю идут через прокси `/api/demo/backend/...` (URL в JSON переписываются на прокси); материалы отдаются из `/api/demo/materials/{id}`. Сброс удаляет только `demo-experience` и повторяет подготовку; удаление очищает каталог; видимость хранится в настройке основного профиля. Реальные БД, поля, проекты, отчёты и настройки не затрагиваются. Frontend: `features/Demos.tsx` (галерея, режим презентации, встраивание существующих модулей через `DemoProfileBoundary`), `features/DemoStages.tsx` (реальные сценарии с запуском инференса), `features/DemoSettings.tsx`, `lib/demoApi.ts`.

## 3. Маршруты интерфейса

| Маршрут | Назначение |
|---|---|
| `/` | презентационный лендинг |
| `/workspace` | рабочее пространство 2.0; раздел, поле, проект, анализ и задачи передаются в query: `section`, `field`, `project`, `analysis`, `item`, `study`, `tab`, `import`, `new` |
| `/agro`, `/app`, `/documents`, `/console` | совместимые прежние страницы; ссылки на них вынесены в «Настройки → Расширенные» |

Внутренняя навигация рабочего пространства использует `history.pushState` и `popstate`, поэтому прямые ссылки на поле/съёмку/анализ восстановимы.

## 4. Путь данных: импорт → анализ → проверка → отчёт

```text
1. Поле
   POST /api/projects + POST /api/agro/fields {project_id}
   → projects (workspace) + agro_fields (agro/store)

2. Съёмка и импорт
   SurveyImport: выбор/создание поля → проверка файлов в браузере
   POST /api/projects/{id}/series {mode, location, source}
   POST /api/series/{id}/batch?background=1
   → files в data/uploads, series_items (pending), jobs/import_jobs
   → очередь jobs.py: mode=vegetation → analyze_image(vegetation_only=True);
     mode=objects → analyze_objects; иной режим → полный пайплайн огня/дыма
   → FrameAnalysis → SQLite analyses + data/thumbs, masks, annotated

3. Диагностика листа
   POST /api/agro/diagnose (multipart) → модель PlantVillage/PlantDoc (ONNX, CPU)
   → data/agro/images/<sha256>.jpg + agro_observations (pending, payload top-3)

4. KARDON Intelligence
   GET /api/intelligence/overview   сводка: поля, внимание, наблюдения, отчёты
   GET /api/intelligence/queue      единая очередь: agro_observations + непроверенные находки кадров
   GET /api/intelligence/fields/{id} карточка поля + доказательные статусы + история
   POST /api/intelligence/queue/{id}/action
        confirm/correct/reject/defer/needs_survey/comment
        → agro_review_history / finding_reviews / field_tasks / review_notes
   Демо-проекты и демо-поле исключены из рабочей очереди (include_demo=False).

5. Отчёт
   GET /api/intelligence/reports/field/{id}.pdf|.csv
   GET /api/intelligence/reports/economics/{id}.pdf|.csv
   GET /api/intelligence/reports/period.pdf|csv?date_from=&date_to=
   GET /api/biolab/studies/{id}/report.pdf|export.csv
   POST /api/reports (существующий подписанный отчёт по выбранным кадрам)
```

## 5. Хранение данных

Единая SQLite-база `data/results.db` (или `KARDON_RESULTS_DB`). Основные таблицы:

- `analyses`, `detections` — результаты анализа кадров (JSON payload + индексы).
- `projects`, `series`, `series_items`, `finding_reviews`, `review_history`, `import_jobs`, `audit_log` — рабочее пространство съёмок.
- `agro_fields` (включая `project_id`), `agro_observations` (включая `review_note`), `agro_review_history`, `agro_plans`, `agro_exchanges`, `agro_equipment`, `agro_measurements`, `agro_service`, `agro_settings`.
- `field_tasks` — поручения по полям (создаются вручную или из очереди).
- `review_notes` — комментарии к наблюдениям/находкам без смены решения.
- `biolab_studies`, `biolab_groups`, `biolab_observations` — исследования, группы, снимки и метрики.
- `app_settings` — настройки, в том числе допущения экономики (`economics.assumptions.v1`).

Файлы: `data/uploads` (исходники съёмок), `data/agro/images` (снимки диагностики), `data/biolab/<study>` (снимки BioLab), `data/masks`, `data/annotated`, `data/thumbs`, `data/reports`, `data/backups`, `data/keys` (Ed25519). Миграции выполняются при первом подключении к БД и не удаляют старые столбцы/записи. Секреты и веса в Git не входят.

## 6. Локальный ML и нативное ядро

- Инференс — `onnxruntime` на CPU; GPU/VRAM определяются для рекомендаций Model Manager и WebGL-сцен. Активная модель выбирается явно; автоматической подмены нет.
- Классификатор растений: PlantVillage / PlantDoc (ONNX, `models/agro/`). Метрики и ограничения — `docs/agro/MODEL_CARD.md`, `docs/ALGORITHMS.md`.
- Растительность в режиме «vegetation» — детерминированные RGB-индексы ExG/VARI/GLI (`kardon/vision/vegetation.py`), без модели огня/объектов; категория результата `vegetation`.
- Нативное ядро `native/kardon_metrics.cpp` (`kardon_analyze`): один проход WIC для dHash, яркости, контраста, резкости и долей тёмных/пересвеченных пикселей. Python использует DLL для JPEG/PNG/BMP/TIFF; WebP и отсутствие DLL — fallback Pillow/NumPy. DLL лежит в `native/bin/kardon_metrics.dll`.
- BioLab и экономика — NumPy/Pillow и чистый Python; новых тяжёлых зависимостей не добавлено.

## 7. Отчёты, подпись и проверяемость

- `kardon/reports/intelligence.py` — PDF (fpdf2, кириллица) и CSV по полю, экономике, периоду и BioLab. В отчёте по полю подтверждённые результаты отделены от предположений модели; экономика показывает измеренные данные и допущения раздельно; ограничения печатаются явно.
- Существующий `/api/reports` формирует PDF по выбранным кадрам, CSV/JSON/ZIP и подпись Ed25519 (`kardon/core/evidence.py`); проверка подписи доступна из интерфейса.
- Паспорт кадра (`/api/agro/observations/{id}`, `/api/intelligence/analysis/{id}`) содержит SHA-256, модель, версию, качество, альтернативы и историю проверок.

## 8. Ответственность слоёв

- API-маршруты валидируют вход, вызывают доменные модули и переводят ошибки в понятные HTTP-ответы; бизнес-логика в маршрутах не дублируется.
- `frontend/src/features/*` отвечают за экран и сценарий; общие примитивы — в `shared.tsx`; сетевые вызовы — в `workApi.ts`/`api.ts`.
- `core/intelligence.py` — композиционный слой над `workspace`, `agro.store`, `storage`, `imaging`, `tasks`, `economics`; он не дублирует инференс и хранение.
- Старые страницы (`/agro`, `/app`, `/documents`, `/console`) остаются совместимым контуром и не входят в основную навигацию 2.0.


## 9. Дополнения 2.0.0-rc.2

- **Калибровка уверенности**: `kardon/core/calibration.py` (Temperature Scaling,
  NLL, Brier, ECE, selective classification, словесные градации). Модель
  применяет температуру из `models/agro/<model>/calibration.json`; класс
  прогноза не меняется. Обучение калибровки — только на валидации, отчёт — на
  тесте (`ml/training/calibrate_plantdoc.py`).
- **Русские названия классов**: `kardon/agro/labels_ru.py` — 27 PlantDoc +
  38 PlantVillage; исходные идентификаторы классов в payload сохраняются.
- **Научная статистика BioLab**: в `kardon/core/biolab.py` добавлены
  доверительные интервалы среднего (t-критическое), критерий Манна–Уитни,
  поправка Холма внутри признака, объединение повторных снимков растения по
  метке `plant_label` в одну независимую единицу, версия измерения/статистики
  и история пересчёта (`POST /api/biolab/studies/{id}/reanalyze`).
- **Динамика поля**: `intelligence.field_timeline()` сопоставляет наблюдения и
  серии съёмок в режиме «Растительность» по датам, показывает изменения и
  предупреждает о несопоставимости условий; экспорт — CSV и раздел PDF.
- **Перенос проекта**: `kardon/core/project_export.py` — ZIP с `manifest.json`
  (SHA-256 файлов), `data.json` (строки таблиц) и файлами. Импорт аддитивный:
  существующие записи и файлы не перезаписываются, совпадения пропускаются и
  подсчитываются; проверка путей и контрольных сумм до записи.
- **Манифесты датасетов**: `kardon/core/datasets.py` — контрольные суммы,
  дайджест содержимого, поиск точных дубликатов и утечек train/test, история
  экспериментов (`ml/datasets/*.json`, `ml/experiments.json`).
- **Frontend**: `AnalyzerPage` и CSS прежних страниц вынесены в lazy-чанки;
  модель диагностики растений выбирается в «Настройки → Модели»; блок
  «Перенос проекта» — в «Настройки → Данные». Роуты `/agro`, `/app`,
  `/documents`, `/console` сохранены как расширенные инструменты.

## 10. Дополнения 2.0.0-rc.3

- **Единый интерфейс:** `/workspace` — единственная рабочая оболочка; `/agro` → «План работ»,
  `/app` → «Анализ → Кадр», `/documents` → «Отчёты → Документы и OCR», `/console` → «Обзор».
  Компоненты `AgroPage`, `AnalyzerPage`, `DocumentsPage`, `ConsolePage`, их CSS и
  вспомогательные сцены удалены. Полезные сценарии перенесены в `features/Plan.tsx`,
  `features/Documents.tsx`, `features/FrameAnalyzer.tsx`, `features/BatchAnalysis.tsx`.
- **Загрузка разделов:** `Fields`, `Surveys`, `Analysis`, `Tasks`, `BioLab`, `Reports`,
  `Plan`, `Settings` — lazy-чанки; `WorkspacePage` загружает только оболочку, обзор,
  палитру команд и метаданные.
- **KARDON Evidence:** `kardon/core/evidence_core.py` не заменяет существующий
  `kardon/core/evidence.py` (паспорта и Ed25519-подписи), а дополняет доказательные
  карточки: `assess_prediction`, `applicability`, `risk_coverage_summary`. API:
  `GET /api/intelligence/evidence/model/{model_id}`; оценка встроена в
  `evidence_for_observation` как поле `assessment`.
- **BioLab:** `biolab-stats-3` — статистика на уровне растений (средние по растению
  до групповых средних), 95% ДИ разности, g Хеджеса, дизайн в `conditions_json`,
  контроль калибровки, `GET /studies/{id}/protocol.json`, `PATCH /studies/{id}`.
- **ML:** `ml/datasets/plantdoc-clean.json` — производный групповой манифест;
  `plantdoc-mobilenetv3-clean` — полевая модель по умолчанию, `plantdoc-mobilenetv3-v2`
  остаётся исторической. Старые профили rc.2 без схемы выбора модели мигрируют на
  clean-модель один раз (`STATE_SCHEMA = 2` в `kardon/agro/models.py`).
- **Demo/отчётность:** экономика, отчёты и проектный экспорт не изменили формат;
  добавлены поля оценки в JSON ответа наблюдения, но старые ключи сохранены.


## 10. KARDON 2.0.0: самодостаточная поставка и визуальная аналитика

- **Полный комплект моделей:** источник истины — `models/release-manifest.json`
  (схема `kardon.model-pack/1`, 8 компонентов, 533,8 МБ, SHA-256 и лицензии).
  Сборщик/проверка: `tools/build_model_pack.py` (`--manifest`, `--stage`, `--verify`),
  код: `kardon/core/model_pack.py` (`REQUIRED_COMPONENTS`, `verify_pack`). В поставку
  входят полевая EfficientNet-B0 `plantdoc-efficientnet-b0-clean`, лабораторная
  `plantvillage-mobilenetv3`, wildfire RexNet, ViT fire/smoke, RetinaNet-рамки,
  YOLOS-tiny и OCR (PP-OCRv5 Cyrillic + RapidOCR). Веса не дублируются: sidecar
  получает один staging-каталог `models/`.
- **Первый запуск:** `kardon/core/onboarding.py::bundle_readiness` проверяет комплект
  моделей, OnnxRuntime, базу, каталоги данных и нативное ядро; `/api/setup/state`
  возвращает `mode="ready"` и `bundle.checks`, а `FirstRunSetup.tsx` показывает простой
  экран «KARDON готов к работе» (технические подробности — в раскрывающемся блоке и в
  «Настройках → Модели»). Мастер загрузки остаётся для сборочного/исходного режима без
  комплекта. Обзор комплекта: `GET /api/models/release`.
- **KARDON Charts:** `frontend/src/charts/core.tsx` — компактная система SVG-графиков
  (Line с 95% ДИ, GroupedBar, HBar, Waterfall, Heatmap, Distribution box/violin,
  Forest, Scatter, Reliability) с интерактивными подсказками, адаптивностью,
  экспортом SVG/PNG (светлая тема экспорта)/CSV; `plots3d.tsx` — 3D-поверхность
  экономической чувствительности и 3D-PCA на существующих `three`/`@react-three/fiber`
  (lazy, `frameloop="demand"`, освобождение геометрии/текстур при закрытии).
  Стили — `frontend/src/charts/charts.css`.
- **Экономика:** `kardon/core/economics.py::sensitivity` считает сетку тем же
  `_compute`, что и основной расчёт; API
  `GET /api/intelligence/economics/{field_id}/sensitivity?x=&y=&metric=&steps=`.
  В `EconomicsPanel.tsx`: водопад стоимости, структура затрат, ручной сценарий,
  план/факт, сценарии потерь, 2D/3D-чувствительность, сравнение полей.
- **BioLab:** `get_study` дополнительно отдаёт `unit_values` по признакам, `ci` по дням,
  `correlations` (Пирсон, n пар) и `pca` (2D/3D, explained variance, loadings);
  `GET /api/biolab/observations/{id}/overlay` рендерит реально вычисленные маски
  ExG/хлороз/некроз и контур для слайдера «оригинал/маска».
- **ML-аналитика:** `/api/agro/model` отдаёт `class_names`, `per_class`, `confusion`,
  а `calibration.json` — `reliability`, `risk_coverage`, `selective`, `band_accuracy`.
  В `Analysis.tsx` полный аналитический блок вынесен в отдельную секцию
  «Научная аналитика модели» (не перегружает рабочую карточку диагноза).
- **Отчёты:** `kardon/reports/intelligence.py` добавляет векторные графики в светлой
  теме PDF (структура стоимости, сценарии потерь, динамика BioLab) с осями, единицами
  и источником.
- **Демо:** `tools/seed_demo_rc3.py` создаёт отдельный демонстрационный профиль;
  на обзоре демо-материалы показываются первоочередной карточкой и не смешиваются с
  реальными полями.
