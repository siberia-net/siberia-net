# Changelog

Формат: Keep a Changelog. Версии проекта — смысловые, не semver-обещание.

## [0.1.0] — 2026-11-26

Первый bootstrap: инфраструктура памяти, MCP, документация и гражданский
прототип офлайн-анализа.

### Added

- Локальная память `memory/`: SQLite WAL, FTS5 (BM25, русский), sqlite-vec,
  Ollama `qwen3-embedding:0.6b` (1024), кеш эмбеддингов, деградация до FTS5.
- Гибридный поиск: BM25 + KNN + путь/символ, Reciprocal Rank Fusion, топ-5 с
  путями и диапазонами строк.
- Инкрементальная индексация по sha256, удаление чанков удалённых файлов,
  фильтр секретов (`.env`, токены, приватные ключи).
- Чанкинг: Python `ast` (классы, методы, функции), Markdown-заголовки,
  оконные чанки для остального.
- Курируемая память: статусы PROPOSED…SUPERSEDED, дедупликация, checkpoint'ы,
  правило «VERIFIED только с evidence».
- MCP-сервер (`memory/server.py`) на `mcp 2.3`: 8 инструментов, stdio,
  smoke-тест протокола.
- Проектная конфигурация `opencode.json`; `opencode mcp list` → connected.
- Прототип: классификатор wildfire PyroVision RexNet1.0x (Apache-2.0, ONNX CPU),
  индексная оценка растительности (ExG/VARI/GLI, сетка 3×3, качество кадра),
  хранение результатов, PDF-отчёт fpdf2 с кириллицей и ограничениями.
- Streamlit-UI: загрузка, вероятность модели, порог, история, PDF.
- Документация: `AGENTS.md`, `README.md`, `CHANGELOG.md`, 13 файлов в `docs/`.
- Скрипты: `setup.ps1`, `fetch_model.py`, `fetch_sample.py`, `make_samples.py`,
  `e2e_memory.py`, `mcp_smoke.py`.
- 19 тестов: память, чанкинг, индексатор, секреты, растительность, пайплайн, PDF.

### Changed

- Модель из брифа заменена: `vanrakshak-forest-yolov8n` отклонена после
  фактической проверки (огонь → `person`, AGPL в метаданных ONNX).
- ONNX Runtime вместо ultralytics в runtime-зависимостях.

### Verified

- `pytest`: 19 passed.
- Сквозной тест памяти: save → новый процесс → семантический поиск → read.
- MCP: initialize, tools/list, save→search, code search, checkpoint.
- Реальный fire-кадр: wildfire probability 0.9555; здоровый лес 0.0000.
- UI в браузере: загрузка кадра и результат 95.5%.
- PDF ~157 КБ с кириллицей и разделом ограничений.

### Known issues

- Bbox-детекция fire/smoke отсутствует (FR-07 BLOCKED).
- PyroVision не локализует очаг; на не-fire кадре VisDrone дала 0.6286.
- Автоматический checkpoint по compaction-hook не подключён (D-012).
- GitHub remote/PR не созданы (нет URL/доступа).
- Счётчики в UI обновляются со следующего взаимодействия.
