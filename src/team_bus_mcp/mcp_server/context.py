"""Server context for MCP server."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from team_bus_mcp.broker.agent_registry import AgentRegistry
    from team_bus_mcp.broker.message_broker import MessageBroker
    from team_bus_mcp.broker.role_registry import RoleRegistry
    from team_bus_mcp.broker.task_manager import TaskManager


class ServerContext:
    """Context for MCP server operations.

    stdio MCP gives each Claude Code window its own server process, so
    there is exactly one agent per context. ``current_agent_id`` tracks
    that binding; ``_sessions`` is kept only so callers that still pass
    ``session_id`` (older transcripts) continue to work.
    """

    def __init__(self) -> None:
        from team_bus_mcp.broker.agent_registry import get_agent_registry
        from team_bus_mcp.broker.message_broker import get_message_broker
        from team_bus_mcp.broker.role_registry import RoleRegistry
        from team_bus_mcp.broker.task_manager import get_task_manager

        self._sessions: dict[str, str] = {}  # legacy: session_id -> agent_id
        self.current_agent_id: str | None = None
        self._agent_registry = get_agent_registry()
        self._message_broker = get_message_broker()
        self._task_manager = get_task_manager()
        self._role_registry = RoleRegistry()
        self._role_registry.load_all()

    def bind_agent(self, agent_id: str, session_id: str | None = None) -> None:
        """Bind this server process to a single agent. Optional session_id
        for backward compatibility with explicit callers."""
        self.current_agent_id = agent_id
        if session_id:
            self._sessions[session_id] = agent_id

    def register_session(self, session_id: str, agent_id: str) -> None:
        """Legacy: register a session-to-agent mapping."""
        self._sessions[session_id] = agent_id
        if self.current_agent_id is None:
            self.current_agent_id = agent_id

    def get_agent_id(self, session_id: str) -> str | None:
        """Resolve an agent_id from a (possibly empty) session_id.

        Resolution order:
          1. Empty/missing session_id -> current bound agent.
          2. Lookup in legacy sessions map.
          3. If the session_id itself happens to match the bound agent_id,
             accept it (typical case where callers pass agent_id directly).
        """
        if not session_id:
            return self.current_agent_id
        mapped = self._sessions.get(session_id)
        if mapped:
            return mapped
        if session_id == self.current_agent_id:
            return self.current_agent_id
        return None

    def is_registered(self, session_id: str) -> bool:
        return self.get_agent_id(session_id) is not None

    async def unregister_session(self, session_id: str) -> None:
        if session_id in self._sessions:
            agent_id = self._sessions.pop(session_id)
            await self._agent_registry.unregister(agent_id)
            if self.current_agent_id == agent_id:
                self.current_agent_id = None

    def clear_binding(self) -> None:
        """Forget the current agent binding (used after explicit unregister)."""
        self.current_agent_id = None


_context: ServerContext | None = None


def get_context() -> ServerContext:
    """Get the global server context."""
    global _context
    if _context is None:
        _context = ServerContext()
    return _context


def reset_context() -> None:
    """Reset the global context (for testing)."""
    global _context
    _context = None