# Журнал сессий

Одна запись на существенный этап. Детали проверок — здесь; текущее состояние —
в `HANDOFF.md`.

## 2026-11-26 — Bootstrap проекта и памяти

**Цель.** Создать локальный репозиторий, документацию, постоянную память,
гибридный RAG, MCP и начальный гражданский прототип; провести сквозной тест.

**Среда.** Windows 11, OpenCode v2.3.0, Python 3.14.7, Ollama с
`qwen3-embedding:0.6b`, sqlite-vec 0.1.9, ONNX Runtime 1.32, Streamlit 1.67.
Каталог `E:\Projects\siberia-net`.

**Сделано.**

1. Изучен бриф (4 стр.) и документация OpenCode/Ollama; проверены 5 готовых
   решений памяти (все MIT) — ни одно не покрывает набор, реализован свой сервер.
2. Создана память: FTS5 + vec0 + Ollama, RRF, инкрементальность, дедупликация,
   статусы, checkpoint'ы, фильтр секретов.
3. Создан MCP-сервер (8 инструментов), подключён в `opencode.json`; OpenCode
   показывает `✓ siberia connected`; инструменты вызваны агентом.
4. Создан прототип: загрузка, классификатор wildfire, растительность, SQLite,
   PDF, Streamlit.
5. Проверена модель из брифа — отклонена; выбрана PyroVision (Apache-2.0).
6. Созданы 13 документов, AGENTS.md, README, CHANGELOG, тесты, скрипты.

**Проверки (фактические).**

- `pytest`: **19 passed** (память, чанкинг, индексатор, секреты, растительность,
  пайплайн, PDF).
- `scripts/e2e_memory.py`: сохранение в процессе A → процесс B → семантический
  поиск по перефразировке → факт найден; checkpoint не дублируется. PASS.
- `scripts/mcp_smoke.py`: initialize, 8 tools, save→search, reindex, code search,
  checkpoint. PASS.
- `opencode mcp list`: `✓ siberia connected`.
- Code Mode: `project_memory_status/save/search` вернули данные.
- Реальный fire-кадр `fire_image_100_2_0.jpg`: PyroVision **0.9555**; здоровый
  лес 0.0000; VisDrone (не-fire) 0.6286 — ложное срабатывание зафиксировано.
- Модель из брифа: `best.onnx` и `best.pt` дают `person` на огне (0.838),
  `fire` ≈ 1.8e-7; на VisDrone совпал 1 бокс из 78. Отклонена.
- UI: Streamlit HTTP 200, страница отрендерена, загрузка кадра и результат
  «95.5% wildfire» подтверждены скриншотом.
- PDF: ~157 КБ, кириллица, модель, вероятность, ограничения.
- Производительность: полный анализ кадра **76 мс**, гибридный поиск **45 мс**
  (4 канала), инференс модели ~25 мс.
- Индекс: 50 файлов, **342 чанка**, 0 без эмбеддингов; память: **14 записей**
  (8 APPROVED, 5 VERIFIED, 1 BLOCKED), checkpoint №1.
- Git: `main` → `1d85f7d` (scaffold), feature-ветка → `2698656` (bootstrap).

**Решения.** D-001…D-014 (см. `docs/DECISIONS.md`). Ключевые: свой MCP вместо
готового; `ast` вместо Tree-sitter; ONNX вместо ultralytics; только fire/smoke;
без карты и управления; модель брифа отклонена; PyroVision Apache-2.0.

**Проблемы.**

- Bbox-детекция fire/smoke не работает: нет пригодной модели (FR-07 BLOCKED).
- PyroVision не локализует очаг и даёт ложное срабатывание на VisDrone.
- GitHub remote/PR отсутствуют (нет URL/доступа).
- Автоматический compaction-hook не подключён (D-012).
- Счётчики UI обновляются со следующего взаимодействия (косметика).

**Артефакты.** `.memory/siberia.db`, `data/results.db`, `data/reports/*.pdf`,
`models/pyro_rexnet1_0x.onnx` (вне Git).

## 2026-11-26 — Итерация 02: CV-модуль и профессиональный UI

**Цель.** Законченный демонстрационный модуль: CV, структурированный результат,
визуализация, 4 раздела, карта, архив, PDF, проверка 1920/1366.

**Исследование моделей.** Проверены 4 ONNX-детектора fire/smoke. Все содержат
AGPL-3.0 в метаданных (карточки заявляют MIT/CC-BY); качество: 0 детекций или
невалидные боксы. Локализация остаётся BLOCKED, классификатор PyroVision
сохранён (RESEARCH §9, D-015).

**Сделано.**

