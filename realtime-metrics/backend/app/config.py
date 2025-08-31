from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "realtime-metrics"
    ENV: str = "dev"

    # Async SQLAlchemy URL
    DATABASE_URL: str = "postgresql+asyncpg://app:app@localhost:5432/appdb"

    # Redis URL
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Events / Aggregation
    METRICS_CHANNEL: str = "events"
    PRODUCER_ENABLED: bool = True
    AGG_INTERVAL_SECONDS: int = 30

    # Uvicorn
    UVICORN_WORKERS: int = 1
    UVICORN_TIMEOUT: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()

