#!/usr/bin/env bash
set -e
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
VENV_BIN="${VENV_BIN:-$SCRIPT_DIR/.venv/bin}"
UVICORN_BIN="${UVICORN_BIN:-$VENV_BIN/uvicorn}"
if [[ ! -x "$UVICORN_BIN" ]]; then
  UVICORN_BIN="$(command -v uvicorn)"
fi
echo "🎬 Đang khởi động CineBoard AI Studio tại http://127.0.0.1:${PORT:-8000} ..."
exec "$UVICORN_BIN" backend.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}"
