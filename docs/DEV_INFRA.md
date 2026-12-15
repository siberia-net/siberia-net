# Инфраструктура разработки (не входит в установщик KARDON)

## Что уже настроено и проверено

- **OpenCode**: конфигурация `~/.config/opencode/opencode.json` (резервные копии `*.bak*` существуют). В этой миссии провайдер и настройки не менялись.
- **DCP**: `~/.config/opencode/dcp.jsonc` — включены `deduplication`, `supersedeWrites`, `purgeErrors` (turns=3), защита последних 4 ходов; `autoUpdate=false`.
- **RTK**: `rtk` найден в `C:\Users\Sultan\AppData\Local\Microsoft\WinGet\Links\rtk.exe`; используется как внешний инструмент сжатия вывода CLI, в поставку KARDON не входит.
- **Проектная память Siberia**: SQLite + FTS5 + sqlite-vec + Ollama, модель `qwen3-embedding:0.6b`, checkpoint в конце сессии, Task Ledger. Индексация была выполнена; часть чанков без эмбеддингов из-за таймаута Ollama — FTS-индекс при этом обновлён.
- **Локальные модели**: `ollama list` — `qwen3-embedding:0.6b`, `bge-m3`, `qwen2.5-coder:1.5b/3b`, `qwen3:4b` и OCR/VL. Новые модели не скачивались.
- **GPU**: NVIDIA GeForce RTX 3050 8 ГБ, `nvidia-smi` доступен. Наблюдение: Ollama держала `qwen3-embedding:0.6b` на CPU (`100% CPU`, ~6 с на запрос, занято ~1,3 ГБ VRAM); перенос Ollama на GPU не выполнялся, чтобы не менять системный сервис. Задачи KARDON-инференса используют ONNX Runtime CPU по умолчанию.

## Как проверить

```powershell
rtk --version
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader
ollama list
.venv\Scripts\python.exe -X utf8 tools\memory.py status
.venv\Scripts\python.exe -X utf8 -c "import psycopg, openpyxl; print(psycopg.__version__)"
```

## Восстановление и отключение

- Исходные конфигурации OpenCode: `opencode.json.bak-go-20261117`, `opencode.json.bak-20261203-074216` и другие `*.bak*` в `~/.config/opencode`.
- DCP отключается полем `"enabled": false` в `dcp.jsonc` (перезапуск OpenCode).
- RTK — отдельный бинарник, не влияет на продукт; при необходимости не вызывать его вручную.
- Тестовый PostgreSQL запускался из `C:\Users\Sultan\AppData\Local\Temp\opencode\pgserver` на порту 55432 с данными в `...\pgdata`; после завершения процессов каталог можно удалить, система не изменялась.
- Local memory и Task Ledger — существующие MCP-инструменты; экспериментальные плагины в проект не добавлялись.
