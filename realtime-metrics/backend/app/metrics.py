from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models import MetricAggregate
from .schemas import MetricAggregateOut
from .redis_client import get_redis

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/historical", response_model=List[MetricAggregateOut])
async def historical_metrics(
    start: datetime = Query(..., description="Start datetime (ISO8601)"),
    end: datetime = Query(..., description="End datetime (ISO8601)"),
    metric_name: Optional[str] = Query(None, description="Optional metric name filter"),
    session: AsyncSession = Depends(get_db),
) -> List[MetricAggregateOut]:
    if end <= start:
        raise HTTPException(status_code=400, detail="end must be after start")

    conditions = [
        MetricAggregate.window_start >= start,
        MetricAggregate.window_end <= end,
    ]
    if metric_name:
        conditions.append(MetricAggregate.metric_name == metric_name)

    stmt = (
        select(MetricAggregate)
        .where(and_(*conditions))
        .order_by(MetricAggregate.window_start.asc())
    )
    result = await session.execute(stmt)
    rows = result.scalars().all()
    return [MetricAggregateOut.model_validate(r) for r in rows]


@router.get("/live")
async def live_counters(metric_name: Optional[str] = None) -> dict:
    """Return current minute counters from Redis as a simple polling fallback.
    Key format: agg:{metric}:{YYYYMMDDHHmm}
    """
    try:
        redis = get_redis()
    except Exception:
        # Redis not available, return empty counts gracefully
        return {"minute": None, "counts": {}}

    now = datetime.now(timezone.utc)
    minute_key = now.strftime("%Y%m%d%H%M")

    response: dict[str, int] = {}

    if metric_name:
        key = f"agg:{metric_name}:{minute_key}"
        val = await redis.get(key)
        response[metric_name] = int(val) if val else 0
    else:
        # Scan all metrics for current minute
        async for key in redis.scan_iter(match=f"agg:*:{minute_key}"):
            val = await redis.get(key)
            # key looks like 'agg:metric:YYYYMMDDHHmm'
            try:
                _, metric, _ = key.split(":", 2)
            except ValueError:
                continue
            response[metric] = int(val) if val else 0

    return {"minute": minute_key, "counts": response}

