# Инструменты разработки

Локальная среда AI-assisted разработки. Пользовательскому приложению не нужны
OpenCode, Ollama или MCP.

## Что где

| Путь | Назначение |
|---|---|
| `memory/` | SQLite + FTS5 + sqlite-vec, индексатор, MCP-сервер |
| `instructions/` | правила проекта, экономия токенов, карта проекта |
| `opencode/` | шаблон конфигурации OpenCode |
| `local/` | SQLite-память, usage, личные файлы (вне Git) |
| `design/` | DESIGN.md — правила интерфейса |
| `skills/ui-design/` | skill для задач UI |
| `scripts/` | e2e, smoke, seed, sync_progress |

## Запуск

1. Один раз: `tools/setup.ps1 -Memory -Dev`.
2. `START_DEV.bat` — открывает OpenCode в корне проекта.
3. Приложение запускается отдельно: `START.bat`.

## Память

- База: `development_tools/local/siberia.db` (вне Git).
- MCP: `opencode.json`, переменные `PYTHONPATH` и `SIBERIA_MEMORY_DB`.
- CLI:
  ```powershell
  $env:PYTHONPATH="development_tools"
  .venv\Scripts\python.exe -m memory.cli status
  .venv\Scripts\python.exe -m memory.cli search "RetinaNet"
  ```
- При отсутствии Ollama поиск работает через FTS5 и помечает деградацию.

## Продолжить задачу

1. `git status`, `git log --oneline -5`, `git fetch`.
2. `progress/STATUS.md` и `progress/TASKS.md`.
3. Последний checkpoint: `memory.cli status`.
4. Поиск: `memory.cli search "<тема>"` или MCP `project_memory_search`.

## Прогресс и Git

`.venv\Scripts\python.exe development_tools\scripts\sync_progress.py` обновляет
`progress/activity` и `progress/contributors` по Git SHA; повторный запуск не
создаёт дубликаты. Последний HEAD хранится в локальной SQLite.

## Расход токенов

`development_tools/local/usage/` — локальные сводки. Источник — штатная
статистика OpenCode, если доступна; выдуманные значения не сохраняются.
