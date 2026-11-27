#!/usr/bin/env bash
# SIBERIA / NET — install (Linux/macOS). Product core + ONNX models.
#   ./setup.sh              # core product
#   ./setup.sh --objects    # + torch CPU/transformers for one-time YOLOS/ViT export
#   ./setup.sh --gpu        # separate .venv-gpu with onnxruntime-gpu
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi

GPU=0; OBJECTS=0; MINIMAL=0
for arg in "$@"; do
  case "$arg" in
    --gpu) GPU=1 ;;
    --objects) OBJECTS=1 ;;
    --minimal) MINIMAL=1 ;;
  esac
done
VENV=".venv"; [ "$GPU" = "1" ] && VENV=".venv-gpu"
PY="$VENV/bin/python"

[ -x "$PY" ] || uv venv --python 3.14 "$VENV"
uv pip install --python "$PY" -r requirements.txt

if [ "$GPU" = "1" ]; then
  uv pip uninstall --python "$PY" onnxruntime || true
  uv pip install --python "$PY" -r requirements-gpu.txt
fi
if [ "$MINIMAL" = "0" ] && [ "$OBJECTS" = "1" ]; then
  uv pip install --python "$PY" -r requirements-objects.txt
fi

"$PY" scripts/fetch_model.py --all
if [ "$MINIMAL" = "0" ] && [ "$OBJECTS" = "1" ]; then
  "$PY" scripts/export_fire_smoke.py || true
  "$PY" scripts/export_yolos_onnx.py || true
fi
"$PY" scripts/make_samples.py

echo
echo "Ready. Start: $VENV/bin/streamlit run ui/app.py"
