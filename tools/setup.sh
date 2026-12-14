#!/usr/bin/env bash
# KARDON - install (Linux/macOS). Tested syntax only; Windows is the primary target.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi

GPU=0; OBJECTS=0
for arg in "$@"; do
  case "$arg" in
    --gpu) GPU=1 ;;
    --objects) OBJECTS=1 ;;
  esac
done
VENV=".venv"; [ "$GPU" = "1" ] && VENV=".venv-gpu"
PY="$VENV/bin/python"

[ -x "$PY" ] || uv venv --python 3.14 "$VENV"
uv pip install --python "$PY" -r requirements/requirements.txt

if [ "$GPU" = "1" ]; then
  uv pip uninstall --python "$PY" onnxruntime || true
  uv pip install --python "$PY" -r requirements/requirements-gpu.txt
fi
if [ "$OBJECTS" = "1" ]; then
  uv pip install --python "$PY" -r requirements/requirements-objects.txt
  "$PY" ml/fire_smoke/export_fire_smoke.py || true
  "$PY" ml/fire_smoke/export_yolos_onnx.py || true
fi

"$PY" tools/fetch_model.py --all
"$PY" tools/make_samples.py
mkdir -p data/uploads data/annotated data/masks data/reports

echo
echo "Ready. Start: $VENV/bin/python -m kardon.api"
