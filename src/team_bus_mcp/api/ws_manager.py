"""WebSocket connection manager for real-time updates."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable, Coroutine

from fastapi import WebSocket


class WSManager:
    """Manages WebSocket connections for broadcasting events."""

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}
        self._lock = asyncio.Lock()

    async def connect(self, client_id: str, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._connections[client_id] = websocket

    async def disconnect(self, client_id: str) -> None:
        """Remove a WebSocket connection."""
        async with self._lock:
            if client_id in self._connections:
                del self._connections[client_id]

    async def send_json(self, client_id: str, data: dict[str, Any]) -> None:
        """Send JSON data to a specific client."""
        async with self._lock:
            if client_id in self._connections:
                await self._connections[client_id].send_json(data)

    async def broadcast(self, data: dict[str, Any]) -> None:
        """Broadcast data to all connected clients."""
        async with self._lock:
            disconnected = []
            for client_id, websocket in self._connections.items():
                try:
                    await websocket.send_json(data)
                except Exception:
                    disconnected.append(client_id)
            for client_id in disconnected:
                del self._connections[client_id]

    @property
    def connection_count(self) -> int:
        """Get the number of active connections."""
        return len(self._connections)


_ws_manager: WSManager | None = None


def get_ws_manager() -> WSManager:
    """Get the global WebSocket manager instance."""
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = WSManager()
    return _ws_manager