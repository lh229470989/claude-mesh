"""Event definitions for message broker."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine


class EventType(str, Enum):
    """Event types for message broker."""

    MESSAGE_SENT = "message_sent"
    MESSAGE_READ = "message_read"
    MESSAGE_ACKED = "message_acked"
    AGENT_REGISTERED = "agent_registered"
    AGENT_UNREGISTERED = "agent_unregistered"


@dataclass
class Event:
    """Base event class."""

    event_type: EventType
    timestamp: datetime
    data: dict[str, Any]


EventHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventEmitter:
    """Simple event emitter for broker events."""

    def __init__(self) -> None:
        self._handlers: dict[EventType, list[EventHandler]] = {}

    def on(self, event_type: EventType, handler: EventHandler) -> None:
        """Register an event handler."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def off(self, event_type: EventType, handler: EventHandler) -> None:
        """Unregister an event handler."""
        if event_type in self._handlers:
            self._handlers[event_type].remove(handler)

    async def emit(self, event: Event) -> None:
        """Emit an event to all registered handlers."""
        if event.event_type in self._handlers:
            for handler in self._handlers[event.event_type]:
                try:
                    await handler(event)
                except Exception:
                    pass


def create_event(event_type: EventType, data: dict[str, Any] | None = None) -> Event:
    """Create a new event."""
    return Event(
        event_type=event_type,
        timestamp=datetime.now(timezone.utc),
        data=data or {},
    )