1. `FrameAnalysis` + `ModelInfo` + `Detection`: единый контракт, сериализация,
   миграция старой БД, `to_defect_report()` только при известных координатах.
2. `storage.py`: `payload_json`, индексы, backfill legacy, `find_by_sha`.
3. UI SIBERIA / NET: тема, IBM Plex локально, 4 раздела, карта Folium,
   DEMO-состояния, архив, отчёты, дедупликация, PDF/JSON.
4. PDF: новая идентичность, 5 разделов, 2 страницы, кириллица.
5. Screenshots 1920/1366 и PDF в `docs/screenshots/`.
6. AGENTS.md §12: постоянный протокол инженерных отчётов.

**Проверки.**

- `pytest`: **30 passed** (schema, storage, migration, pipeline, map, memory).
- Браузер: 1920×1080 и 1366×768; горизонтального переполнения нет.
- Реальный fire-кадр: 95.5%, карточка результата, PDF/JSON, архив.
- Повторный запуск: «использован существующий результат», новой записи нет.
- PDF: 183 КБ, 2 страницы; текст и значения растительности присутствуют.

**Найденные и исправленные дефекты.**

- `storage.ROOT` указывал на `E:\Projects` → архив писался вне проекта.
  Исправлено, БД перенесена в `data/results.db`.
- Legacy-строки не попадали в статистику → добавлен backfill в `payload_json`.
- Streamlit делал multipage из `ui/pages/` → переименовано в `ui/sections/`.
- Шрифтовой CSS ломал иконки Material → исключён из оверрайда.
- Повторный анализ создавал дубли → дедупликация по sha+порог.
- Счётчики не обновлялись → `st.rerun()` и свежие запросы.

**Проблемы.** Bbox BLOCKED; drag-выбор области не автоматизирован; CSV-скачивание
не проверено; AGPL-риск детекторов.

**Артефакты.** `docs/screenshots/*.png`, `data/reports/*.pdf`, `data/results.db`
(5 уникальных анализов).

## 2026-11-26 — Итерация 03: multi-model ML и benchmark

**Цель.** Модульная ML-система: реестр моделей, независимые компоненты,
воспроизводимое сравнение, обоснованный выбор без подмены baseline.

**Исследование.** `pyronear/pyro-vision` архивирован 2024-04-12; `vision-rd`
активен. Взяты 7 ONNX-классификаторов PyroVision (Apache-2.0) с проверкой
SHA-256. OpenFire: 7143 train / 792 validation, веб-происхождение. Собраны два
smoke-набора: OpenFire validation (73: 33/40) и аэро VanRakshak+VisDrone (60: 30/30).

**Сделано.**

1. `models/registry.json`, 7 карточек, `vision/model_registry.py` с hash-check.
2. `vision/classifier.py` — выбор модели по model_id, fingerprint в результате.
3. `vision/quality.py`, `uncertainty.py`, `aggregation.py`; `FrameAnalysis`
   получил `uncertainty`/`components`, `ModelInfo` — fingerprint/architecture.
4. Dedupe: image+model+fingerprint+threshold; старые записи не переиспользуются.
5. UI: выбор модели, неопределённость, компоненты; PDF — версия/fingerprint.
6. Benchmark: `vision/evaluation.py`, два подготовочных скрипта, отчёты JSON/MD.
7. 10 новых тестов (всего 40).

**Результаты (реальные).**

- OpenFire: RexNet1.5x F1 0.923 / Acc 0.931; baseline 0.844 / 0.863.
- Аэро: RexNet1.5x F1 0.304; baseline 0.481; лучший RexNet1.3x 0.500 — всё
  близко к случайному уровню.
- Domain shift подтверждён; baseline **сохранён**. Ни одна модель не VALIDATED.
- Реальный fire-кадр baseline: 0.9555, uncertainty 0.209 (low).

**Ошибки/ограничения.**

- Первый прогон benchmark выбрал RexNet1.5x по OpenFire; проверка на аэро
  показала деградацию → выбор пересмотрен, baseline возвращён.
- Один UI-запуск упал из-за отсутствующего `ModelInfo.architecture`; поле
  добавлено, тесты и повторный запуск прошли.
- Аэро-набор не является независимым тестом; лицензии исходных изображений
  неоднозначны; bbox по-прежнему BLOCKED.

**Проверки.** 40 тестов; runtime 7 моделей; benchmark 73+60 изображений;
UI 1920×1080; PDF 2 страницы; dedupe с моделью/порогом.

**Артефакты.** `benchmarks/results/*`, `models/registry.json`,
`models/model_cards/*`, `models/README.md`.
