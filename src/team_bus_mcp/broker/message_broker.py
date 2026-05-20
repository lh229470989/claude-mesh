"""Message broker for inter-agent messaging."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Coroutine

from team_bus_mcp.broker.events import EventEmitter, EventType, create_event
from team_bus_mcp.storage.db import get_db
from team_bus_mcp.storage.models import Agent, AgentStatus, Message
from team_bus_mcp.storage.repo import AgentRepo, MessageRepo


@dataclass
class Waiter:
    """Represents a waiting consumer for messages."""

    agent_id: str
    filter_func: Callable[[Message], bool]
    future: asyncio.Future[Message | None]
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class MessageFilter:
    """Filter for message waiting."""

    def __init__(
        self,
        msg_type: str | None = None,
        from_agent_id: str | None = None,
        to_agent_id: str | None = None,
        to_role: str | None = None,
    ) -> None:
        self.msg_type = msg_type
        self.from_agent_id = from_agent_id
        self.to_agent_id = to_agent_id
        self.to_role = to_role

    def matches(self, message: Message) -> bool:
        """Check if a message matches this filter."""
        if self.msg_type is not None and message.msg_type != self.msg_type:
            return False
        if self.from_agent_id is not None and message.from_agent_id != self.from_agent_id:
            return False
        if self.to_agent_id is not None and message.to_agent_id != self.to_agent_id:
            return False
        return True


class MessageBroker:
    """Broker for sending, receiving, and waiting for messages between agents."""

    def __init__(self) -> None:
        self._emitter = EventEmitter()
        self._waiters: dict[str, list[Waiter]] = {}  # agent_id -> waiters
        self._lock = asyncio.Lock()
        self._read_messages: set[str] = set()  # message_ids that have been read

    async def send(
        self,
        from_agent_id: str,
        to_agent_id: str | None = None,
        to_role: str | None = None,
        msg_type: str = "text",
        content: str = "",
        subject: str | None = None,
        session_id: str | None = None,
    ) -> Message:
        """Send a message from one agent to another or to a role.

        If to_agent_id is provided, sends to that specific agent.
        If to_role is provided, sends to ONE agent with that role (not all).
        If both are None, sends as broadcast (to_agent_id = None).
        """
        target_agent_id = to_agent_id

        if to_role and not to_agent_id:
            target_agent_id = await self._select_agent_for_role(to_role)
            if target_agent_id is None:
                raise ValueError(f"No agent found with role: {to_role}")

        async with get_db() as conn:
            msg_repo = MessageRepo(conn)
            message = await msg_repo.create(
                from_agent_id=from_agent_id,
                to_agent_id=target_agent_id,
                content=content,
                msg_type=msg_type,
                session_id=session_id,
            )

        await self._emitter.emit(create_event(EventType.MESSAGE_SENT, {"message": message}))

        await self._notify_waiters(message)

        return message

    async def _select_agent_for_role(self, role: str) -> str | None:
        """Select ONE agent with the given role for message delivery."""
        async with get_db() as conn:
            agent_repo = AgentRepo(conn)
            agents = await agent_repo.list_all()
            online_with_role = [
                a for a in agents if a.role == role and a.status == AgentStatus.ONLINE
            ]
            if not online_with_role:
                online_with_role = [
                    a for a in agents if a.role == role
                ]
            if not online_with_role:
                return None
            return online_with_role[0].agent_id

    async def _notify_waiters(self, message: Message) -> None:
        """Notify any waiting consumers about a new message."""
        async with self._lock:
            all_waiters = list(self._waiters.values())
        for waiter_list in all_waiters:
            for waiter in waiter_list:
                if waiter.agent_id == message.to_agent_id or message.to_agent_id is None:
                    if waiter.filter_func(message):
                        if not waiter.future.done():
                            waiter.future.set_result(message)

    async def check_inbox(
        self,
        agent_id: str,
        unread_only: bool = False,
        limit: int = 100,
        session_id: str | None = None,
    ) -> list[Message]:
        """Get messages in an agent's inbox."""
        async with get_db() as conn:
            msg_repo = MessageRepo(conn)
            messages = await msg_repo.list_by_agent(agent_id, limit=limit, session_id=session_id)
            if unread_only:
                messages = [m for m in messages if m.id not in self._read_messages]
            return messages

    async def wait(
        self,
        agent_id: str,
        filter_func: Callable[[Message], bool] | None = None,
        timeout_sec: float = 30.0,
    ) -> Message | None:
        """Wait for a message matching the filter.

        Returns None if timeout expires.
        Waits are automatically cleaned up after timeout.
        """
        if filter_func is None:
            filter_func = lambda m: True

        future: asyncio.Future[Message | None] = asyncio.get_event_loop().create_future()
        waiter = Waiter(agent_id=agent_id, filter_func=filter_func, future=future)

        async with self._lock:
            if agent_id not in self._waiters:
                self._waiters[agent_id] = []
            self._waiters[agent_id].append(waiter)

        try:
            try:
                message = await asyncio.wait_for(future, timeout=timeout_sec)
                return message
            except asyncio.TimeoutError:
                return None
        finally:
            async with self._lock:
                if agent_id in self._waiters and waiter in self._waiters[agent_id]:
                    self._waiters[agent_id].remove(waiter)

    async def ack(self, agent_id: str, message_id: str) -> bool:
        """Acknowledge a message as read."""
        self._read_messages.add(message_id)
        async with get_db() as conn:
            msg_repo = MessageRepo(conn)
            msg = await msg_repo.get_by_id(message_id)
            if msg and msg.to_agent_id == agent_id:
                await self._emitter.emit(
                    create_event(EventType.MESSAGE_ACKED, {"message": msg})
                )
                return True
        return False

    async def get_unread_count(self, agent_id: str) -> int:
        """Get count of unread messages for an agent."""
        messages = await self.check_inbox(agent_id, unread_only=True, limit=1000)
        return len(messages)

    async def list_recent(self, limit: int = 100, session_id: str | None = None) -> list[Message]:
        """List recent messages across all agents (for dashboard)."""
        async with get_db() as conn:
            msg_repo = MessageRepo(conn)
            return await msg_repo.list_recent(limit=limit, session_id=session_id)

    async def list_broadcasts(self, limit: int = 100, session_id: str | None = None) -> list[Message]:
        """List broadcast messages across all agents."""
        async with get_db() as conn:
            msg_repo = MessageRepo(conn)
            return await msg_repo.list_broadcasts(limit=limit, session_id=session_id)

    def on_message_sent(
        self, handler: Callable[[EventType, Message], Coroutine[Any, Any, None]]
    ) -> None:
        """Register a handler for message sent events."""

        async def wrapper(event: Any) -> None:
            await handler(event.event_type, event.data["message"])

        self._emitter.on(EventType.MESSAGE_SENT, wrapper)

    def on_message_acked(
        self, handler: Callable[[EventType, Message], Coroutine[Any, Any, None]]
    ) -> None:
        """Register a handler for message acked events."""

        async def wrapper(event: Any) -> None:
            await handler(event.event_type, event.data["message"])

        self._emitter.on(EventType.MESSAGE_ACKED, wrapper)


_broker_instance: MessageBroker | None = None


def get_message_broker() -> MessageBroker:
    """Get the global message broker instance."""
    global _broker_instance
    if _broker_instance is None:
        _broker_instance = MessageBroker()
    return _broker_instance