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

- Версия: **0.3.0**.
- Ветка: `feat/bootstrap-memory-prototype`; remote не создан, push не выполнялся.
- Последние коммиты итерации 03: `24550a5` (ML) и `facfa97` (benchmark);
  коммит этого журнала — `git log -1`.
- Тесты: **40 passed**.
- ML: `models/registry.json`, 7 ONNX-классификаторов PyroVision (Apache-2.0),
  default — **RexNet1.0x**. Веса проверяются по SHA-256 и не коммитятся.
- Benchmark: OpenFire validation (73) и аэро VanRakshak/VisDrone (60).
- UI проверен в браузере на 1920×1080 и 1366×768; скриншоты в
  `docs/screenshots/`.
- PDF: 2 страницы, версия/fingerprint модели, неопределённость, компоненты.
- Память: `.memory/siberia.db`, MCP-сервер `siberia` подключён к OpenCode.
- Ключевое ограничение: на аэроснимках все модели близки к случайному уровню
  (domain shift); baseline сохранён, ни одна модель не `VALIDATED` для аэро.
  Bbox-детекция fire/smoke **BLOCKED**.

## Что реализовано

| Компонент | Что сделано | Статус |
|---|---|---|
| Память разработки | SQLite WAL, FTS5 BM25, sqlite-vec, Ollama `qwen3-embedding:0.6b` (1024), RRF, инкрементальная индексация, фильтр секретов, дедупликация, checkpoint'ы, статусы | VERIFIED |
| MCP | 8 инструментов, stdio, проектный `opencode.json`, `✓ siberia connected` | VERIFIED |
| Контракт результата | `FrameAnalysis`, `ModelInfo`, `Detection`, сериализация, `to_defect_report()` только при реальных координатах | VERIFIED |
| Хранение анализов | `payload_json` + индексируемые колонки, безопасная миграция legacy-строк | VERIFIED |
| Wildfire-модель | PyroVision RexNet1.0x (Apache-2.0, ONNX CPU), вероятность по кадру | VERIFIED_RUNTIME, не VALIDATED для аэро |
| Model Registry | 7 ONNX-моделей, SHA-256 весов, лицензии, происхождение, статусы, карточки | VERIFIED |
| Качество / неопределённость | sharpness/contrast/exposure; энтропия + margin + качество, `calibrated=false` | VERIFIED |
| Агрегация компонентов | Quality/Classification/Vegetation/Uncertainty → `FrameAnalysis.components` | VERIFIED |
| Benchmark | OpenFire 73 и аэро 60; accuracy/P/R/F1/CM/FPR/Brier/ECE/latency/RAM | VERIFIED (smoke) |
| Растительность | ExG/VARI/GLI, сетка 3×3, доля низкого тонуса | VERIFIED |
| UI SIBERIA / NET | 4 раздела, собственная палитра, локальные IBM Plex, адаптивность 1920/1366 | VERIFIED |
| DEMO-карта | Esri + OSM, 5 маркеров, статусы, заряд, легенда | VERIFIED |
| Выбор области карты | прямоугольник Draw, парсер bounds | PARTIAL: drag не автоматизирован |
| Архив | поиск, фильтры, сортировка, детали, CSV | VERIFIED; скачивание CSV не проверено кликом |
| Отчёты | выбор записи, предпросмотр, PDF | VERIFIED |
| Дедупликация | image sha256 + model_id + fingerprint весов + порог | VERIFIED |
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

Multi-model слой:

```text
models/registry.json (7 моделей, SHA-256, лицензии)
        │
        ▼
vision/model_registry.py ──► vision/classifier.py
        │                       │
        │                       ├─ quality.py      (качество кадра)
        │                       ├─ uncertainty.py  (энтропия + margin + качество)
        │                       └─ vegetation.py   (ExG/VARI/GLI)
        ▼
vision/aggregation.py ──► FrameAnalysis
        │                   components, uncertainty, model fingerprint
        ├─ storage.py       (payload_json, dedupe по модели/весам/порогу)
        ├─ reports/pdf.py
        └─ ui/sections/*
```

Компоненты не каскадируются: классификатор не отбрасывает кадр, а даёт
вероятность; качество и растительность считаются всегда. Benchmark живёт
отдельно: `vision/evaluation.py` + `scripts/benchmark_models.py`, результаты —
`benchmarks/results/`.

