# HANDOFF — текущее состояние

Обновлено: 2026-11-26. Этот файл описывает «сейчас», история — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: локальный репозиторий, ветка `feat/bootstrap-memory-prototype`.
- Последний содержательный коммит: `2698656`; актуальный HEAD — `git log -1`.
- Remote: **нет** (ждём URL/доступ от владельца). Push не выполнялся.
- MCP: `siberia` подключён (`opencode mcp list` → connected).
- Память: `.memory/siberia.db`, 14 записей, 342 чанка, checkpoint №1,
  `qwen3-embedding:0.6b`, 1024 dim.
- UI: `streamlit run ui\app.py` (проверено в браузере).
- Модель: `models/pyro_rexnet1_0x.onnx` (Apache-2.0, вне Git).
- Замеры: анализ 76 мс, поиск 45 мс.

## Что работает

- гибридный поиск (FTS5 + векторы + путь/символ, RRF);
- инкрементальная индексация и удаление устаревших чанков;
- дедупликация записей и checkpoint'ов, статусы, VERIFIED только с evidence;
- MCP: 8 инструментов, save→search→code search;
- прототип: загрузка → wildfire-вероятность → растительность → PDF;
- 19 тестов, e2e памяти, MCP smoke, UI-сценарий.

## Проверено

- `pytest` — 19 passed;
- `scripts/e2e_memory.py` — PASS;
- `scripts/mcp_smoke.py` — PASS;
- реальный fire-кадр — 0.9555; здоровый лес — 0.0000;
- PDF ~157 КБ; UI 95.5% wildfire (скриншот в SESSION_LOG).

## Блокеры

1. **FR-07 / bbox-детекция fire/smoke — BLOCKED.** Модель брифа непригодна
   (огонь → `person`, AGPL в метаданных). PyroVision — классификатор без
   локализации, возможны ложные срабатывания.
2. **GitHub remote/PR** — нет URL и доступа.
3. **Автоматический checkpoint** по compaction-hook — не подключён (D-012).

## Следующий конкретный шаг

Собрать размеченный набор 30+ кадров (fire/smoke/clear), прогнать PyroVision,
посчитать precision/recall при порогах 0.3/0.5/0.7 и зафиксировать выбранный
порог в `docs/REQUIREMENTS.md`; параллельно запросить у основателей решение по
лицензии (AGPL/Ultralytics) и URL командного репозитория.

## Команды продолжения

```powershell
cd E:\Projects\siberia-net
git status
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m memory.cli search "текущая задача"
.venv\Scripts\streamlit.exe run ui\app.py
```

## Не делать без согласования

- push, remote, публикация;
- использование AGPL-модели в распространяемом продукте;
- управление БПЛА, роевая логика, трекинг людей/транспорта;
- изменение глобальной конфигурации OpenCode.
