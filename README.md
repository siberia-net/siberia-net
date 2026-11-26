# Сеть Сибирь — гражданский офлайн-анализ изображений

Локальный прототип для гражданского анализа экологических и сельскохозяйственных
изображений: вероятность wildfire, индексная оценка растительности, PDF-отчёт.
Плюс постоянная память проекта (SQLite + FTS5 + sqlite-vec + Ollama) и
MCP-сервер для OpenCode.

> **Границы.** Только офлайн-анализ кадров. Нет управления БПЛА, роевой логики,
> телеметрии и трекинга людей/транспорта. Исходная концепция диспетчера дронов
> зафиксирована в `docs/CONCEPT.md` как бриф и **не реализована**.

## Статус

| Блок | Состояние |
|---|---|
| Документация (13 файлов + AGENTS/README/CHANGELOG) | готово |
| Память SQLite + FTS5 + векторы + Ollama | работает, проверено |
| Гибридный поиск (BM25 + KNN + путь/символ, RRF) | работает |
| MCP-сервер в OpenCode | `✓ siberia connected` |
| Инкрементальная индексация, дедупликация, checkpoints | работает |
| Прототип: загрузка → анализ → PDF | работает, проверено в браузере |
| UI SIBERIA / NET: Обзор, Анализ, Архив, Отчёты | работает, 1920/1366 |
| DEMO-карта: 5 маркеров, статусы, выбор области | работает |
| ML-модель wildfire (PyroVision, Apache-2.0) | работает; **без локализации** |
| Model Registry: 7 ONNX-классификаторов | работает, SHA-256 проверка |
| Benchmark OpenFire + аэро | 73 + 60 изображений, JSON/MD |
| Uncertainty / Quality / Components | работает, эвристика |
| Детектор fire/smoke из брифа | **отклонён** (непригоден, AGPL) |
| Детекторы bbox (4 кандидата) | **отклонены**; локализация BLOCKED |
| Git-репозиторий | локальный, feature-ветка |

## Быстрый старт

```powershell
cd E:\Projects\siberia-net

# 1. окружение и зависимости
uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# 2. модель эмбеддингов (если ещё нет)
ollama pull qwen3-embedding:0.6b

# 3. ONNX-классификаторы wildfire (Apache-2.0, вне Git; --all = 7 моделей)
.venv\Scripts\python.exe scripts\fetch_model.py --all

# 4. память и индекс
.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

# 5. UI
.venv\Scripts\streamlit.exe run ui\app.py
```

Или одной командой: `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`.

## Что умеет прототип

1. **Обзор:** DEMO-карта Сибири (Esri/OSM), 5 синтетических маркеров со
   статусами, панель состояний и заряда, KPI, последние результаты.
2. **Анализ:** drag-and-drop загрузка, выбор модели из реестра, порог,
   wildfire-вероятность, неопределённость, компоненты качества/растительности,
   сравнение «оригинал | результат», PDF/JSON, сохранение в архив.
3. **Архив:** поиск, фильтры по категории/статусу, сортировка, CSV, просмотр
   записи, скачивание.
4. **Отчёты:** выбор записи, предпросмотр, PDF в идентичности SIBERIA / NET.

Чего нет: локализации очага (bbox), разделения огня и дыма, видео, управления
техникой, реальной телеметрии. Состояния на карте — только DEMO.

## Скриншоты

| 1920×1080 | 1366×768 |
|---|---|
| ![Обзор](docs/screenshots/01-overview-1920.png) | ![Обзор 1366](docs/screenshots/05-overview-1366.png) |
| ![Анализ](docs/screenshots/02-analysis-1920.png) | ![Анализ 1366](docs/screenshots/06-analysis-1366.png) |
| ![Архив](docs/screenshots/03-archive-1920.png) | ![Архив 1366](docs/screenshots/07-archive-1366.png) |
| ![Отчёты](docs/screenshots/04-reports-1920.png) | |

PDF: [страница 1](docs/screenshots/08-report-page1.png) ·
[страница 2](docs/screenshots/09-report-page2.png).

## Память проекта

Markdown и Git — источник истины. SQLite — поисковый индекс и рабочая память.

```powershell
.venv\Scripts\python.exe -m memory.cli status
.venv\Scripts\python.exe -m memory.cli search "гибридный поиск RRF"
.venv\Scripts\python.exe -m memory.cli save --kind decision --title "..." --body "..." --status APPROVED
.venv\Scripts\python.exe -m memory.cli checkpoint --goal "..." --work-done "..." --next "..."
```

База: `.memory/siberia.db` (вне Git). Модель эмбеддингов: `qwen3-embedding:0.6b`,
1024 измерения. При недоступной Ollama поиск деградирует до FTS5 и помечает
ответ `degraded=true`.

### MCP

Проектная конфигурация — `opencode.json`, сервер `siberia`:

