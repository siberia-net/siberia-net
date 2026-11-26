# Сеть Сибирь — вклад Султана Галеева

Персональный инженерный журнал моей части проекта. Читатель — сооснователь,
которому нужно быстро понять, что разработано, как это устроено и в каком
состоянии находится.

Разработка ведётся под моим руководством с использованием OpenCode и DeepSeek:
я ставлю задачи, принимаю архитектурные решения и проверяю результат; AI-агент
пишет код, документацию и тесты. Зона партнёра (`swarm/`, `security/`,
управление БПЛА) в этот репозиторий не входит и здесь не приписывается мне.

## Зона ответственности

- `vision/` — офлайн-анализ изображений: wildfire-классификатор, растительность,
  пайплайн результата.
- `ui/` — интерфейс оператора: обзор, анализ, архив, отчёты.
- `reports/` — PDF-отчётность.
- `schemas.py`, `storage.py` — контракт результата и его хранение.
- `memory/` — локальная память разработки (SQLite + FTS5 + векторы), MCP-сервер.
- `docs/`, `scripts/`, `tests/` — инженерная документация и воспроизводимость.
- Границы: только гражданский офлайн-анализ кадров. Нет управления БПЛА, роевой
  логики, телеметрии и трекинга людей/транспорта.

## Текущее состояние

- Версия: **0.2.0**.
- Ветка: `feat/bootstrap-memory-prototype`; remote не создан, push не выполнялся.
- Последний содержательный коммит: `c38f7f2`; коммит этого журнала — `git log -1`.
- Результаты: `data/results.db`, 5 уникальных анализов (1 wildfire, 4 clear).
- Тесты: **30 passed**.
- UI проверен в браузере на 1920×1080 и 1366×768; скриншоты в
  `docs/screenshots/`.
- PDF: 2 страницы, ~183 КБ, кириллица.
- Память: `.memory/siberia.db`, MCP-сервер `siberia` подключён к OpenCode.
- Ограничение: bbox-детекция fire/smoke **BLOCKED**; модель классифицирует весь
  кадр и не локализует очаг.

## Что реализовано

| Компонент | Что сделано | Статус |
|---|---|---|
| Память разработки | SQLite WAL, FTS5 BM25, sqlite-vec, Ollama `qwen3-embedding:0.6b` (1024), RRF, инкрементальная индексация, фильтр секретов, дедупликация, checkpoint'ы, статусы | VERIFIED |
| MCP | 8 инструментов, stdio, проектный `opencode.json`, `✓ siberia connected` | VERIFIED |
| Контракт результата | `FrameAnalysis`, `ModelInfo`, `Detection`, сериализация, `to_defect_report()` только при реальных координатах | VERIFIED |
| Хранение анализов | `payload_json` + индексируемые колонки, безопасная миграция legacy-строк | VERIFIED |
| Wildfire-модель | PyroVision RexNet1.0x (Apache-2.0, ONNX CPU), вероятность по кадру | VERIFIED, без локализации |
| Растительность | ExG/VARI/GLI, сетка 3×3, доля низкого тонуса, эвристика качества | VERIFIED |
| UI SIBERIA / NET | 4 раздела, собственная палитра, локальные IBM Plex, адаптивность 1920/1366 | VERIFIED |
| DEMO-карта | Esri + OSM, 5 маркеров, статусы, заряд, легенда | VERIFIED |
| Выбор области карты | прямоугольник Draw, парсер bounds | PARTIAL: drag не автоматизирован |
| Архив | поиск, фильтры, сортировка, детали, CSV | VERIFIED; скачивание CSV не проверено кликом |
| Отчёты | выбор записи, предпросмотр, PDF | VERIFIED |
| Дедупликация | повторный кадр с тем же порогом переиспользует результат | VERIFIED |
| Bbox fire/smoke | 4 ONNX-детектора проверены и отклонены | BLOCKED |
| GitHub remote / PR | нужен URL и доступ | BLOCKED |
| Автоматический checkpoint | compaction-hook отложен | PLANNED |

