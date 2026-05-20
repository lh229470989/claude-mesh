"""SSE (Server-Sent Events) manager for one-way event streaming.

Complements WSManager for clients that only need to receive events.
SSE is simpler than WS (HTTP/1.1, auto-reconnect, no handshake) and
works well with browser EventSource API. Both managers receive the
same broadcasts via the api.app.broadcast_event helper.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator


class SSEManager:
    """Per-client async queues for SSE delivery."""

    def __init__(self) -> None:
        self._queues: dict[str, asyncio.Queue[dict[str, Any] | None]] = {}
        self._lock = asyncio.Lock()
        self._counter = 0

    async def subscribe(self) -> tuple[str, asyncio.Queue[dict[str, Any] | None]]:
        """Register a new SSE client. Returns (client_id, queue)."""
        async with self._lock:
            self._counter += 1
            client_id = f"sse-{self._counter}"
            queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=256)
            self._queues[client_id] = queue
        return client_id, queue

    async def unsubscribe(self, client_id: str) -> None:
        """Remove a client. Idempotent."""
        async with self._lock:
            queue = self._queues.pop(client_id, None)
        if queue is not None:
            try:
                queue.put_nowait(None)
            except asyncio.QueueFull:
                pass

    async def broadcast(self, data: dict[str, Any]) -> None:
        """Push event to every connected client.

        Drops the message for slow clients (full queues) rather than
        blocking broadcast on a single client.
        """
        async with self._lock:
            targets = list(self._queues.items())
        for client_id, queue in targets:
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                pass

    @property
    def connection_count(self) -> int:
        return len(self._queues)

    async def stream(self, client_id: str, queue: asyncio.Queue[dict[str, Any] | None]) -> AsyncIterator[str]:
        """Yield SSE-formatted events for one client.

        Sends a comment heartbeat every 15s so proxies do not idle-close.
        Terminates when ``unsubscribe`` puts ``None``.
        """
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if event is None:
                    break
                event_type = event.get("type", "message")
                payload = event.get("data", event)
                yield f"event: {event_type}\ndata: {json.dumps(payload, default=str)}\n\n"
        finally:
            await self.unsubscribe(client_id)


_sse_manager: SSEManager | None = None


def get_sse_manager() -> SSEManager:
    global _sse_manager
    if _sse_manager is None:
        _sse_manager = SSEManager()
    return _sse_manager
