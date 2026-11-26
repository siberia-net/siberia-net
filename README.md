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
| Model Registry: 8 ONNX-моделей | работает, SHA-256 проверка |
| 4-class fire/smoke (ViT ONNX) | работает: none/fire/smoke/both, `uncertain` |
| Калибровка ViT | temperature scaling T=1.7; ECE 0.395→0.224 |
| Benchmark OpenFire + аэро + D-Fire + multi-label | 73 + 60 + 80 + 80 |
| Detection Lab (COCO, отдельно) | YOLOS-tiny/small, реальные bbox |
| Раздел «Обнаружение объектов» | в главном меню, изолирован от БД/карты |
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

# 3b. optional: 4-class fire/smoke ViT (нужны requirements-benchmark.txt)
uv pip install --python .venv\Scripts\python.exe -r requirements-benchmark.txt
.venv\Scripts\python.exe scripts\export_fire_smoke.py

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
2. **Анализ:** drag-and-drop загрузка, выбор baseline-модели, 4-class огонь/дым,
   порог, wildfire-вероятность, вероятности fire/smoke/both, неопределённость,
   компоненты, сравнение «оригинал | результат», PDF/JSON, архив.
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

Fire/smoke и Detection Lab:
[анализ](docs/screenshots/10-fire-smoke-1920.png) ·
[лаборатория](docs/screenshots/11-detection-lab-1920.png) ·
[PDF](docs/screenshots/12-pdf-fire-smoke.png) ·
[раздел объектов 1920](docs/screenshots/13-objects-1920.png) ·
[1366](docs/screenshots/14-objects-1366.png).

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

## Detection Lab

Доступен отдельным приложением `streamlit run lab/app.py` и как раздел
**«Обнаружение объектов»** в главном меню.

- YOLOS-tiny/small (Apache-2.0, COCO), категории person/car/truck/bus/
  motorcycle/bicycle.
- Реальные bbox, confidence, координаты, оригинал/аннотация, latency и RAM.
- Не связано с DefectReport, БД, картой, трекингом и управлением БПЛА.
- Зависимости: `requirements-lab.txt` (transformers/torch), не нужны продукту.

## Структура

```
AGENTS.md  README.md  CHANGELOG.md  opencode.json  schemas.py
docs/                 CONCEPT, VISION, REQUIREMENTS, ARCHITECTURE, ROADMAP,
                      DECISIONS, RESEARCH, COMPETITORS, BACKLOG, SESSION_LOG,
                      HANDOFF, TEAM, screenshots/
memory/               config, db, embeddings, chunking, indexer, search, api,
                      server (MCP), cli
vision/               classifier, fire_smoke, model_registry, quality,
                      uncertainty, aggregation, vegetation, evaluation,
                      annotate, detector (эксперим. YOLO, отключён), pipeline
models/               registry.json, README.md, model_cards/ (8 карточек)
benchmarks/           README, манифесты, results/ (JSON + Markdown)
lab/                  отдельное Detection Lab: detector.py, app.py, README
ui/                   app, theme, components, mapview, demo,
                      sections/{overview,analysis,archive,reports},
                      static/fonts (IBM Plex, OFL), static/favicon.svg
storage.py            FrameAnalysis → data/results.db (payload_json + индексы)
reports/pdf.py        PDF SIBERIA / NET (fpdf2, Arial + Consolas)
scripts/              setup, fetch_model, prepare_benchmark*, benchmark_models,
                      benchmark_fire_smoke, seed_memory, e2e_memory, mcp_smoke
tests/                44 теста
```

## Проверки

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
.venv\Scripts\python.exe scripts\benchmark_models.py
```

Фактические результаты:

- `pytest`: **44 passed**;
- сквозной тест памяти: сохранение → новый процесс → семантический поиск →
  факт найден;
- MCP: initialize, 8 инструментов, save → search, code search, checkpoint;
- реальный fire-кадр baseline: вероятность **0.9555**, uncertainty **0.209 (low)**;
- benchmark: OpenFire 73, аэро 60, D-Fire 4-class 80; результаты в `benchmarks/results/`;
- 4-class ViT: D-Fire binary F1 0.931, macro F1 0.673; реальный fire — `uncertain`;
- калибровка ViT: ECE 0.395→0.224, accuracy 0.475 без изменений;
- multi-label MobileNetV3: fire F1 0.842, но smoke FPR 0.775 → отклонён;
- Grounding DINO: fire AP50 0.159, smoke 0.673, FP 5/5 → bbox BLOCKED;
- Detection Lab: реальные COCO bbox, YOLOS-tiny ~260 мс;
- повторный анализ того же кадра/модели/порога переиспользует результат;
- PDF: 2 страницы, версия/fingerprint, неопределённость, ограничения;
- UI: 1920×1080 и 1366×768, скриншоты в `docs/screenshots/`.

## Модели и лицензии

- **PyroVision RexNet1.0x** (baseline, `pyronear/rexnet1_0x`), Apache-2.0, ONNX,
  CPU. Бинарная классификация wildfire, без локализации.
- **ViT 4-class fire/smoke** (`shawnmichael/vit-base-fire-smoke-detection-v6`),
  Apache-2.0, ONNX: none/fire/smoke/fire_and_smoke. D-Fire binary F1 0.931,
  macro F1 0.673; temperature scaling T=1.7 (ECE 0.395→0.224).
- **6 альтернатив в реестре**: RexNet1.3x/1.5x, MobileNetV3-Small/Large,
  ResNet-18/34. Все Apache-2.0, SHA-256 проверяется.
- **Benchmark**: OpenFire 73, аэро 60, D-Fire 4-class 80. Baseline сохранён;
  ни одна модель не `VALIDATED` для промышленного применения.
- **Bbox fire/smoke** — разрешительного детектора нет; **BLOCKED**, рамки не
  имитируются. D-Fire разметка доступна для будущего обучения.
- **Detection Lab** — отдельные YOLOS COCO-модели, не детектируют огонь.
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

Независимый 4-class набор с легальным происхождением (fire-only/smoke-only/both/
none) и калибровка ECE на test; отдельно — fire-only recall. Bbox fire/smoke
остаётся BLOCKED до появления permissive-детектора.
