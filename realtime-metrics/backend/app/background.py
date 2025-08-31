from __future__ import annotations

import asyncio
import json
import logging
import random
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db import AsyncSessionLocal
from .models import MetricAggregate
from .redis_client import get_redis

logger = logging.getLogger(__name__)


@dataclass
class BackgroundTasks:
    producer: asyncio.Task | None
    aggregator: asyncio.Task | None


def _minute_key(dt_: datetime) -> str:
    return dt_.strftime("%Y%m%d%H%M")


def _agg_key(metric: str, minute_key: str) -> str:
    return f"agg:{metric}:{minute_key}"


async def _event_producer(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    redis = get_redis()

    metrics = ["page_view", "signup", "purchase"]
    countries = ["US", "CA", "DE", "IN", "BR"]
    devices = ["web", "ios", "android"]

    while not stop_event.is_set() and settings.PRODUCER_ENABLED:
        metric = random.choice(metrics)
        evt = {
            "metric": metric,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "value": 1,
            "dimensions": {
                "country": random.choice(countries),
                "device": random.choice(devices),
            },
        }
        try:
            await redis.publish(settings.METRICS_CHANNEL, json.dumps(evt))
            # Increment ephemeral counter for current minute
            minute_key = _minute_key(datetime.now(timezone.utc))
            await redis.incr(_agg_key(metric, minute_key), amount=1)
        except Exception as exc:
            logger.warning("Producer failed to publish/incr: %s", exc)
        await asyncio.sleep(random.uniform(0.2, 1.2))


async def _aggregate_persist(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    redis = get_redis()

    while not stop_event.is_set():
        try:
            now = datetime.now(timezone.utc)
            # Process keys older than the current minute to avoid partial windows
            current_minute = _minute_key(now)

            async with AsyncSessionLocal() as session:  # type: AsyncSession
                async for key in redis.scan_iter(match="agg:*:*"):
                    try:
                        _, metric, minute_key = key.split(":", 2)
                    except ValueError:
                        continue

                    if minute_key >= current_minute:
                        # skip current minute (still accumulating)
                        continue

                    val = await redis.get(key)
                    if not val:
                        await redis.delete(key)
                        continue

                    count = int(val)
                    window_start = datetime.strptime(minute_key + "00", "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
                    window_end = window_start + timedelta(minutes=1)

                    stmt = (
                        insert(MetricAggregate)
                        .values(
                            metric_name=metric,
                            window_start=window_start,
                            window_end=window_end,
                            value=count,
                            dimensions=None,
                        )
                        .on_conflict_do_update(
                            index_elements=["metric_name", "window_start", "window_end"],
                            set_={"value": MetricAggregate.value + count},
                        )
                    )
                    await session.execute(stmt)
                    await session.commit()

                    # Delete the processed key to avoid reprocessing
                    await redis.delete(key)
        except Exception as exc:
            logger.error("Aggregator error: %s", exc)
        finally:
            await asyncio.sleep(max(1, int(settings.AGG_INTERVAL_SECONDS)))


async def start_background_tasks() -> BackgroundTasks:
    stop_event = asyncio.Event()
    producer_task = asyncio.create_task(_event_producer(stop_event))
    aggregator_task = asyncio.create_task(_aggregate_persist(stop_event))

    # Attach stop flag to tasks for shutdown
    producer_task.stop_event = stop_event  # type: ignore[attr-defined]
    aggregator_task.stop_event = stop_event  # type: ignore[attr-defined]

    return BackgroundTasks(producer=producer_task, aggregator=aggregator_task)


async def stop_background_tasks(tasks: BackgroundTasks | None) -> None:
    if not tasks:
        return
    stop_event = getattr(tasks.producer, "stop_event", None) or getattr(tasks.aggregator, "stop_event", None)
    if stop_event is not None:
        stop_event.set()
    for t in (tasks.producer, tasks.aggregator):
        if t:
            t.cancel()
            with suppress(asyncio.CancelledError):
                await t