```jsonc
{
  "mcp": {
    "servers": {
      "siberia": {
        "type": "local",
        "command": ["E:\\Projects\\siberia-net\\.venv\\Scripts\\python.exe", "-m", "memory.server"],
        "cwd": "E:\\Projects\\siberia-net",
        "environment": { "SIBERIA_MEMORY_DB": "E:\\Projects\\siberia-net\\.memory\\siberia.db" }
      }
    }
  }
}
```

Инструменты: `project_memory_search`, `project_memory_read`,
`project_memory_save`, `project_memory_status`, `project_memory_checkpoint`,
`project_memory_reindex`, `project_code_search`,
`project_memory_update_status`.

Проверка: `opencode mcp list` и `python scripts\mcp_smoke.py`.

## Структура

```
AGENTS.md  README.md  CHANGELOG.md  opencode.json  schemas.py
docs/                 CONCEPT, VISION, REQUIREMENTS, ARCHITECTURE, ROADMAP,
                      DECISIONS, RESEARCH, COMPETITORS, BACKLOG, SESSION_LOG,
                      HANDOFF, TEAM, screenshots/
memory/               config, db, embeddings, chunking, indexer, search, api,
                      server (MCP), cli
vision/               classifier, model_registry, quality, uncertainty,
                      aggregation, vegetation, evaluation, annotate,
                      detector (экспериментальный YOLO, отключён), pipeline
models/               registry.json, README.md, model_cards/ (7 карточек)
benchmarks/           README, манифесты, results/ (JSON + Markdown)
ui/                   app, theme, components, mapview, demo,
                      sections/{overview,analysis,archive,reports},
                      static/fonts (IBM Plex, OFL), static/favicon.svg
storage.py            FrameAnalysis → data/results.db (payload_json + индексы)
reports/pdf.py        PDF SIBERIA / NET (fpdf2, Arial + Consolas)
scripts/              setup, fetch_model, prepare_benchmark, prepare_benchmark_aerial,
                      benchmark_models, seed_memory, e2e_memory, mcp_smoke
tests/                40 тестов
```

## Проверки

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
.venv\Scripts\python.exe scripts\benchmark_models.py
```

Фактические результаты:

- `pytest`: **40 passed**;
- сквозной тест памяти: сохранение → новый процесс → семантический поиск →
  факт найден;
- MCP: initialize, 8 инструментов, save → search, code search, checkpoint;
- реальный fire-кадр baseline: вероятность **0.9555**, uncertainty **0.209 (low)**;
- benchmark: OpenFire 73 изображения, аэро 60; результаты в `benchmarks/results/`;
- повторный анализ того же кадра/модели/порога переиспользует результат;
- PDF: 2 страницы, версия/fingerprint, неопределённость, ограничения;
- UI: 1920×1080 и 1366×768, скриншоты в `docs/screenshots/`.

## Модели и лицензии

- **PyroVision RexNet1.0x** (baseline, `pyronear/rexnet1_0x`), Apache-2.0, ONNX,
  CPU. Бинарная классификация wildfire, без локализации.
- **6 альтернатив в реестре**: RexNet1.3x/1.5x, MobileNetV3-Small/Large,
  ResNet-18/34. Все Apache-2.0, SHA-256 проверяется.
- **Benchmark**: OpenFire validation (73) и аэро VanRakshak/VisDrone (60).
  RexNet1.5x лидирует на OpenFire (F1 0.923), но на аэро падает до 0.304;
  baseline на аэро 0.481. Baseline сохранён, ни одна модель не `VALIDATED`
  для аэро — classification является слабым сигналом.
- **Bbox fire/smoke** (4 кандидата) — AGPL и/или непригодное качество;
  локализация **BLOCKED**, рамки не имитируются.
- **vanrakshak-forest-yolov8n** (из брифа) — **не используется**.
- `ultralytics` установлен только для research и не входит в `requirements.txt`.
- Веса (`models/*.onnx`) и данные (`data/`) в Git не попадают.

## Приватность

- Никаких облачных API; единственный сетевой вызов — локальная Ollama.
- Секреты, `.env`, ключи не индексируются и исключены из Git.
- Память не читает другие проекты.

## Документация

- `docs/CONCEPT.md` — что было в брифе;
- `docs/VISION.md` — границы и этика;
- `docs/REQUIREMENTS.md` — требования и статусы;
- `docs/ARCHITECTURE.md` — как устроено;
- `docs/DECISIONS.md` — ADR;
- `docs/RESEARCH.md` — проверки, лицензии, отклонённая модель;
- `docs/ROADMAP.md`, `docs/BACKLOG.md` — планы;
- `docs/HANDOFF.md` — текущее состояние и следующий шаг;
- `README_SULTAN.md` — персональный журнал вклада Султана (зона `vision/`,
  `ui/`, `reports/`, память разработки, документация).

## Следующий шаг

Независимый аэро-набор 150+ изображений и калибровка вероятностей. Пока
классификация — слабый сигнал (domain shift), FR-07 (bbox fire/smoke) — BLOCKED.
