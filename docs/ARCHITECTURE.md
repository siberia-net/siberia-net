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
│  ui/app.py (Streamlit)                                                          │
│      │                                                                          │
│      ▼                                                                          │
│  vision/pipeline.py ──► vision/classifier.py (PyroVision ONNX, Apache-2.0)       │
│      │                └► vision/vegetation.py (ExG/VARI/GLI)                     │
│      │                └► vision/detector.py (эксперим. bbox, отключён)           │
│      │                └► vision/annotate.py                                     │
│      ▼                                                                          │
│  storage.py → data/results.db     report.py → PDF (fpdf2, Arial)                 │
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
      → optional vision.detector (bbox, только при SIBERIA_ENABLE_BBOX=1)
      → storage.save (data/results.db)
      → report.build_report (PDF, Arial/TTF, кириллица)
```

- Классификатор опционален: при отсутствии весов пайплайн продолжает работу,
  результат помечается `model_available=false`, причина попадает в warnings.
- Bbox-адаптер отключён по умолчанию: рекомендованная брифом модель проверена и
  признана непригодной (`docs/RESEARCH.md` §5).
- Все кадры получают список ограничений; отчёт всегда содержит дисклеймер.
- Координаты `lat/lon` — необязательные, вводятся вручную для отчёта.

## 5. Безопасность и приватность

- Нет сетевых вызовов, кроме `127.0.0.1:11434` (Ollama) и разовой загрузки
  весов с Hugging Face по явной команде.
- Секреты не индексируются; `.env`, `auth.json`, ключи исключены и из Git.
- SQLite-память и результаты — в `.gitignore` (`*.db`, `.memory/`, `data/`).
- Память не читает другие проекты: путь БД и корень индексации фиксированы.
- MCP не имеет инструментов записи файлов или shell — только память и поиск.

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
