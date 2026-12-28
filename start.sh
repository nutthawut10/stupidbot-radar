#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
echo "============================================================"
echo "  StupidBot Radar v1.1.0 — Starting Local Web Studio..."
echo "  Zero Trading API Key Required! 100% Safe Public Scanner"
echo "============================================================"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

if ! "$PYTHON_BIN" -c "import fastapi, uvicorn, numpy, httpx, certifi" >/dev/null 2>&1; then
  echo "[Setup] Installing required packages..."
  "$PYTHON_BIN" -m pip install -r requirements.txt
fi

exec "$PYTHON_BIN" launcher.py "$@"
