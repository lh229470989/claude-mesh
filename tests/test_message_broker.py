"""Tests for message broker."""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from team_bus_mcp.broker.message_broker import MessageBroker, get_message_broker
from team_bus_mcp.storage.db import init_db
from team_bus_mcp.storage.models import AgentStatus
from team_bus_mcp.storage.repo import AgentRepo


@pytest_asyncio.fixture
async def db_path() -> Path:
    """Create a temp database path for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        os.environ["TEAM_BUS_DB_PATH"] = str(db_path)
        yield db_path
        if "TEAM_BUS_DB_PATH" in os.environ:
            del os.environ["TEAM_BUS_DB_PATH"]


@pytest_asyncio.fixture
async def db_conn(db_path: Path):
    """Create and initialize a test database connection."""
    conn = await init_db(db_path)
    yield conn
    await conn.close()


class TestMessageBroker:
    """Tests for MessageBroker."""

    @pytest.mark.asyncio
    async def test_send_to_agent(self, db_conn) -> None:
        """Test sending a message to a specific agent."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="sender-1", role="sender")
        agent2 = await repo.create(agent_id="receiver-1", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        message = await broker.send(
            from_agent_id="sender-1",
            to_agent_id="receiver-1",
            content="Hello there!",
            msg_type="text",
        )

        assert message.from_agent_id == "sender-1"
        assert message.to_agent_id == "receiver-1"
        assert message.content == "Hello there!"
        assert message.msg_type == "text"

    @pytest.mark.asyncio
    async def test_send_to_role_selects_one(self, db_conn) -> None:
        """Test that sending to a role selects only ONE agent."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="backend-1", role="backend")
        agent2 = await repo.create(agent_id="backend-2", role="backend")
        agent3 = await repo.create(agent_id="backend-3", role="backend")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent3.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        recipients: set[str] = set()
        for _ in range(5):
            msg = await broker.send(
                from_agent_id="coordinator-1",
                to_role="backend",
                content="Task for backend",
            )
            recipients.add(msg.to_agent_id)

        assert len(recipients) == 1

    @pytest.mark.asyncio
    async def test_check_inbox(self, db_conn) -> None:
        """Test checking inbox for messages."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="inbox-sender", role="sender")
        agent2 = await repo.create(agent_id="inbox-receiver", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        await broker.send(from_agent_id="inbox-sender", to_agent_id="inbox-receiver", content="Message 1")
        await broker.send(from_agent_id="inbox-sender", to_agent_id="inbox-receiver", content="Message 2")

        inbox = await broker.check_inbox("inbox-receiver")
        assert len(inbox) >= 2
        contents = {m.content for m in inbox}
        assert "Message 1" in contents
        assert "Message 2" in contents

    @pytest.mark.asyncio
    async def test_check_inbox_unread_only(self, db_conn) -> None:
        """Test checking inbox with unread only filter."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="unread-sender", role="sender")
        agent2 = await repo.create(agent_id="unread-receiver", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        msg1 = await broker.send(from_agent_id="unread-sender", to_agent_id="unread-receiver", content="Unread")
        msg2 = await broker.send(from_agent_id="unread-sender", to_agent_id="unread-receiver", content="Read")

        await broker.ack("unread-receiver", msg2.id)

        unread = await broker.check_inbox("unread-receiver", unread_only=True)
        assert len(unread) == 1
        assert unread[0].content == "Unread"

    @pytest.mark.asyncio
    async def test_wait_for_message(self, db_conn) -> None:
        """Test waiting for a message with timeout."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="waiter", role="receiver")
        agent2 = await repo.create(agent_id="sender-wait", role="sender")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()

        async def send_after_delay() -> None:
            await asyncio.sleep(0.5)
            await broker.send(from_agent_id="sender-wait", to_agent_id="waiter", content="Delayed message")

        asyncio.create_task(send_after_delay())

        result = await broker.wait("waiter", timeout_sec=5.0)
        assert result is not None
        assert result.content == "Delayed message"

    @pytest.mark.asyncio
    async def test_wait_timeout(self, db_conn) -> None:
        """Test that wait returns None after timeout."""
        repo = AgentRepo(db_conn)

        agent = await repo.create(agent_id="timeout-waiter", role="receiver")
        await repo.update_status(agent.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        result = await broker.wait("timeout-waiter", timeout_sec=0.5)
        assert result is None

    @pytest.mark.asyncio
    async def test_wait_cleanup_after_timeout(self, db_conn) -> None:
        """Test that waiters are cleaned up after timeout."""
        repo = AgentRepo(db_conn)

        agent = await repo.create(agent_id="cleanup-waiter", role="receiver")
        await repo.update_status(agent.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        await broker.wait("cleanup-waiter", timeout_sec=0.3)
        await asyncio.sleep(0.5)

        async with broker._lock:
            assert len(broker._waiters.get("cleanup-waiter", [])) == 0

    @pytest.mark.asyncio
    async def test_ack(self, db_conn) -> None:
        """Test acknowledging a message."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="ack-sender", role="sender")
        agent2 = await repo.create(agent_id="ack-receiver", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        message = await broker.send(from_agent_id="ack-sender", to_agent_id="ack-receiver", content="To be acked")

        result = await broker.ack("ack-receiver", message.id)
        assert result is True

        unread = await broker.check_inbox("ack-receiver", unread_only=True)
        assert len(unread) == 0

    @pytest.mark.asyncio
    async def test_ack_wrong_agent(self, db_conn) -> None:
        """Test that ack fails for wrong agent."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="ack-sender2", role="sender")
        agent2 = await repo.create(agent_id="ack-receiver2", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        message = await broker.send(from_agent_id="ack-sender2", to_agent_id="ack-receiver2", content="Not your message")

        result = await broker.ack("wrong-agent", message.id)
        assert result is False

    @pytest.mark.asyncio
    async def test_concurrent_sends(self, db_conn) -> None:
        """Test concurrent message sends from multiple agents."""
        repo = AgentRepo(db_conn)

        for i in range(10):
            agent = await repo.create(agent_id=f"concurrent-{i}", role="tester")
            await repo.update_status(agent.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()

        async def send_messages(sender_id: str, count: int) -> None:
            for i in range(count):
                await broker.send(
                    from_agent_id=sender_id,
                    to_agent_id="concurrent-0",
                    content=f"Message {i} from {sender_id}",
                )

        tasks = [send_messages(f"concurrent-{i}", 5) for i in range(1, 10)]
        await asyncio.gather(*tasks)

        inbox = await broker.check_inbox("concurrent-0", limit=100)
        assert len(inbox) >= 45

    @pytest.mark.asyncio
    async def test_get_unread_count(self, db_conn) -> None:
        """Test getting unread message count."""
        repo = AgentRepo(db_conn)

        agent1 = await repo.create(agent_id="count-sender", role="sender")
        agent2 = await repo.create(agent_id="count-receiver", role="receiver")
        await repo.update_status(agent1.agent_id, AgentStatus.ONLINE)
        await repo.update_status(agent2.agent_id, AgentStatus.ONLINE)

        broker = MessageBroker()
        for i in range(3):
            await broker.send(from_agent_id="count-sender", to_agent_id="count-receiver", content=f"Unread {i}")

        msg = await broker.send(from_agent_id="count-sender", to_agent_id="count-receiver", content="Will ack")
        await broker.ack("count-receiver", msg.id)

        count = await broker.get_unread_count("count-receiver")
        assert count == 3

    @pytest.mark.asyncio
    async def test_send_to_role_with_no_online_agents(self, db_conn) -> None:
        """Test that sending to a role with no online agents falls back to offline."""
        repo = AgentRepo(db_conn)

        agent = await repo.create(agent_id="offline-backend", role="backend")
        await repo.update_status(agent.agent_id, AgentStatus.OFFLINE)

        broker = MessageBroker()
        msg = await broker.send(
            from_agent_id="coordinator-1",
            to_role="backend",
            content="Task",
        )
        assert msg.to_agent_id == "offline-backend"

    def test_broker_singleton(self) -> None:
        """Test that get_message_broker returns singleton."""
        broker1 = get_message_broker()
        broker2 = get_message_broker()
        assert broker1 is broker2