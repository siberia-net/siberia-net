#!/usr/bin/env bash
# Полная сборка Linux-версии KARDON: frontend, sidecar, Tauri deb/AppImage.
# Проверено на Ubuntu 22.04/24.04 с системными зависимостями Tauri 2.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v node >/dev/null 2>&1; then
  echo "Нужен Node.js 20+ (node/npm)." >&2
  exit 1
fi
if ! command -v cargo >/dev/null 2>&1; then
  echo "Нужен Rust (rustup)." >&2
  exit 1
fi

echo "== frontend =="
(cd frontend && npm ci && npm run build)
rm -rf web/static/assets
cp -a frontend/dist/. web/static/

echo "== sidecar =="
bash desktop/build_sidecar.sh

echo "== Tauri =="
(cd desktop && npm ci && npm run build -- --config src-tauri/tauri.linux.conf.json)

echo "Готово: desktop/src-tauri/target/release/bundle/{deb,appimage}"