## Архитектура моей части

```text
Изображение
  │
  ▼
ui/sections/analysis.py  (загрузка, порог, запуск)
  │
  ▼
vision/pipeline.py
  ├─ vision/classifier.py   PyroVision ONNX → p(wildfire)
  ├─ vision/vegetation.py   ExG / VARI / GLI + quality
  ▼
schemas.FrameAnalysis       единый контракт результата
  │
  ├─ storage.py → data/results.db
  │     payload_json + category/confidence/status/model_id
  │
  ├─ reports/pdf.py → data/reports/<ID>.pdf
  │
  └─ ui/sections/{overview,archive,reports}.py
        карта DEMO, таблицы, фильтры, PDF

Параллельно:
memory/  ← MCP stdio ← OpenCode
  SQLite + FTS5 + sqlite-vec + Ollama, RRF, checkpoint'ы
```

Движение данных: UI не вызывает ONNX напрямую и не собирает PDF. Он передаёт
файл в `pipeline`, получает `FrameAnalysis`, сохраняет его через `storage`,
а отчёт строит `reports`. Это разделяет ML, хранение, бизнес-правила и
отображение.

Инварианты:

- классификация не выдаётся за детекцию: при `model.task="classification"`
  `localization="none"` и `detections=[]`;
- координаты не выдумываются: без `lat/lon` контракт `DefectReport` не
  создаётся;
- `payload_json` — источник истины для чтения, колонки — только для фильтров;
- повторный кадр с тем же порогом не создаёт новую запись.

## Используемые технологии

| Технология | Зачем используется |
|---|---|
| Python 3.14 + `uv` | среда и воспроизводимая установка зависимостей |
| SQLite + FTS5 | локальная память и полнотекстовый поиск с BM25 |
| sqlite-vec | векторный KNN без отдельного сервера |
| Ollama `qwen3-embedding:0.6b` | локальные эмбеддинги, 1024 измерения |
| MCP SDK 2.3 | интеграция памяти с OpenCode через stdio |
| ONNX Runtime | CPU-inference PyroVision без тяжёлого PyTorch |
| PyroVision RexNet1.0x | бинарная классификация wildfire (Apache-2.0) |
| Streamlit | быстрый локальный UI с нативной темой |
| Folium + streamlit-folium | карта, слои, маркеры, выбор области |
| fpdf2 | PDF A4 с кириллицей |
| IBM Plex Sans/Mono (OFL) | типографика интерфейса и PDF, локально |
| Git | история, ветки, воспроизводимость решений |

## Основные файлы

