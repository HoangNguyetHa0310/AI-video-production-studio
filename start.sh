#!/usr/bin/env bash
set -e
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
VENV_BIN="${VENV_BIN:-$SCRIPT_DIR/.venv/bin}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
PYTHON_BIN="$VENV_BIN/python"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN=python3
fi
running="$("$PYTHON_BIN" backend/check_port.py "$HOST" "$PORT")"
if [[ -n "$running" ]]; then
  echo "$running"
  exit 0
fi
UVICORN_BIN="${UVICORN_BIN:-$VENV_BIN/uvicorn}"
if [[ ! -x "$UVICORN_BIN" ]]; then
  UVICORN_BIN="$(command -v uvicorn || true)"
fi
if [[ -z "$UVICORN_BIN" ]]; then
  echo "Thiếu uvicorn. Cài uv rồi chạy: uv sync --locked" >&2
  exit 1
fi
for tool in python3 node ffmpeg ffprobe; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Cảnh báo: thiếu $tool. Trên macOS có thể cài Node hoặc FFmpeg bằng Homebrew." >&2
  fi
done
if [[ ! -x "$SCRIPT_DIR/node_modules/.bin/remotion" ]]; then
  echo "Cảnh báo: thiếu Remotion. Chạy npm ci trong thư mục dự án." >&2
fi
if [[ -x "$SCRIPT_DIR/node_modules/.bin/esbuild" ]]; then
  npm run --silent build:preview || echo "Chưa tạo được trình xem trước. Kiểm tra npm ci." >&2
fi
if [[ -z "${CHROME_BIN:-}" ]] && ! command -v chromium >/dev/null 2>&1 && [[ ! -x '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' ]] && [[ ! -x '/Applications/Chromium.app/Contents/MacOS/Chromium' ]] && [[ ! -x /usr/bin/chromium ]] && [[ ! -x /usr/bin/google-chrome ]]; then
  echo "Cảnh báo: chưa tìm thấy Chrome/Chromium. Cài trình duyệt hoặc đặt CHROME_BIN trong .env." >&2
fi
echo "🎬 Đang khởi động CineBoard AI Studio tại http://${HOST}:${PORT} ..."
exec "$UVICORN_BIN" backend.main:app --host "$HOST" --port "$PORT"
