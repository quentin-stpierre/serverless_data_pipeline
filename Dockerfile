# Stage 1: Build React/Vite SPA
FROM node:22-alpine AS ui-builder
WORKDIR /ui
COPY ui/package.json ui/package-lock.json* ./
RUN npm ci || npm install
COPY ui/ ./
RUN npm run build

# Stage 2: Python FastAPI runtime serving /api/*, /internal/*, and static SPA
FROM python:3.12-slim AS runtime
WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY api/pyproject.toml api/uv.lock* ./
RUN uv sync --no-dev --frozen || uv sync --no-dev

COPY api/app ./app
COPY functions/fetch_flights/seeds ./seeds
COPY --from=ui-builder /ui/dist ./static

ENV STATIC_DIR=/app/static \
    PYTHONUNBUFFERED=1 \
    PORT=8080

EXPOSE 8080

CMD ["sh", "-c", "uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
