from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auth
from .background import BackgroundTasks, start_background_tasks, stop_background_tasks
from .config import get_settings
from .metrics import router as metrics_router
from .redis_client import close_redis, init_redis
from .websocket import router as ws_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_redis()
    tasks = await start_background_tasks()
    app.state.bg_tasks = tasks
    yield
    # Shutdown
    await stop_background_tasks(getattr(app.state, "bg_tasks", None))
    await close_redis()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(metrics_router)
    app.include_router(ws_router)

    @app.get("/health")
    async def health():
        return {"ok": True}

    return app


app = create_app()

