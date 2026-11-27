#!/usr/bin/env bash
# SIBERIA / NET launcher. Usage: ./start.sh [--gpu]
set -euo pipefail
cd "$(dirname "$0")"
VENV=".venv"
for arg in "$@"; do [ "$arg" = "--gpu" ] && VENV=".venv-gpu"; done
if [ ! -x "$VENV/bin/streamlit" ]; then
  echo "Environment $VENV not found. Run ./setup.sh first." >&2
  exit 1
fi
exec "$VENV/bin/streamlit" run ui/app.py
