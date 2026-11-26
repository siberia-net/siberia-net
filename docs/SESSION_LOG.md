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
