# Архитектура

## 1. Обзор

```
┌──────────────────────────── E:\Projects\siberia-net ────────────────────────────┐
│                                                                                 │
│  OpenCode (агент)                                                               │
│      │  MCP stdio                                                                │
│      ▼                                                                           │
│  memory/server.py  ──►  memory/api.py  ──►  SQLite .memory/siberia.db           │
│      │                     │                 ├─ entries + FTS5 (BM25)            │
│      │                     │                 ├─ entries_vec (sqlite-vec)         │
│      │                     │                 ├─ code_chunks + FTS5 + vec         │
│      │                     │                 ├─ checkpoints                     │
│      │                     │                 └─ embedding_cache                  │
│      │                     ▼                                                     │
│      │              Ollama 127.0.0.1:11434 /api/embed (qwen3-embedding:0.6b)     │
│      │                                                                          │
│      └──► memory/indexer.py ──► chunking.py (AST / headings / windows)           │
│                                                                                 │
│  ui/app.py (Streamlit) + ui/sections/{overview,analysis,archive,reports}       │
│      │  theme.py · components.py · mapview.py · demo.py                          │
│      ▼                                                                          │
│  vision/pipeline.py ──► vision/classifier.py (PyroVision ONNX, Apache-2.0)       │
│      │                └► vision/vegetation.py (ExG/VARI/GLI)                     │
│      │                └► schemas.FrameAnalysis                                   │
│      ▼                                                                          │
│  storage.py → data/results.db (payload_json + индексы)                           │
│  reports/pdf.py → data/reports/<ID>.pdf (fpdf2, Arial + Consolas)                │
│                                                                                 │
│  docs/*.md + Git  = источник истины                                             │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Компоненты памяти

| Файл | Ответственность |
|---|---|
| `memory/config.py` | пути, модель эмбеддингов, статусы, разрешённые расширения, skip-листы |
| `memory/db.py` | схема SQLite, FTS5-триггеры, vec-таблицы, метрики |
| `memory/embeddings.py` | Ollama `/api/embed`, нормализация L2, кеш по хешу, деградация |
| `memory/chunking.py` | Python `ast`, Markdown-заголовки, оконные чанки |
| `memory/indexer.py` | инкрементальная индексация, фильтр секретов, удаление пропавших файлов |
| `memory/search.py` | FTS5 + KNN + путь/символ, RRF |
| `memory/api.py` | save/read/status/checkpoint, защита VERIFIED, дедупликация |
| `memory/server.py` | MCP-сервер (stdio), 8 инструментов |
| `memory/cli.py` | те же операции из терминала |

### Схема данных

- `entries` — курируемые факты: `kind`, `title`, `body`, `status`, `author`,
  `tags`, `source_path`, `source_lines`, `git_commit`, `content_hash`,
  `embedding_model`, timestamps, `meta` JSON.
- `entries_fts` — внешняя FTS5-таблица (`unicode61`, prefix 2–4), триггеры
  синхронизации.
- `entries_vec` — `vec0(embedding float[1024])`, rowid = rowid записи.
- `code_files` — путь, размер, mtime, sha256, язык, число чанков.
- `code_chunks` — путь, символ, тип, строки, текст, хеш, язык, модель эмбеддинга.
- `code_chunks_fts`, `code_chunks_vec` — поиск по коду.
- `checkpoints` — цель, сделанное, файлы, решения, проверка, проблемы, шаг.
- `embedding_cache` — (hash, model) → вектор; экономит повторные вызовы Ollama.

### Индексация

1. Обход разрешённых расширений; skip-листы (`.git`, `.venv`, `data`, `models`, …).
2. Файл с тем же sha256 → пропуск (инкрементальность).
3. Чанкинг:
   - Markdown — по заголовкам с иерархией `H1 > H2 > H3`, длинные секции делятся
     по пустым строкам;
   - Python — `ast`: модульная шапка, классы (шапка + методы), функции,
     длинные функции режутся на части;
   - JSON/YAML/TOML ≤ 6000 символов — целиком, иначе окна;
   - остальное — окна 110 строк с перекрытием 15 и попыткой определить символ.
4. Фильтр секретов: имена файлов (`.env`, `auth.json`, ключи) и regex
   (`sk-…`, `ghp_…`, `AKIA…`, `BEGIN PRIVATE KEY`, `password=…`).
5. Вставка чанков, эмбеддинг батчами по 16, запись в `vec0`.
6. Удаление чанков файлов, которых больше нет.
7. Если Ollama недоступен — чанки сохраняются без векторов, FTS5 работает;
   при следующем запуске векторы досчитываются (до 200 за прогон).

### Гибридный поиск

Четыре канала:

1. FTS5 `bm25` по памяти (вес title 8, body 1, tags 3);
2. FTS5 `bm25` по коду (path 4, symbol 6, text 1);
3. `LIKE` по пути и символу;
4. KNN `sqlite-vec` по нормализованным эмбеддингам (L2-порядок = косинус).

Объединение — Reciprocal Rank Fusion, `k = 60`, сумма `1/(k+rank)`.
По умолчанию 5 результатов; каждый содержит путь и диапазон строк.
Если Ollama недоступен, ответ помечается `degraded=true`, `mode="fts"`.

## 3. MCP

- Сервер: `memory/server.py`, транспорт stdio, `mcp>=2.3` (`MCPServer`).
- Подключение — только в проектом `opencode.json`, глобальная конфигурация не
  меняется.
- Инструменты: `project_memory_search`, `project_memory_read`,
  `project_memory_save`, `project_memory_status`, `project_memory_checkpoint`,
  `project_memory_reindex`, `project_code_search`,
  `project_memory_update_status`.
- Имя в OpenCode: `siberia_project_memory_search` и т.д. (префикс сервера).
- `timeout.startup = 20000`, `catalog = 20000`.
- Переменная `SIBERIA_MEMORY_DB` задаёт БД; рабочая БД — `.memory/siberia.db`.

## 4. Прототип анализа

```
upload → data/uploads/<name>_<sha12>.<ext>
      → vision.pipeline.load_frame (EXIF transpose, RGB)
      → vision.classifier.WildfireClassifier (PyroVision RexNet1.0x, 256×384,
        sigmoid → wildfire probability; без локализации)
      → vision.vegetation.analyze_vegetation (ExG/VARI/GLI + 3×3 + качество)
      → schemas.FrameAnalysis (строгая схема результата)
      → storage.save (payload_json + индексируемые колонки)
      → reports.pdf.build_report (PDF A4, Arial + Consolas, кириллица)
