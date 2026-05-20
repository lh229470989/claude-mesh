"""Tests for agent registry."""

from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from team_bus_mcp.broker.agent_registry import (
    HEARTBEAT_TIMEOUT,
    AgentRegistry,
)
from team_bus_mcp.storage.db import init_db
from team_bus_mcp.storage.models import Agent, AgentStatus


@pytest_asyncio.fixture
async def db_conn() -> Agent:
    """Create a temporary database connection for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = await init_db(db_path)
        yield conn
        await conn.close()


@pytest_asyncio.fixture
async def registry(db_conn: Agent) -> AgentRegistry:
    """Create an AgentRegistry instance with test db."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = await init_db(db_path)
        await conn.close()
        reg = AgentRegistry(db_path=str(db_path), heartbeat_timeout=timedelta(minutes=1), cleanup_interval=30.0)
        yield reg


class TestAgentRegistry:
    """Tests for AgentRegistry."""

    @pytest.mark.asyncio
    async def test_register_new_agent(self, db_conn: Agent) -> None:
        """Test registering a new agent."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            agent = await reg.register(agent_id="agent-1", session_name="Test Session", role="developer")

            assert agent.agent_id == "agent-1"
            assert agent.session_name == "Test Session"
            assert agent.role == "developer"
            assert agent.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_register_existing_agent(self, db_conn: Agent) -> None:
        """Test that registering an existing agent returns it."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            agent1 = await reg.register(agent_id="agent-2")
            agent2 = await reg.register(agent_id="agent-2")

            assert agent1.id == agent2.id
            assert agent2.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_heartbeat(self, db_conn: Agent) -> None:
        """Test updating agent heartbeat."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            await reg.register(agent_id="agent-3")
            result = await reg.heartbeat("agent-3")

            assert result is True
            agent = await reg.get_agent("agent-3")
            assert agent is not None
            assert agent.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_heartbeat_nonexistent(self, db_conn: Agent) -> None:
        """Test heartbeat for nonexistent agent returns False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            result = await reg.heartbeat("nonexistent")
            assert result is False

    @pytest.mark.asyncio
    async def test_unregister(self, db_conn: Agent) -> None:
        """Test unregistering an agent."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            await reg.register(agent_id="agent-4")
            result = await reg.unregister("agent-4")

            assert result is True
            agent = await reg.get_agent("agent-4")
            assert agent is not None
            assert agent.status == AgentStatus.OFFLINE

    @pytest.mark.asyncio
    async def test_get_agent(self, db_conn: Agent) -> None:
        """Test getting an agent by id."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            await reg.register(agent_id="agent-5")
            agent = await reg.get_agent("agent-5")

            assert agent is not None
            assert agent.agent_id == "agent-5"

    @pytest.mark.asyncio
    async def test_get_agent_not_found(self, db_conn: Agent) -> None:
        """Test getting nonexistent agent returns None."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            agent = await reg.get_agent("nonexistent")
            assert agent is None

    @pytest.mark.asyncio
    async def test_list_agents(self, db_conn: Agent) -> None:
        """Test listing all agents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            await reg.register(agent_id="agent-a")
            await reg.register(agent_id="agent-b")
            agents = await reg.list_agents()

            assert len(agents) >= 2
            agent_ids = {a.agent_id for a in agents}
            assert "agent-a" in agent_ids
            assert "agent-b" in agent_ids

    @pytest.mark.asyncio
    async def test_list_online_agents(self, db_conn: Agent) -> None:
        """Test listing only online agents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path))
            await reg.register(agent_id="online-agent")
            await reg.register(agent_id="offline-agent")
            await reg.unregister("offline-agent")

            online = await reg.list_online_agents()
            online_ids = {a.agent_id for a in online}
            assert "online-agent" in online_ids
            assert "offline-agent" not in online_ids

    @pytest.mark.asyncio
    async def test_cleanup_marks_expired_offline(self, db_conn: Agent) -> None:
        """Test that cleanup marks agents without recent heartbeat as offline."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path), heartbeat_timeout=timedelta(seconds=1), cleanup_interval=30.0)
            await reg.register(agent_id="expiring-agent")

            await asyncio.sleep(1.5)

            agent_before = await reg.get_agent("expiring-agent")
            assert agent_before is not None
            assert agent_before.status == AgentStatus.ONLINE

            await reg._cleanup_expired()

            agent_after = await reg.get_agent("expiring-agent")
            assert agent_after is not None
            assert agent_after.status == AgentStatus.OFFLINE

    @pytest.mark.asyncio
    async def test_cleanup_does_not_affect_recent_heartbeat(self, db_conn: Agent) -> None:
        """Test that cleanup does not mark agents with recent heartbeat."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path), heartbeat_timeout=timedelta(seconds=10), cleanup_interval=30.0)
            await reg.register(agent_id="active-agent")

            await asyncio.sleep(0.5)

            await reg._cleanup_expired()

            agent = await reg.get_agent("active-agent")
            assert agent is not None
            assert agent.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_cleanup_loop(self, db_conn: Agent) -> None:
        """Test that cleanup loop runs periodically."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path), heartbeat_timeout=timedelta(seconds=1), cleanup_interval=0.5)
            await reg.register(agent_id="loop-agent")

            await reg.start_cleanup()
            await asyncio.sleep(2.0)
            await reg.stop_cleanup()

            agent = await reg.get_agent("loop-agent")
            assert agent is not None
            assert agent.status == AgentStatus.OFFLINE

    @pytest.mark.asyncio
    async def test_cleanup_loop_stops(self, db_conn: Agent) -> None:
        """Test that cleanup loop can be stopped."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = await init_db(db_path)
            await conn.close()

            reg = AgentRegistry(db_path=str(db_path), heartbeat_timeout=timedelta(seconds=1), cleanup_interval=0.1)
            await reg.register(agent_id="stop-agent")

            await reg.start_cleanup()
            await asyncio.sleep(0.3)
            await reg.stop_cleanup()

            task = reg._cleanup_task
            assert task is None or task.done()