"""In-process async Server-Sent Events (SSE) event broker for live updates.

Pushes real-time consultation status changes and notifications to connected patient and
doctor browsers without requiring polling.
"""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import Any, AsyncIterator


class LiveEventBroker:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    def publish(self, user_id: str, event_type: str, payload: dict[str, Any]) -> None:
        queues = list(self._subscribers.get(str(user_id), ()))
        if not queues:
            return
        message = {"event": event_type, "data": payload}
        for q in queues:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    async def subscribe(self, user_id: str) -> AsyncIterator[str]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        key = str(user_id)
        self._subscribers[key].add(queue)
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected'})}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'], default=str)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self._subscribers[key].discard(queue)
            if not self._subscribers[key]:
                self._subscribers.pop(key, None)


broker = LiveEventBroker()