```

- Классификатор опционален: при отсутствии весов пайплайн продолжает работу,
  `status="partial"`, `category="unavailable"`, причина попадает в warnings.
- Bbox-адаптер `vision/detector.py` не вызывается из pipeline: проверенные
  детекторы отклонены (`docs/RESEARCH.md` §9), локализация — BLOCKED.
- `FrameAnalysis` — единственный контракт: pipeline возвращает его, storage
  хранит целиком в `payload_json`, UI и PDF не собирают произвольные словари.
- Координаты `lat/lon` — необязательные; без них `to_defect_report()` возвращает
  `None`, а в PDF координаты не печатаются.

### 4.1. Интерфейс

- `ui/app.py` — тема, шапка, навигация, роутинг четырёх разделов.
- `ui/sections/overview.py` — карта, DEMO-состояния, KPI, последние результаты.
- `ui/sections/analysis.py` — загрузка, inference, сравнение, PDF/JSON, дедуп.
- `ui/sections/archive.py` — SQL-фильтры, сортировка, CSV, просмотр записи.
- `ui/sections/reports.py` — выбор записи, предпросмотр, скачивание PDF.
- `ui/theme.py` — палитра и точечные CSS-правила; `ui/components.py` — общие
  элементы; `ui/mapview.py` — Folium; `ui/demo.py` — пять DEMO-маркеров.
- Шрифты IBM Plex Sans/Mono лежат в `ui/static/fonts/` (OFL) и подключены через
  `[[theme.fontFaces]]` — без внешнего CDN.
- Сайдбар отключён; разделы переключаются `st.segmented_control`.
  `ui/sections/` назван так намеренно: каталог `ui/pages/` Streamlit превращает
  в автоматическую multipage-навигацию.

### 4.2. Хранение результатов

`data/results.db`, таблица `analyses`:

- `payload_json` — полный `FrameAnalysis` (источник истины для чтения);
- индексируемые колонки `category`, `confidence`, `status`, `model_id`,
  `model_task`, `localization`, `origin`, `image_sha256`, `created_at` —
  только для фильтров и таблиц;
- legacy-колонки bootstrap-схемы сохраняются для безопасной миграции;
- `detections` — отдельная таблица на будущее (bbox), сейчас пустая;
- миграция добавляет недостающие колонки и один раз переносит старые строки в
  `payload_json`, не удаляя данные.

Повторный анализ того же кадра не создаёт новую запись:
`storage.find_by_sha()` возвращает существующий `FrameAnalysis`, если совпадают
image sha256, `model_id`, fingerprint весов (SHA-256 ONNX) и порог. Для
multi-model конфигурации дополнительно используется `analysis_key` — SHA-256
(baseline + fire/smoke модель + fingerprint весов + пороги), сохранённый в
`meta`. Записи без ключа/ fingerprint намеренно не переиспользуются.

### 4.3. Multi-model ML

```
models/registry.json
   │  binary classifiers + 4-class fire/smoke (ViT), SHA-256
   ▼
