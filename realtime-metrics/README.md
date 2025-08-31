# Realtime Metrics Stack

This repository contains a FastAPI backend and Streamlit frontend for realtime and historical metrics using PostgreSQL and Redis.

## Services
- FastAPI backend: auth (JWT), REST endpoints, WebSocket `/ws/live`, background producer and aggregator
- PostgreSQL: persistent storage for aggregated metrics
- Redis: pub/sub and ephemeral counters
- Streamlit frontend: dashboard with charts and live view

## Quick start (Docker)

1. Copy env file

```bash
cp infra/.env.example infra/.env
# Edit infra/.env and set JWT_SECRET
```

2. Build and run

```bash
docker compose -f infra/docker-compose.yml up --build
```

- Backend: http://localhost:8000/docs
- Frontend: http://localhost:8501

## Local dev (without Docker)

- Start Postgres and Redis locally
- Create a Python 3.11 venv
- Install deps: `pip install -r backend/requirements.txt`
- Migrate: `(cd backend && alembic upgrade head)`
- Run API: `uvicorn app.main:app --reload`
- Run UI: `pip install -r frontend/requirements.txt && streamlit run frontend/app.py`

