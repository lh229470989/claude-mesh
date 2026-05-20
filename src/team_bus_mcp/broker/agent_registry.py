"""Agent registry with heartbeat management and automatic expiration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Callable, Coroutine, TypeVar

from team_bus_mcp.storage.db import get_db
from team_bus_mcp.storage.models import Agent, AgentStatus
from team_bus_mcp.storage.repo import AgentRepo

T = TypeVar("T")

HEARTBEAT_TIMEOUT = timedelta(minutes=5)
CLEANUP_INTERVAL = 60.0


class AgentRegistry:
    """Registry for managing agent registration, heartbeat, and expiration."""

    def __init__(
        self,
        db_path: str | None = None,
        heartbeat_timeout: timedelta = HEARTBEAT_TIMEOUT,
        cleanup_interval: float = CLEANUP_INTERVAL,
    ) -> None:
        self._db_path = db_path
        self._heartbeat_timeout = heartbeat_timeout
        self._cleanup_interval = cleanup_interval
        self._cleanup_task: asyncio.Task[None] | None = None

    async def register(
        self,
        agent_id: str,
        session_name: str | None = None,
        role: str = "agent",
    ) -> Agent:
        """Register a new agent or return existing one."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            existing = await repo.get_by_agent_id(agent_id)
            if existing:
                await repo.update_status(agent_id, AgentStatus.ONLINE)
                return await repo.get_by_agent_id(agent_id) or existing
            agent = await repo.create(agent_id=agent_id, session_name=session_name, role=role)
            await repo.update_status(agent_id, AgentStatus.ONLINE)
            return await repo.get_by_agent_id(agent_id) or agent

    async def heartbeat(self, agent_id: str) -> bool:
        """Update agent heartbeat timestamp."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            return await repo.heartbeat(agent_id)

    async def unregister(self, agent_id: str) -> bool:
        """Unregister an agent (marks as offline)."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            return await repo.update_status(agent_id, AgentStatus.OFFLINE)

    async def delete(self, agent_id: str) -> bool:
        """Hard-delete an agent row from the registry."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            return await repo.delete(agent_id)

    async def get_agent(self, agent_id: str) -> Agent | None:
        """Get agent by agent_id."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            return await repo.get_by_agent_id(agent_id)

    async def list_agents(self) -> list[Agent]:
        """List all agents."""
        async with get_db() as conn:
            repo = AgentRepo(conn)
            return await repo.list_all()

    async def list_online_agents(self) -> list[Agent]:
        """List all online agents."""
        agents = await self.list_agents()
        return [a for a in agents if a.status == AgentStatus.ONLINE]

    async def _cleanup_expired(self) -> None:
        """Mark agents as offline if heartbeat timeout exceeded."""
        threshold = datetime.now(timezone.utc) - self._heartbeat_timeout
        async with get_db() as conn:
            repo = AgentRepo(conn)
            agents = await repo.list_all()
            for agent in agents:
                if agent.status == AgentStatus.ONLINE and agent.last_heartbeat < threshold:
                    await repo.update_status(agent.agent_id, AgentStatus.OFFLINE)

    async def _cleanup_loop(self) -> None:
        """Background loop for periodic cleanup."""
        while True:
            await asyncio.sleep(self._cleanup_interval)
            try:
                await self._cleanup_expired()
            except Exception:
                pass

    async def start_cleanup(self) -> None:
        """Start the background cleanup task."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop_cleanup(self) -> None:
        """Stop the background cleanup task."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None


_default_registry: AgentRegistry | None = None


def get_agent_registry() -> AgentRegistry:
    """Get the default global agent registry instance."""
    global _default_registry
    if _default_registry is None:
        _default_registry = AgentRegistry()
    return _default_registry