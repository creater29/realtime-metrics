from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .config import get_settings
from .redis_client import get_redis

router = APIRouter()


@router.websocket("/ws/live")
async def websocket_live(ws: WebSocket):
    await ws.accept()
    redis = get_redis()
    pubsub = redis.pubsub()
    settings = get_settings()

    await pubsub.subscribe(settings.METRICS_CHANNEL)

    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message.get("type") == "message":
                data = message.get("data")
                # Ensure data is text (decode_responses=True makes it str)
                try:
                    payload = json.loads(data)
                except Exception:
                    payload = {"raw": data}
                await ws.send_json(payload)
            else:
                # heartbeat to keep connection fresh
                await asyncio.sleep(0.2)
    except WebSocketDisconnect:
        pass
    finally:
        try:
            await pubsub.unsubscribe(settings.METRICS_CHANNEL)
        except Exception:
            pass
        await pubsub.close()
        await ws.close()

