from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: str
    password: str


class VerifyResponse(BaseModel):
    valid: bool


class MetricAggregateOut(BaseModel):
    metric_name: str
    window_start: datetime
    window_end: datetime
    value: int
    dimensions: Optional[dict] = None

    class Config:
        from_attributes = True

