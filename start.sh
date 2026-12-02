#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
  exec python3 start.py "$@"
fi
if command -v python >/dev/null 2>&1; then
  exec python start.py "$@"
fi

echo "Python 3.10+ not found. Trying the local uv bootstrap..."
if command -v uv >/dev/null 2>&1; then
  sh tools/setup.sh
  exec .venv/bin/python start.py "$@"
fi
echo "Install Python 3.10+ or uv (https://docs.astral.sh/uv/) and retry." >&2
exit 1
