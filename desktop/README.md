# KARDON Desktop

Tauri 2 shell + Python sidecar + native C++ perceptual hash.

## Что внутри

- `src-tauri/` — Rust-оболочка: окно, запуск sidecar, нативная папка, SHA-256 файлов.
- `sidecar_entry.py` — FastAPI внутри PyInstaller; отдаёт тот же React-интерфейс.
- `resources/kardon-server/` — собранный sidecar (после `build_sidecar.ps1`).
- `../native/kardon_metrics.cpp` — C++ dHash через Windows Imaging Component.

## Разработка

```powershell
# из корня репозитория
.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000

# в другом терминале
cd desktop
npm install
npm run dev
```

В dev-режиме Rust запускает `.venv\Scripts\python.exe -m uvicorn web.server:app`
на свободном порту и открывает окно на `http://127.0.0.1:<port>`.

## Сборка

```powershell
# 1. C++ dHash
pwsh native\build.ps1

# 2. Python sidecar (PyInstaller)
pwsh desktop\build_sidecar.ps1

# 3. Tauri NSIS installer
cd desktop
npm run build
```

Установщик появится в `desktop\src-tauri\target\release\bundle\nsis\`.

## Linux

```bash
bash desktop/build_linux.sh
```

Скрипт собирает frontend, Linux sidecar через PyInstaller и пакеты Tauri
(`deb`, AppImage) с `src-tauri/tauri.linux.conf.json`. CI
`.github/workflows/desktop.yml` повторяет сборку на Ubuntu 22.04. Пакеты ещё
не запускались на Linux-машине — проверьте на целевой системе.

## Восстановление

Rust-супервизор проверяет sidecar каждые 3 секунды и перезапускает его после
аварии с backoff (1, 2, 4 секунды), не более 3 раз. Штатный выход приложения
останавливает процесс без перезапуска. Незавершённые задачи импорта
подхватываются очередью при старте.

Быстрый замер массового хеширования:

```powershell
desktop\src-tauri\target\release\kardon-desktop.exe --hash-bench .
```

На 5000 файлов / 824 МБ (тёплый кэш) Rust release показал 254 мс против
2927 мс последовательного Python.

## Portable

Скопируйте рядом с `KARDON.exe`:

```text
KARDON.exe
portable.flag        (пустой файл)
data\                (создастся при первом запуске)
models\              (registry.json + нужные ONNX)
native\bin\kardon_metrics.dll
resources\kardon-server\
```

При наличии `portable.flag` данные, БД, паспорта, ключи подписи и модели
остаются в папке приложения, а не в `%APPDATA%`.

## LAN / мобильный компаньон

Запустите sidecar с:

```powershell
$env:KARDON_LAN="1"
$env:KARDON_LAN_TOKEN="long-random-token"
```

Откройте `http://<ip-компьютера>:<port>/?lan_token=<token>` на телефоне в той же
Wi-Fi сети. Все API-запросы требуют `X-Kardon-Token`; интерфейс подставляет его
из ссылки. Это только локальная сеть, без облака.

## Ограничения

- Модели не входят в installer по умолчанию: положите их в `models/` или
  используйте `tools/fetch_model.py`.
- Подпись отчёта — Ed25519, ключ создаётся локально в `data/keys`.
- Приложение не управляет БПЛА и не содержит телеметрии/трекинга.
