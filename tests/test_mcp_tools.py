"""Tests for MCP tools."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from team_bus_mcp.mcp_server.context import ServerContext, get_context


@pytest_asyncio.fixture
async def server_context() -> ServerContext:
    """Create a server context for testing."""
    import os
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        os.environ["TEAM_BUS_DB_PATH"] = str(db_path)
        ctx = ServerContext()
        yield ctx
        if "TEAM_BUS_DB_PATH" in os.environ:
            del os.environ["TEAM_BUS_DB_PATH"]


class TestServerContext:
    """Tests for ServerContext."""

    @pytest.mark.asyncio
    async def test_register_session(self, server_context: ServerContext) -> None:
        """Test registering a session."""
        server_context.register_session("session-1", "agent-1")
        assert server_context.get_agent_id("session-1") == "agent-1"

    @pytest.mark.asyncio
    async def test_is_registered(self, server_context: ServerContext) -> None:
        """Test checking registration status."""
        server_context.register_session("session-2", "agent-2")
        assert server_context.is_registered("session-2") is True
        assert server_context.is_registered("session-3") is False

    @pytest.mark.asyncio
    async def test_unregister_session(self, server_context: ServerContext) -> None:
        """Test unregistering a session."""
        server_context.register_session("session-3", "agent-3")
        await server_context.unregister_session("session-3")
        assert server_context.get_agent_id("session-3") is None

    @pytest.mark.asyncio
    async def test_get_context_singleton(self) -> None:
        """Test that get_context returns the same instance."""
        ctx1 = get_context()
        ctx2 = get_context()
        assert ctx1 is ctx2


class TestMCPServerTools:
    """Tests for MCP server tools."""

    @pytest.mark.asyncio
    async def test_register_agent(self, server_context: ServerContext) -> None:
        """Test registering an agent."""
        from mcp.types import TextContent
        from team_bus_mcp.mcp_server.tools.agent_tools import register_agent

        result = await register_agent(
            server_context,
            {
                "agent_id": "test-agent",
                "session_id": "test-session",
                "session_name": "Test Session",
                "role": "developer",
            },
        )

        assert len(result) == 1
        assert isinstance(result[0], TextContent)
        assert "test-agent" in result[0].text
        assert "developer" in result[0].text

    @pytest.mark.asyncio
    async def test_list_roles(self, server_context: ServerContext) -> None:
        """Test listing roles."""
        from mcp.types import TextContent
        from team_bus_mcp.mcp_server.tools.agent_tools import list_roles

        server_context.register_session("test-session", "test-agent")

        result = await list_roles(server_context, "test-agent", {})

        assert len(result) == 1
        assert isinstance(result[0], TextContent)
        assert "roles" in result[0].text.lower() or len(result[0].text) > 0