| Файл | За что отвечает |
|---|---|
| `AGENTS.md` | правила работы агента, границы, протокол отчётов, журнал вклада |
| `schemas.py` | контракт брифа и `FrameAnalysis` — единственная схема результата |
| `storage.py` | сохранение/чтение/фильтры анализов, миграция, дедупликация |
| `opencode.json` | MCP-сервер `siberia` только для проекта |
| `.streamlit/config.toml` | тема, палитра, локальные шрифты, static serving |
| `memory/db.py` | схема SQLite, FTS5-триггеры, vec0, метрики |
| `memory/embeddings.py` | Ollama `/api/embed`, нормализация, кеш, деградация |
| `memory/chunking.py` | Python `ast`, Markdown-заголовки, оконные чанки |
| `memory/indexer.py` | инкрементальная индексация, фильтр секретов |
| `memory/search.py` | BM25 + KNN + путь/символ, RRF |
| `memory/api.py` | save/read/status/checkpoint, защита VERIFIED |
| `memory/server.py` | MCP-сервер, 8 инструментов |
| `memory/cli.py` | те же операции из терминала |
| `vision/classifier.py` | PyroVision ONNX, препроцессинг, sigmoid, порог |
| `vision/vegetation.py` | индексы растительности и качество кадра |
| `vision/pipeline.py` | кадр → `FrameAnalysis` → storage |
| `vision/detector.py` | экспериментальный YOLO; pipeline его не использует |
| `vision/annotate.py` | рисование реальных bbox (на будущее) |
| `ui/app.py` | тема, шапка, навигация, роутинг разделов |
| `ui/theme.py` | палитра и точечная настройка нативных виджетов |
| `ui/components.py` | KPI, бейджи, карточка анализа, PDF/JSON |
| `ui/mapview.py` | Folium-карта, слои, DEMO-маркеры, Draw |
| `ui/demo.py` | пять синтетических состояний |
| `ui/sections/overview.py` | карта, DEMO-панель, KPI, последние результаты |
| `ui/sections/analysis.py` | загрузка, inference, сравнение, дедупликация |
| `ui/sections/archive.py` | фильтры, сортировка, CSV, просмотр записи |
| `ui/sections/reports.py` | предпросмотр и скачивание PDF |
| `ui/static/fonts/` | IBM Plex Sans/Mono + OFL |
| `reports/pdf.py` | PDF в идентичности SIBERIA / NET |
| `scripts/fetch_model.py` | загрузка PyroVision ONNX |
| `scripts/fetch_sample.py` | один Apache-2.0 validation-кадр |
| `scripts/make_samples.py` | синтетические фикстуры |
| `scripts/seed_memory.py` | воспроизводимое наполнение памяти |
| `scripts/e2e_memory.py` | сквозной тест памяти через перезапуск |
| `scripts/mcp_smoke.py` | проверка MCP-протокола |
| `scripts/setup.ps1` | установка и первичная проверка |
| `tests/` | 30 тестов: память, индексатор, схема, storage, карта, pipeline |
| `docs/` | концепция, требования, архитектура, ADR, research, handoff |
| `docs/screenshots/` | реальные скриншоты UI и PDF |

## История разработки

### Итерация 01 — фундамент проекта

**Дата:** 2026-11-26.
**Коммиты:** `1d85f7d` (scaffold, `.gitignore`), `2698656` (память, RAG, MCP,
прототип, документация, 50 файлов, +5923 строки), `08872c1` (статусы проверок,
seed-скрипт).

**Что добавлено:**

- исследование OpenCode v2.3.0, Ollama, 5 готовых memory-MCP и модели из брифа;
- память: SQLite + FTS5 + sqlite-vec + Ollama, RRF, инкрементальная индексация,
  дедупликация, статусы, checkpoint'ы, фильтр секретов;
- MCP-сервер на 8 инструментов, подключённый только к проекту;
- прототип: загрузка кадра, wildfire-вероятность, растительность, SQLite,
  PDF, Streamlit;
- документация: `AGENTS.md`, `README.md`, `CHANGELOG.md`, 13 файлов в `docs/`;
- скрипты воспроизведения и 19 тестов.

**Технологии:** Python 3.14, uv, SQLite/FTS5, sqlite-vec, Ollama
`qwen3-embedding:0.6b`, MCP 2.3, ONNX Runtime, PyroVision, Streamlit, fpdf2.

**Инженерные решения:** D-001 (свой MCP вместо готового), D-003 (эмбеддинги
Ollama 1024), D-004 (только fire/smoke), D-006 (`ast` вместо Tree-sitter),
D-007 (ONNX вместо ultralytics), D-013 (модель брифа считать AGPL).

**Найденные проблемы:** рекомендованная брифом YOLO-модель на реальном
fire-кадре выдаёт `person 0.838` и `fire ≈ 1.8e-7`; в метаданных ONNX —
AGPL-3.0 при заявленной Apache-2.0. Модель отклонена, выбрана PyroVision
RexNet1.0x (Apache-2.0).

**Проверки:** 19 тестов; e2e памяти через перезапуск; MCP smoke; UI в браузере
(95.5% wildfire); PDF ~157 КБ; анализ 76 мс, поиск 45 мс.

### Итерация 02 — развитие продукта

