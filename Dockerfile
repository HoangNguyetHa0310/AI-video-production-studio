# Build on the target server so the image matches its CPU architecture (ARM64
# on Oracle Ampere A1).
FROM node:22-bookworm-slim AS node-runtime

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    CHROME_BIN=/usr/bin/chromium \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg chromium fonts-noto fonts-noto-color-emoji curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=node-runtime /usr/local /usr/local

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv \
    && uv sync --frozen --no-install-project

COPY . .
RUN npm run build:preview
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/projects \
    && chown -R app:app /app

USER app
EXPOSE 8000
VOLUME ["/app/projects"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl --fail http://127.0.0.1:8000/api/health || exit 1

CMD [".venv/bin/uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
