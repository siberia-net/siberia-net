# KARDON Desktop

Tauri 2 + Python sidecar + native C++ perceptual hash.

## Состав

- `src-tauri/` — Rust-оболочка: окно, запуск sidecar, супервизор, SHA-256 файлов.
- `sidecar_entry.py` — FastAPI-сервер, упакованный PyInstaller; отдаёт собранный
  интерфейс из `../static`.
- `resources/kardon-server/` — собранный sidecar (появляется после сборки).
- `../native/kardon_metrics.cpp` — C++ dHash через Windows Imaging Component.

## Сборка

Из корня репозитория одной командой:

```powershell
pwsh -File build.ps1
```

Скрипт соберёт интерфейс, sidecar и установщик NSIS, затем напечатает путь,
размер и SHA-256. Отдельные шаги, если нужно:

```powershell
# sidecar (PyInstaller)
.\desktop\build_sidecar.ps1

# установщик (Tauri)
cd desktop
npm ci
npx tauri build
```

## Разработка

```powershell
# backend + статический интерфейс
pwsh -File ..\start.ps1

# интерфейс с hot reload
cd ..\frontend
npm run dev
```

`src-tauri` в dev-режиме запускает установленный sidecar; для отладки backend
используйте `start.ps1 -Server -Port 8000`.

## Portable

`build_portable.ps1` собирает ZIP-версию без установщика (см. `docs/ops/PORTABLE.md`).
