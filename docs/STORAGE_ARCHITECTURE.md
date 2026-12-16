# Хранилище и окружения разработки KARDON

## Накопители (фактически на 2026-12-16)

| Диск | Устройство | Назначение |
|---|---|---|
| `C:` | XrayDisk 256 GB SSD (система) | Windows; активные данные не хранить; TEMP и кэши перенесены |
| `E:` | Patriot Burst 224 GB SSD | активные проекты, исходники, БД, `.venv`/`.venv-prod`, активные модели, рабочий TEMP/кэши |
| `D:` | WDC WD10EZEX 1 ТБ HDD | холодный архив `D:\ARCHIVE` |

Структура архива и восстановление ссылок — `D:\ARCHIVE\README.md`.

## Что где лежит

- **Активные модели:** `models/agro/{plantdoc-efficientnet-b0-clean,plantvillage-mobilenetv3}`,
  `models/ocr/` — на `E:` (≈30 МБ релизного комплекта + OCR). Исторические веса
  (`fire_smoke*`, `pyro_*`, `vit_*`, `dpt_large*`, `candidates/`, `rejected/`, старые
  agro-модели) перенесены в `D:\ARCHIVE\KARDON\historical-models`; старые пути сохранены
  junction/symlink. Проверка: `tools/archive_historical_models.py` (dry-run по умолчанию).
- **Датасеты:** `data/agro` (PlantVillage 2,08 ГБ, PlantDoc 1,09 ГБ + архив 0,94 ГБ,
  168 000 файлов) перенесён на `D:\ARCHIVE\KARDON\datasets\agro` с побайтовой проверкой
  SHA-256 и junction `E:\Projects\siberia-net\data\agro` → архив.
- **Установщики:** старые релизы (2.0.0, 2.0.1, 3.0.0-rc.1..rc.3) перенесены в
  `D:\ARCHIVE\KARDON\releases\v*` (полный установщик + hardlink-алиас, SHA-256 сверены).
  Текущий установщик 3.0.0 остаётся в `desktop/src-tauri/target/release/bundle/nsis/`
  до публикации; затем архивируется туда же.
- **Общие кэши:** `E:\CACHE\uv` (uv, перенесён с C: с выборочной SHA-256 проверкой;
  активные archive-каталоги работающих MCP остались на C: до завершения процессов),
  `E:\CACHE\huggingface`, `E:\CACHE\ms-playwright`, `E:\CACHE\torch`; pip уже на
  `E:\AI\OpenCode-Storage\pip`. Ollama-модели — `E:\AI\Ollama\models`. Старый
  `C:\...\npm-cache` не переносился, пока работают запущенные через npx MCP-серверы.
- **TEMP/TMP:** пользовательские и проектные — `E:\KARDON_WORK\temp` (не C:);
  `tests/conftest.py` направляет `pytest` tmp в `E:\KARDON_WORK\pytest-tmp` и удаляет
  после успешного прогона; `build.ps1`, `storage_guard.ps1`, `tools/activate_dev.ps1`
  выставляют TEMP/TMP/кэши заново для каждого запуска.

## Python-окружения

| Окружение | Размер | Назначение |
|---|---:|---|
| `.venv` | ≈5,8 ГБ | разработка/ML/исследования: torch+torchvision (CUDA), pytest, playwright, scipy и др. |
| `.venv-prod` | ≈0,34 ГБ | компактный runtime продукта из `requirements/requirements-runtime.txt`: FastAPI, OCR, PDF, PostgreSQL, GIS, ONNX CPU; без torch/pandas/streamlit/OpenCV |

Создание/пересоздание компактного окружения (использует общий uv-кэш и hardlink на E:):

```powershell
uv venv --python 3.14 .venv-prod
uv pip install --python .venv-prod\Scripts\python.exe -r requirements\requirements-runtime.txt
```

Пользовательский установщик (PyInstaller sidecar) собирается из `.venv`, но
`build_sidecar.ps1` исключает torch/torchvision/pandas/scipy/streamlit и включает только
необходимые модули. `.venv-prod` подтверждает, что backend работает без ML-стека:
`onnxruntime` CPU, OCR, платформа и `/api/agro/diagnose/batch` (CPU fallback).

## Переменные окружения (пользовательские, выставлены 2026-12-16)

`UV_CACHE_DIR=E:\CACHE\uv`, `HF_HOME=E:\CACHE\huggingface`, `TORCH_HOME=E:\CACHE\torch`,
`PLAYWRIGHT_BROWSERS_PATH=E:\CACHE\ms-playwright`, `TEMP=TMP=E:\KARDON_WORK\temp`,
`KARDON_ARCHIVE_ROOT=D:\ARCHIVE`, `KARDON_CACHE_ROOT=E:\CACHE`, `CARGO_BUILD_JOBS=4`.
Для текущей сессии: `. .\tools\activate_dev.ps1`.

## Обслуживание

- `tools/storage_cleanup.py` — dry-run по умолчанию; `--apply` чистит только
  воспроизводимые артефакты KARDON; `shared` — только отчёт. В `--inventory` теперь
  входят свободное место C:/D:/E:, размер `D:\ARCHIVE` и кэшей.
- `tools/storage_guard.ps1` + Task Scheduler `KARDON Storage Maintenance`
  (еженедельно, вс 04:30; автоочистка безопасных категорий только при свободном месте
  <30 GiB).
- `tools/archive_move.py` — перенос файла/каталога с SHA-256 и junction/symlink.
- `tools/cache_migrate.py` — перенос/удаление кэша с сохранением активных каталогов.
- `tools/bench_gpu.py` — замер ONNX CPU / torch CPU/CUDA и Ollama-эмбеддингов.
- `tools/ui_final_audit.py` — Playwright-аудит 6 экранов × 10 разрешений (overflow,
  ошибки консоли, видимые кнопки).