**Дата:** 2026-11-26.
**Коммиты:** `f76829b` (typed `FrameAnalysis`, storage-миграция, PDF),
`972e6ea` (UI SIBERIA / NET, карта, архив, отчёты), `ab72dc3` (research,
скриншоты, документация), `c38f7f2` (синхронизация handoff). Итого 54 файла,
+2697/−729 строк.

**Что добавлено:**

- единый `FrameAnalysis` вместо словарей; `ModelInfo`, `Detection`;
- `payload_json` + индексируемые колонки, безопасная миграция legacy-строк;
- дизайн-система SIBERIA / NET и четыре раздела;
- DEMO-карта Esri/OSM с 5 маркерами и статусами;
- архив с поиском, фильтрами, сортировкой, CSV и деталями;
- отчёты с предпросмотром и PDF;
- дедупликация повторного анализа по sha256 + порогу;
- локальные IBM Plex Sans/Mono (OFL);
- 10 новых тестов (всего 30), скриншоты 1920/1366 и PDF;
- постоянный протокол инженерных отчётов в `AGENTS.md` §12.

**Изменения архитектуры:** `report.py` заменён пакетом `reports/`; `ui/app.py`
разделён на `theme/components/mapview/sections`; `ui/pages` переименован в
`ui/sections`, чтобы Streamlit не включал автоматическую multipage-навигацию;
pipeline больше не вызывает bbox-адаптер.

**Новые технологии:** Streamlit `theme.fontFaces`, Folium +
streamlit-folium, локальные OFL-шрифты, `payload_json` как слой чтения.

**Исправленные ошибки:**

- `storage.py` писал архив в `E:\Projects\data\results.db` вне проекта —
  исправлено на `E:\Projects\siberia-net\data\results.db`, БД перенесена;
- legacy-строки не попадали в статистику — добавлен backfill в `payload_json`;
- `ui/pages/` включал лишний сайдбар — переименовано в `ui/sections/`;
- CSS-оверрайд ломал иконки Material — шрифт исключён из правила;
- повторный анализ создавал дубли — добавлена дедупликация;
- счётчики обновлялись со второго взаимодействия — `st.rerun()`.

**Проверки:** 30 тестов; браузер 1920×1080 и 1366×768; реальный fire 95.5%;
PDF 183 КБ / 2 страницы; повторный запуск без дубля; 5 уникальных анализов;
MCP search находит решения итерации.

**Ограничение:** проверены 4 ONNX-детектора fire/smoke — у всех AGPL-3.0 в
метаданных и/или непригодное качество. Локализация очага остаётся BLOCKED;
рамки не имитируются.

## Как запустить

```powershell
cd E:\Projects\siberia-net

uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

ollama pull qwen3-embedding:0.6b
.venv\Scripts\python.exe scripts\fetch_model.py

.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

.venv\Scripts\streamlit.exe run ui\app.py
```

Проверки:

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
```

MCP проверяется через `opencode mcp list` (должно быть `✓ siberia connected`).

## Что осталось

1. **Bbox-детекция fire/smoke — BLOCKED.** Нужна модель с разрешительной
   лицензией и корректной разметкой либо собственный валидированный набор.
2. **Валидация классификатора.** 30+ размеченных кадров fire/smoke/clear,
   precision/recall при порогах 0.3/0.5/0.7, фиксация порога.
3. **Юридическое решение по AGPL/Ultralytics** до любого распространения.
4. **Remote GitHub и PR-процесс** — нужен URL и доступ; push не выполнялся.
5. **E2E-проверка выбора области карты** drag-событием.
6. **Проверка фактического скачивания CSV/PDF/JSON** в браузере.
7. **Автоматический checkpoint** через compaction-hook OpenCode.
8. **Демо-видео и презентация** по брифу — после стабилизации модели.
9. **Условия использования картографических тайлов** для продакшена.

Новые итерации добавляются в конец этого раздела; сводные разделы выше
обновляются, история не удаляется.
