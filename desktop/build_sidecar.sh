#!/usr/bin/env bash
# Собирает Linux sidecar KARDON (PyInstaller onedir) и кладёт его в resources.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -x .venv/bin/python ]]; then
  PYTHON=".venv/bin/python"
else
  PYTHON="python3"
fi

if [[ ! -f "$ROOT/models/ocr/cyrillic_rec.onnx" ]]; then
  "$PYTHON" "$ROOT/tools/fetch_ocr_models.py"
fi

"$PYTHON" -m PyInstaller --noconfirm --clean --onedir --name kardon-server \
  --paths "$ROOT" --paths "$ROOT/app" \
  --collect-all onnxruntime \
  --collect-all cryptography \
  --collect-all wasmtime \
  --collect-all rapidocr_onnxruntime \
  --collect-all sqlite_vec \
  --exclude-module torch \
  --exclude-module torchvision \
  --exclude-module matplotlib \
  --exclude-module pandas \
  --exclude-module sympy \
  --exclude-module numba \
  --exclude-module pyarrow \
  --exclude-module polars \
  --exclude-module scipy \
  --exclude-module sklearn \
  --exclude-module transformers \
  --exclude-module streamlit \
  --exclude-module altair \
  --exclude-module plotly \
  --add-data "$ROOT/app:app" \
  --add-data "$ROOT/web:web" \
  --add-data "$ROOT/swarm:swarm" \
  --add-data "$ROOT/plugins:plugins" \
  --add-data "$ROOT/models/registry.json:models" \
  --add-data "$ROOT/models/ocr:models/ocr" \
  --distpath "$ROOT/desktop/dist" --workpath "$ROOT/desktop/build" --specpath "$ROOT/desktop" \
  "$ROOT/desktop/sidecar_entry.py"

TARGET="$ROOT/desktop/src-tauri/resources"
mkdir -p "$TARGET"
rm -rf "$TARGET/kardon-server"
cp -a "$ROOT/desktop/dist/kardon-server" "$TARGET/kardon-server"
chmod +x "$TARGET/kardon-server/kardon-server"
# Видео не обрабатывается: ffmpeg-библиотека OpenCV только увеличивает пакет.
find "$TARGET/kardon-server" -name 'opencv_videoio_ffmpeg*' -delete 2>/dev/null || true

# Ассеты должны попасть в sidecar целиком.
SRC_ASSETS=$(find "$ROOT/web/static/assets" -maxdepth 1 -type f | wc -l)
BUNDLED_DIR="$TARGET/kardon-server/_internal/web/static/assets"
if [ ! -d "$BUNDLED_DIR" ]; then BUNDLED_DIR="$TARGET/kardon-server/web/static/assets"; fi
BUNDLED_ASSETS=$(find "$BUNDLED_DIR" -maxdepth 1 -type f 2>/dev/null | wc -l)
if [ "$SRC_ASSETS" -gt 0 ] && [ "$BUNDLED_ASSETS" -lt "$SRC_ASSETS" ]; then
  echo "Sidecar assets incomplete: $BUNDLED_ASSETS of $SRC_ASSETS" >&2
  exit 1
fi
STATIC_BUNDLED="$TARGET/kardon-server/_internal/web/static"
if [ ! -d "$STATIC_BUNDLED" ]; then STATIC_BUNDLED="$TARGET/kardon-server/web/static"; fi
for required in index.html manifest.webmanifest sw.js; do
  if [ ! -f "$STATIC_BUNDLED/$required" ]; then
    echo "Sidecar is missing web/static/$required" >&2
    exit 1
  fi
done
PLUGIN_BUNDLED="$TARGET/kardon-server/_internal/plugins"
if [ ! -d "$PLUGIN_BUNDLED" ]; then PLUGIN_BUNDLED="$TARGET/kardon-server/plugins"; fi
if [ ! -d "$PLUGIN_BUNDLED" ]; then
  echo "Sidecar is missing the plugins directory" >&2
  exit 1
fi
echo "Sidecar copied to $TARGET/kardon-server ($BUNDLED_ASSETS assets, plugins present)"