## Используемые технологии

| Технология | Зачем используется |
|---|---|
| Python 3.14 + `uv` | среда и воспроизводимая установка зависимостей |
| SQLite + FTS5 | локальная память и полнотекстовый поиск с BM25 |
| sqlite-vec | векторный KNN без отдельного сервера |
| Ollama `qwen3-embedding:0.6b` | локальные эмбеддинги, 1024 измерения |
| MCP SDK 2.3 | интеграция памяти с OpenCode через stdio |
| ONNX Runtime | CPU-inference PyroVision без тяжёлого PyTorch |
| PyroVision RexNet1.0x | baseline бинарной классификации wildfire (Apache-2.0) |
| Model Registry (JSON) | версии, SHA-256 весов, лицензии и статусы моделей |
| ONNX Runtime + SHA-256 | проверка весов перед inference, кеш сессий |
| Brier / ECE | оценка калибровки вероятностей в benchmark |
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
| `vision/classifier.py` | выбор модели из реестра, ONNX, sigmoid, fingerprint |
| `vision/model_registry.py` | реестр, SHA-256 весов, доступные модели, benchmark-поля |
| `vision/quality.py` | качество кадра: резкость, контраст, экспозиция |
| `vision/uncertainty.py` | эвристика неопределённости (энтропия + margin + качество) |
| `vision/aggregation.py` | сборка компонентов в `FrameAnalysis` |
| `vision/evaluation.py` | метрики, ECE, latency, RAM для benchmark |
| `vision/vegetation.py` | индексы растительности и качество кадра |
| `vision/pipeline.py` | кадр → выбранная модель → компоненты → storage |
| `vision/detector.py` | экспериментальный YOLO; pipeline его не использует |
| `vision/annotate.py` | рисование реальных bbox (на будущее) |
| `models/registry.json` | 7 моделей: лицензии, SHA-256, статусы, benchmark |
| `models/model_cards/` | карточки моделей с ограничениями и метриками |
| `benchmarks/` | манифесты, README, JSON/Markdown результаты |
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
| `scripts/fetch_model.py` | загрузка default/--model/--all с SHA-256 |
| `scripts/prepare_benchmark.py` | OpenFire validation smoke-выборка |
| `scripts/prepare_benchmark_aerial.py` | аэро smoke-выборка (fire + VisDrone) |
| `scripts/benchmark_models.py` | сравнение моделей, summary/registry |
| `scripts/fetch_sample.py` | один Apache-2.0 validation-кадр |
| `scripts/make_samples.py` | синтетические фикстуры |
| `scripts/seed_memory.py` | воспроизводимое наполнение памяти |
| `scripts/e2e_memory.py` | сквозной тест памяти через перезапуск |
| `scripts/mcp_smoke.py` | проверка MCP-протокола |
| `scripts/setup.ps1` | установка и первичная проверка |
| `tests/` | 40 тестов: память, индексатор, схема, storage, карта, pipeline, registry, uncertainty, evaluation |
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

### Итерация 03 — Multi-Model ML Architecture

**Дата:** 2026-11-26.
**Коммиты:** `24550a5` (реестр, multi-model pipeline, uncertainty, dedupe),
`facfa97` (два benchmark, 7 моделей, baseline selection); коммит этого журнала —
`git log -1`.

**Исследование.**

- `pyronear/pyro-vision` архивирован 2024-04-12; `pyronear/vision-rd` активен
  (2026-11-24), но готовых новых ONNX-классификаторов не даёт.
- 7 моделей PyroVision (ONNX, Apache-2.0): RexNet 1.0x/1.3x/1.5x,
  MobileNetV3-Small/Large, ResNet-18/34. Веса проверяются по SHA-256.
- OpenFire: 7143 train / 792 validation, веб-происхождение, бинарная метка.
- Два smoke-набора: OpenFire validation (73: 33 fire / 40 no-fire) и аэро
  VanRakshak + VisDrone negatives (60: 30/30).

**Что реализовано.**

- `models/registry.json` + 7 карточек: лицензии, версии, SHA-256, input,
  preprocessing, ограничения, статусы, benchmark.
- `vision/model_registry.py`: проверка весов, доступные модели, обновление
  benchmark-полей.
