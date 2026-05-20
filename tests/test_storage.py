"""Tests for storage layer."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from team_bus_mcp.storage.db import init_db
from team_bus_mcp.storage.models import Agent, AgentStatus, Message, Task, TaskPriority, TaskStatus
from team_bus_mcp.storage.repo import AgentRepo, MessageRepo, TaskRepo


@pytest_asyncio.fixture
async def db_conn() -> Agent:
    """Create a temporary database connection for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = await init_db(db_path)
        yield conn
        await conn.close()


@pytest_asyncio.fixture
async def agent_repo(db_conn: Agent) -> AgentRepo:
    """Create an AgentRepo instance."""
    return AgentRepo(db_conn)


@pytest_asyncio.fixture
async def message_repo(db_conn: Agent) -> MessageRepo:
    """Create a MessageRepo instance."""
    return MessageRepo(db_conn)


@pytest_asyncio.fixture
async def task_repo(db_conn: Agent) -> TaskRepo:
    """Create a TaskRepo instance."""
    return TaskRepo(db_conn)


class TestAgentRepo:
    """Tests for AgentRepo."""

    @pytest.mark.asyncio
    async def test_create_agent(self, agent_repo: AgentRepo) -> None:
        """Test creating an agent."""
        agent = await agent_repo.create(
            agent_id="test-agent-1",
            session_name="Test Session",
            role="developer",
        )
        assert agent.agent_id == "test-agent-1"
        assert agent.session_name == "Test Session"
        assert agent.role == "developer"
        assert agent.status == AgentStatus.OFFLINE
        assert len(agent.id) > 0

    @pytest.mark.asyncio
    async def test_get_by_agent_id(self, agent_repo: AgentRepo) -> None:
        """Test getting agent by agent_id."""
        created = await agent_repo.create(agent_id="test-agent-2")
        fetched = await agent_repo.get_by_agent_id("test-agent-2")
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.agent_id == "test-agent-2"

    @pytest.mark.asyncio
    async def test_get_by_agent_id_not_found(self, agent_repo: AgentRepo) -> None:
        """Test getting non-existent agent."""
        result = await agent_repo.get_by_agent_id("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_all(self, agent_repo: AgentRepo) -> None:
        """Test listing all agents."""
        await agent_repo.create(agent_id="agent-a")
        await agent_repo.create(agent_id="agent-b")
        agents = await agent_repo.list_all()
        assert len(agents) >= 2
        agent_ids = {a.agent_id for a in agents}
        assert "agent-a" in agent_ids
        assert "agent-b" in agent_ids

    @pytest.mark.asyncio
    async def test_update_status(self, agent_repo: AgentRepo) -> None:
        """Test updating agent status."""
        await agent_repo.create(agent_id="test-agent-3")
        updated = await agent_repo.update_status("test-agent-3", AgentStatus.ONLINE)
        assert updated is True
        agent = await agent_repo.get_by_agent_id("test-agent-3")
        assert agent is not None
        assert agent.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_heartbeat(self, agent_repo: AgentRepo) -> None:
        """Test agent heartbeat."""
        await agent_repo.create(agent_id="test-agent-4")
        updated = await agent_repo.heartbeat("test-agent-4")
        assert updated is True
        agent = await agent_repo.get_by_agent_id("test-agent-4")
        assert agent is not None
        assert agent.status == AgentStatus.ONLINE

    @pytest.mark.asyncio
    async def test_delete(self, agent_repo: AgentRepo) -> None:
        """Test deleting an agent."""
        await agent_repo.create(agent_id="test-agent-5")
        deleted = await agent_repo.delete("test-agent-5")
        assert deleted is True
        result = await agent_repo.get_by_agent_id("test-agent-5")
        assert result is None


class TestMessageRepo:
    """Tests for MessageRepo."""

    @pytest.mark.asyncio
    async def test_create_message(self, agent_repo: AgentRepo, message_repo: MessageRepo) -> None:
        """Test creating a message."""
        await agent_repo.create(agent_id="sender-1")
        message = await message_repo.create(
            from_agent_id="sender-1",
            content="Hello world",
            msg_type="text",
        )
        assert message.from_agent_id == "sender-1"
        assert message.content == "Hello world"
        assert message.msg_type == "text"
        assert len(message.id) > 0

    @pytest.mark.asyncio
    async def test_create_broadcast(self, agent_repo: AgentRepo, message_repo: MessageRepo) -> None:
        """Test creating a broadcast message."""
        await agent_repo.create(agent_id="broadcaster-1")
        message = await message_repo.create(
            from_agent_id="broadcaster-1",
            content="Broadcast message",
            to_agent_id=None,
        )
        assert message.to_agent_id is None
        assert message.content == "Broadcast message"

    @pytest.mark.asyncio
    async def test_get_by_id(self, agent_repo: AgentRepo, message_repo: MessageRepo) -> None:
        """Test getting message by id."""
        await agent_repo.create(agent_id="sender-2")
        created = await message_repo.create(from_agent_id="sender-2", content="Test")
        fetched = await message_repo.get_by_id(created.id)
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.content == "Test"

    @pytest.mark.asyncio
    async def test_list_broadcasts(self, agent_repo: AgentRepo, message_repo: MessageRepo) -> None:
        """Test listing broadcast messages."""
        await agent_repo.create(agent_id="bcaster-1")
        await message_repo.create(from_agent_id="bcaster-1", content="Broadcast 1", to_agent_id=None)
        await message_repo.create(from_agent_id="bcaster-1", content="Broadcast 2", to_agent_id=None)
        await message_repo.create(from_agent_id="bcaster-1", content="Direct", to_agent_id="other")
        broadcasts = await message_repo.list_broadcasts()
        assert len(broadcasts) >= 2
        for msg in broadcasts:
            assert msg.to_agent_id is None

    @pytest.mark.asyncio
    async def test_delete(self, agent_repo: AgentRepo, message_repo: MessageRepo) -> None:
        """Test deleting a message."""
        await agent_repo.create(agent_id="sender-3")
        created = await message_repo.create(from_agent_id="sender-3", content="To delete")
        deleted = await message_repo.delete(created.id)
        assert deleted is True
        result = await message_repo.get_by_id(created.id)
        assert result is None


class TestTaskRepo:
    """Tests for TaskRepo."""

    @pytest.mark.asyncio
    async def test_create_task(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test creating a task."""
        await agent_repo.create(agent_id="creator-1")
        task = await task_repo.create(
            title="Test Task",
            description="A test task",
            created_by="creator-1",
            priority=TaskPriority.HIGH,
        )
        assert task.title == "Test Task"
        assert task.description == "A test task"
        assert task.status == TaskStatus.PENDING
        assert task.priority == TaskPriority.HIGH
        assert task.created_by == "creator-1"

    @pytest.mark.asyncio
    async def test_get_by_id(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test getting task by id."""
        await agent_repo.create(agent_id="creator-2")
        created = await task_repo.create(title="Task 2", created_by="creator-2")
        fetched = await task_repo.get_by_id(created.id)
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.title == "Task 2"

    @pytest.mark.asyncio
    async def test_list_all(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test listing all tasks."""
        await agent_repo.create(agent_id="creator-3")
        await task_repo.create(title="Task A", created_by="creator-3")
        await task_repo.create(title="Task B", created_by="creator-3")
        tasks = await task_repo.list_all()
        assert len(tasks) >= 2

    @pytest.mark.asyncio
    async def test_list_by_status(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test listing tasks by status."""
        await agent_repo.create(agent_id="creator-4")
        await task_repo.create(title="Pending 1", created_by="creator-4", priority=TaskPriority.LOW)
        task2 = await task_repo.create(title="Done 1", created_by="creator-4", priority=TaskPriority.HIGH)
        await task_repo.update_status(task2.id, TaskStatus.DONE)
        pending = await task_repo.list_by_status(TaskStatus.PENDING)
        done = await task_repo.list_by_status(TaskStatus.DONE)
        assert any(t.title == "Pending 1" for t in pending)
        assert any(t.title == "Done 1" for t in done)

    @pytest.mark.asyncio
    async def test_update_status(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test updating task status."""
        await agent_repo.create(agent_id="creator-5")
        created = await task_repo.create(title="Status Task", created_by="creator-5")
        updated = await task_repo.update_status(created.id, TaskStatus.IN_PROGRESS)
        assert updated is True
        task = await task_repo.get_by_id(created.id)
        assert task is not None
        assert task.status == TaskStatus.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_assign(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test assigning a task."""
        await agent_repo.create(agent_id="creator-6")
        await agent_repo.create(agent_id="assignee-1")
        created = await task_repo.create(title="Assign Task", created_by="creator-6")
        assigned = await task_repo.assign(created.id, "assignee-1")
        assert assigned is True
        task = await task_repo.get_by_id(created.id)
        assert task is not None
        assert task.assignee_id == "assignee-1"

    @pytest.mark.asyncio
    async def test_delete(self, agent_repo: AgentRepo, task_repo: TaskRepo) -> None:
        """Test deleting a task."""
        await agent_repo.create(agent_id="creator-7")
        created = await task_repo.create(title="To Delete", created_by="creator-7")
        deleted = await task_repo.delete(created.id)
        assert deleted is True
        result = await task_repo.get_by_id(created.id)
        assert result is None