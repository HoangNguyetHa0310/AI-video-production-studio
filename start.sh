#!/usr/bin/env bash
set -e
cd /Users/hoangpv/Project/video-ai
echo "🎬 Đang khởi động CineBoard AI Studio tại http://127.0.0.1:8000 ..."
exec /Users/hoangpv/Project/video-ai/.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