- `vision/classifier.py`: выбор модели по `model_id`, fingerprint весов,
  кеширование сессий, latency в результате.
- `vision/quality.py`, `uncertainty.py`, `aggregation.py`: независимые
  компоненты и `FrameAnalysis.components`/`uncertainty`.
- Dedupe: image sha256 + model_id + fingerprint весов + threshold; старые
  записи без fingerprint не переиспользуются.
- UI: выбор модели, версия/fingerprint, неопределённость, таблица компонентов.
- PDF: версия/fingerprint, неопределённость, статусы компонентов.
- Benchmark: `vision/evaluation.py`, подготовка двух наборов, JSON/Markdown
  отчёты, accuracy/P/R/F1/CM/FPR/Brier/ECE/latency/RAM.
- 10 новых тестов (всего 40).

**Результаты экспериментов.**

| Датасет | Лидер | F1 | Baseline RexNet1.0x |
|---|---|---:|---:|
| OpenFire validation (73) | RexNet1.5x | 0.923 | 0.844 |
| Аэро (60) | RexNet1.3x | 0.500 | 0.481 |

На аэро **все модели близки к случайному уровню**: RexNet1.5x — 0.304,
baseline — 0.481. Это domain shift: прирост на OpenFire не переносится на
аэроснимки. Baseline **сохранён**, ни одна модель не `VALIDATED` для аэро.
Классификация трактуется как слабый сигнал, требуется ручная проверка.

**Исправленные ошибки.**

- Первый выбор по OpenFire заменил baseline на RexNet1.5x; аэро-benchmark
  показал деградацию — выбор пересмотрен.
- UI падал на `ModelInfo.architecture`; поле добавлено, тест и повторный запуск
  прошли.
- Первая подготовка датасета шла последовательно и зависала на мёртвых URL;
  переписана на параллельную загрузку с таймаутом 8 с.

**Проверки.**

- `pytest`: **40 passed**.
- Runtime всех 7 моделей, SHA-256 совпадает с реестром.
- Реальный fire-кадр baseline: 0.9555, uncertainty 0.209 (low).
- UI: выбор модели, dedupe, компоненты; PDF с новыми полями.
- Benchmark JSON/Markdown для двух наборов.

**Ограничения.**

- Оба набора — smoke, не промышленная валидация; аэро-набор не независимый.
- Нет калибровки вероятностей на независимом test-сплите.
- Bbox fire/smoke — BLOCKED; огонь и дым не разделяются.
- Лицензии исходных изображений аэро-набора неоднозначны.

**Следующий шаг.** Независимый аэро-набор 150+ изображений и калибровка (ECE)
на test-сплите; менять default-модель только при подтверждённом приросте.

## Как запустить

```powershell
cd E:\Projects\siberia-net

uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

ollama pull qwen3-embedding:0.6b
.venv\Scripts\python.exe scripts\fetch_model.py --all

.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

.venv\Scripts\streamlit.exe run ui\app.py
```

Проверки и benchmark:

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
.venv\Scripts\python.exe scripts\benchmark_models.py
```

MCP проверяется через `opencode mcp list` (должно быть `✓ siberia connected`).

## Что осталось

1. **Независимая валидация на аэро — BLOCKED.** Нужен набор 150+ изображений
   с легальным происхождением и test-сплит; текущие 60 изображений — smoke.
2. **Калибровка вероятностей.** ECE на независимом наборе; сейчас
   неопределённость — эвристика, не калибровка.
3. **Bbox-детекция fire/smoke — BLOCKED.** Нужна модель с разрешительной
   лицензией и корректной разметкой либо собственный датасет.
4. **Юридическое решение по AGPL/Ultralytics** до любого распространения.
5. **Remote GitHub и PR-процесс** — нужен URL и доступ; push не выполнялся.
6. **E2E-проверка выбора области карты** drag-событием.
7. **Проверка фактического скачивания CSV/PDF/JSON** в браузере.
8. **Автоматический checkpoint** через compaction-hook OpenCode.
9. **Демо-видео и презентация** по брифу — после стабилизации модели.
10. **Условия использования картографических тайлов** для продакшена.

Новые итерации добавляются в конец этого раздела; сводные разделы выше
обновляются, история не удаляется.