vision/model_registry.py
   ├─► vision/classifier.py          PyroVision wildfire (baseline)
   └─► vision/fire_smoke.py          ViT 4-class: none/fire/smoke/both
   vision/fire_detector.py  ──► RetinaNet (D-Fire) — рамки fire/smoke
   vision/segmentation.py   ──► DPT-Large ADE20K — маска растительности
                 │
   vision/quality.py        ──► качество кадра
   vision/uncertainty.py    ──► entropy + margin + quality + disagreement
   vision/vegetation.py     ──► ExG/VARI/GLI
                 │
                 ▼
vision/aggregation.py ──► FrameAnalysis
                 categories: fire / smoke / fire_and_smoke / clear / uncertain
                 components: classification + fire_smoke + decision + …
                 │
                 ├─ storage.py (payload_json, analysis_key)
                 ├─ reports/pdf.py
                 └─ ui/sections/*
```

- baseline выбирается по `model_id`; 4-class fire/smoke — отдельный компонент.
- Веса проверяются по SHA-256; fingerprint попадает в `ModelInfo`/`components`.
- Категория `uncertain`, если confidence < 0.50, margin < 0.10 или модели
  расходятся. Ни один компонент не отбрасывает кадр.
- `status=complete/partial` отделён от категории; `unavailable` означает
  отсутствие результата модели, `uncertain` — недостаточную уверенность.
- `analysis_key` включает обе модели и пороги; смена любой модели даёт новый
  анализ.

### 4.4. Detection Lab / «Объекты»

`lab/` — отдельное приложение `streamlit run lab/app.py`, а также раздел
**«Объекты»** в главном меню (встроенный режим, без записи в БД):
YOLOS-tiny/small (Apache-2.0, COCO), реальные bbox для person/car/truck/bus/
motorcycle/bicycle. Не использует `storage.py`, `FrameAnalysis`, `DefectReport`,
карту и память.

### 4.5. Калибровка и идентичность анализа

`FireSmokeClassifier` применяет temperature scaling T=1.7 (fit на D-Fire
validation, оценка на test-шарде): ECE 0.395→0.224, NLL 1.79→1.34, accuracy не
меняется. `analysis_config_key` включает версию логики, baseline/fire-smoke
модели, SHA-256 весов, пороги, T и JSON препроцессинга; старые записи без ключа
не переиспользуются.

### 4.6. Runtime и GPU fallback

`vision/runtime.py` при наличии `onnxruntime-gpu` вызывает `ort.preload_dlls()`
и подхватывает CUDA/cuDNN из pip-пакетов `nvidia-*` без ручной правки PATH.
Провайдеры: `CUDAExecutionProvider` → `CPUExecutionProvider`;
`SIBERIA_DEVICE=cpu` принудительно отключает GPU. `runtime_label(session)` пишет
фактический провайдер. CPU и GPU-сборки onnxruntime не ставятся в одно
окружение: `.venv` и `.venv-gpu` создаются раздельно.

### 4.7. Интерфейс

Четыре раздела: Обзор, Анализ, Объекты, Архив. Отчёты встроены в результат и
архив. Технические поля (ID, SHA-256, fingerprint, компоненты) — только в
сворачиваемом «Технические сведения». Человеческое заключение и признаки
показываются первыми.
- `vision/evaluation.py` и `scripts/benchmark_models.py` дают воспроизводимый
  smoke benchmark на двух наборах; результаты — `benchmarks/results/`.
- Все модели в реестре имеют статус `VERIFIED_RUNTIME`; ни одна не
  `VALIDATED` для аэроснимков (см. RESEARCH §10).

### 4.8. Детектор огня и дыма (учебный)

`models/fire_smoke_retinanet.onnx` — RetinaNet-ResNet50-FPN (torchvision,
BSD-3-Clause), обученный на D-Fire (CC0). Пайплайн запускает его отдельно от
классификатора и сохраняет `FrameAnalysis.detections` (реальные bbox),
`annotation_path` (кадр с рамками) и `components.localization` (статус, число
рамок, метрики). Классификатор по-прежнему оценивает кадр целиком; рамки не
меняют категорию и не считаются подтверждением пожара.

FasterRCNN-MobileNetV3 обучался как альтернатива, но его ONNX-экспорт в этом
окружении некорректен (Reshape в roi_heads); модель оставлена как негативный
эксперимент, а не продуктовая.

### 4.9. Семантическая сегментация растительности

`vision/segmentation.py` — DPT-Large, ADE20K (Apache-2.0), ONNX. Считает
попиксельную маску tree/grass/plant/flower/palm и долю кадра; маска сохраняется
в `data/masks/*-semantic.jpg`. Это не NDVI и не агрономический диагноз. Модель
опциональна: без файла продукт использует RGB-индексы.

## 5. Безопасность и приватность

- Нет сетевых вызовов, кроме `127.0.0.1:11434` (Ollama) и разовой загрузки
  весов с Hugging Face по явной команде.
- Секреты не индексируются; `.env`, `auth.json`, ключи исключены и из Git.
- SQLite-память и результаты — в `.gitignore` (`*.db`, `.memory/`, `data/`).
- Память не читает другие проекты: путь БД и корень индексации фиксированы.
- MCP не имеет инструментов записи файлов или shell — только память и поиск.

## 6. Окружение

- Windows 11, Python 3.14.7, venv через `uv`.
- Ollama: `qwen3-embedding:0.6b`, 1024 измерения, endpoint `/api/embed`.
- ONNX Runtime CPU; модель `models/pyro_rexnet1_0x.onnx` (вне Git).
- Замеры: анализ кадра 76 мс, гибридный поиск 45 мс, модель 25 мс/кадр.
- Streamlit для UI; fpdf2 для PDF; sqlite-vec для векторов.
- Запуск MCP: `.venv\Scripts\python.exe -m memory.server` (cwd = корень проекта).
