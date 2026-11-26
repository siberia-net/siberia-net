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
| ML-модель wildfire (PyroVision, Apache-2.0) | работает; **без локализации** |
| Детектор fire/smoke из брифа | **отклонён** (непригоден, AGPL) |
| Git-репозиторий | локальный, feature-ветка |

## Быстрый старт

```powershell
cd E:\Projects\siberia-net

# 1. окружение и зависимости
uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# 2. модель эмбеддингов (если ещё нет)
ollama pull qwen3-embedding:0.6b

# 3. ONNX-классификатор wildfire (Apache-2.0, ~14 МБ, вне Git)
.venv\Scripts\python.exe scripts\fetch_model.py

# 4. память и индекс
.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

# 5. UI
.venv\Scripts\streamlit.exe run ui\app.py
```

Или одной командой: `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`.

## Что умеет прототип

1. Загрузить одно или несколько изображений (jpg/png/webp/bmp/tif).
2. Получить ML-вероятность wildfire по всему кадру (порог настраивается).
3. Получить индексную оценку растительности: ExG, VARI, GLI, сетка 3×3,
   доля низкого тонуса, эвристика качества кадра.
4. Увидеть ограничения модели и предупреждения.
5. Сохранить результат в `data/results.db` и скачать PDF-отчёт.
6. Открыть историю анализов.

Чего нет: локализации очага (bbox), разделения огня и дыма, видео, карты,
управления техникой.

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
                      HANDOFF, TEAM
memory/               config, db, embeddings, chunking, indexer, search, api,
                      server (MCP), cli
vision/               classifier (PyroVision ONNX), vegetation, annotate,
                      detector (экспериментальный YOLO, отключён), pipeline
ui/app.py             Streamlit-экран
storage.py            результаты анализов (data/results.db)
report.py             PDF (fpdf2, Arial)
scripts/              setup, fetch_model, fetch_sample, make_samples,
                      e2e_memory, mcp_smoke
tests/                19 тестов
```

## Проверки

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
```

Фактические результаты bootstrap:

- `19 passed`;
- сквозной тест памяти: сохранение → новый процесс → семантический поиск →
  факт найден;
- MCP: initialize, 8 инструментов, save → search, code search, checkpoint;
- реальный fire-кадр: вероятность **0.9555**, здоровый лес — 0.0000;
- PDF: ~157 КБ, кириллица, ограничения и модель;
- UI: загрузка и анализ подтверждены в браузере (скриншот в SESSION_LOG).

## Модели и лицензии

- **PyroVision RexNet1.0x** (`pyronear/rexnet1_0x`), Apache-2.0, ONNX, CPU,
  ~25 мс/кадр. Бинарная классификация wildfire, без локализации.
- **vanrakshak-forest-yolov8n** (из брифа) — **не используется**: проверка
  показала, что огонь детектируется как `person`, а метаданные ONNX содержат
  AGPL-3.0 при заявленной Apache-2.0. См. `docs/RESEARCH.md` §5.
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
- `docs/HANDOFF.md` — текущее состояние и следующий шаг.

## Следующий шаг

Валидация классификатора на размеченном наборе (30+ кадров) и решение по
лицензии/замене детектора. Пока FR-07 (bbox-детекция fire/smoke) — BLOCKED.
