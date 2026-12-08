# Инструменты разработки

Локальная среда для разработки KARDON. Пользовательскому приложению эти
инструменты не нужны: готовый установщик содержит всё необходимое.

## Состав

| Путь | Назначение |
|---|---|
| `memory/` | SQLite + FTS5 + sqlite-vec, индексация и MCP-сервер |
| `instructions/` | правила проекта и экономия токенов |
| `local/` | локальная SQLite-память, метрики, логи (не в Git) |
| `design/` | `DESIGN.md` — правила интерфейса |
| `skills/ui-design/` | рабочий чек-лист UI |
| `scripts/` | e2e, smoke, seed, синхронизация прогресса |

## Запуск

1. Установить окружение: `tools/setup.ps1 -Memory -Dev`.
2. Запустить backend: `.venv\Scripts\python.exe -m uvicorn web.server:app --port 8765`.
3. Frontend для разработки: `cd frontend; npm run dev`.

## Память и прогресс

- База: `development_tools/local/siberia.db` (не в Git).
- MCP: `opencode.json`, переменные `PYTHONPATH` и `SIBERIA_MEMORY_DB`.
- CLI:
  ```powershell
  $env:PYTHONPATH="development_tools"
  .venv\Scripts\python.exe -m memory.cli status
  .venv\Scripts\python.exe -m memory.cli search "RetinaNet"
  ```
- Без локальной модели память работает через FTS5 и выдаёт результаты поиска.

## Начало сессии

1. `git status`, `git log --oneline -5`, `git fetch`.
2. `progress/STATUS.md` и `progress/TASKS.md`.
3. Последний checkpoint памяти: `memory.cli status`.
4. Поиск: `memory.cli search "<тема>"` или MCP `project_memory_search`.

## Синхронизация с Git

`.venv\Scripts\python.exe development_tools\scripts\sync_progress.py` обновляет
`progress/activity` и `progress/contributors` по Git SHA; ручные даты не
создаются. Последний HEAD хранится в локальной SQLite.

## Учёт токенов

`development_tools/local/usage/` — локальная статистика. Значения не
подменяются и не выдумываются.
