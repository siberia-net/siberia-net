#!/usr/bin/env bash
# Собирает Linux sidecar KARDON (PyInstaller onedir) и кладёт его в resources.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
PYTHON=".venv/bin/python"

"$PYTHON" -m PyInstaller --noconfirm --clean --onedir --name kardon-server \
  --paths "$ROOT" --paths "$ROOT/app" \
  --collect-all onnxruntime \
  --collect-all cryptography \
  --exclude-module torch \
  --exclude-module torchvision \
  --exclude-module matplotlib \
  --exclude-module pandas \
  --exclude-module sympy \
  --exclude-module numba \
  --exclude-module cv2 \
  --exclude-module pyarrow \
  --add-data "$ROOT/app:app" \
  --add-data "$ROOT/web:web" \
  --add-data "$ROOT/swarm:swarm" \
  --add-data "$ROOT/models/registry.json:models" \
  --distpath "$ROOT/desktop/dist" --workpath "$ROOT/desktop/build" --specpath "$ROOT/desktop" \
  "$ROOT/desktop/sidecar_entry.py"

TARGET="$ROOT/desktop/src-tauri/resources"
mkdir -p "$TARGET"
rm -rf "$TARGET/kardon-server"
cp -a "$ROOT/desktop/dist/kardon-server" "$TARGET/kardon-server"
chmod +x "$TARGET/kardon-server/kardon-server"
echo "Sidecar copied to $TARGET/kardon-server"
