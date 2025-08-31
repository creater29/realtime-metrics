#!/usr/bin/env bash
set -euo pipefail

# Run migrations
alembic upgrade head

# Start API server
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers "${UVICORN_WORKERS:-1}" \
  --timeout-keep-alive "${UVICORN_TIMEOUT:-60}"

