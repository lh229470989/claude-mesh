"""Tests for task manager."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from team_bus_mcp.broker.message_broker import MessageBroker
from team_bus_mcp.broker.task_manager import (
    InvalidStateTransitionError,
    TaskManager,
    TASK_TRANSITIONS,
)
from team_bus_mcp.storage.db import init_db
from team_bus_mcp.storage.models import TaskPriority, TaskStatus
from team_bus_mcp.storage.repo import AgentRepo, TaskRepo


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


@pytest_asyncio.fixture
async def task_manager(db_conn) -> TaskManager:
    """Create a TaskManager instance."""
    broker = MessageBroker()
    return TaskManager(message_broker=broker)


class TestTaskTransitions:
    """Tests for task state transitions."""

    def test_pending_to_in_progress(self) -> None:
        """Test transition from pending to in_progress is valid."""
        assert TaskStatus.IN_PROGRESS in TASK_TRANSITIONS[TaskStatus.PENDING]

    def test_pending_to_cancelled(self) -> None:
        """Test transition from pending to cancelled is valid."""
        assert TaskStatus.CANCELLED in TASK_TRANSITIONS[TaskStatus.PENDING]

    def test_in_progress_to_done(self) -> None:
        """Test transition from in_progress to done is valid."""
        assert TaskStatus.DONE in TASK_TRANSITIONS[TaskStatus.IN_PROGRESS]

    def test_in_progress_to_blocked(self) -> None:
        """Test transition from in_progress to blocked is valid."""
        assert TaskStatus.BLOCKED in TASK_TRANSITIONS[TaskStatus.IN_PROGRESS]

    def test_in_progress_to_cancelled(self) -> None:
        """Test transition from in_progress to cancelled is valid."""
        assert TaskStatus.CANCELLED in TASK_TRANSITIONS[TaskStatus.IN_PROGRESS]

    def test_blocked_to_in_progress(self) -> None:
        """Test transition from blocked to in_progress is valid."""
        assert TaskStatus.IN_PROGRESS in TASK_TRANSITIONS[TaskStatus.BLOCKED]

    def test_blocked_to_cancelled(self) -> None:
        """Test transition from blocked to cancelled is valid."""
        assert TaskStatus.CANCELLED in TASK_TRANSITIONS[TaskStatus.BLOCKED]

    def test_done_to_todo_invalid(self) -> None:
        """Test transition from done to pending is invalid."""
        assert TaskStatus.PENDING not in TASK_TRANSITIONS[TaskStatus.DONE]

    def test_cancelled_to_pending(self) -> None:
        """Test transition from cancelled to pending (reopen) is valid."""
        assert TaskStatus.PENDING in TASK_TRANSITIONS[TaskStatus.CANCELLED]


class TestTaskManager:
    """Tests for TaskManager."""

    @pytest.mark.asyncio
    async def test_create_task(self, task_manager: TaskManager, db_conn) -> None:
        """Test creating a task."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="creator-1", role="tester")

        task = await task_manager.create_task(
            title="Test Task",
            description="A test task",
            created_by=agent.agent_id,
            priority=TaskPriority.HIGH,
        )

        assert task.title == "Test Task"
        assert task.description == "A test task"
        assert task.status == TaskStatus.PENDING
        assert task.priority == TaskPriority.HIGH
        assert task.created_by == agent.agent_id

    @pytest.mark.asyncio
    async def test_get_task(self, task_manager: TaskManager, db_conn) -> None:
        """Test getting a task by ID."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="get-task-creator", role="tester")

        created = await task_manager.create_task(
            title="Get Test",
            created_by=agent.agent_id,
        )

        fetched = await task_manager.get_task(created.id)
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.title == "Get Test"

    @pytest.mark.asyncio
    async def test_get_task_not_found(self, task_manager: TaskManager) -> None:
        """Test getting a non-existent task."""
        result = await task_manager.get_task("nonexistent-id")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_tasks(self, task_manager: TaskManager, db_conn) -> None:
        """Test listing all tasks."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="list-task-creator", role="tester")

        await task_manager.create_task(title="Task 1", created_by=agent.agent_id)
        await task_manager.create_task(title="Task 2", created_by=agent.agent_id)

        tasks = await task_manager.list_tasks()
        assert len(tasks) >= 2

    @pytest.mark.asyncio
    async def test_list_tasks_by_status(self, task_manager: TaskManager, db_conn) -> None:
        """Test listing tasks by status."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="status-list-creator", role="tester")

        task1 = await task_manager.create_task(title="Pending Task", created_by=agent.agent_id)
        task2 = await task_manager.create_task(title="Done Task", created_by=agent.agent_id)
        await task_manager.update_status(task2.id, TaskStatus.IN_PROGRESS)
        await task_manager.update_status(task2.id, TaskStatus.DONE)

        pending = await task_manager.list_tasks(status=TaskStatus.PENDING)
        done = await task_manager.list_tasks(status=TaskStatus.DONE)

        assert any(t.title == "Pending Task" for t in pending)
        assert any(t.title == "Done Task" for t in done)

    @pytest.mark.asyncio
    async def test_update_status_pending_to_in_progress(self, task_manager: TaskManager, db_conn) -> None:
        """Test updating task status from pending to in_progress."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="status-creator-1", role="tester")

        task = await task_manager.create_task(title="Status Test", created_by=agent.agent_id)
        updated = await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)

        assert updated.status == TaskStatus.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_update_status_in_progress_to_done(self, task_manager: TaskManager, db_conn) -> None:
        """Test updating task status from in_progress to done."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="done-creator-1", role="tester")

        task = await task_manager.create_task(title="Done Test", created_by=agent.agent_id)
        await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)
        updated = await task_manager.update_status(task.id, TaskStatus.DONE)

        assert updated.status == TaskStatus.DONE
        assert updated.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_invalid_transition(self, task_manager: TaskManager, db_conn) -> None:
        """Test that invalid state transitions raise error."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="invalid-creator-1", role="tester")

        task = await task_manager.create_task(title="Invalid Test", created_by=agent.agent_id)
        await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)
        await task_manager.update_status(task.id, TaskStatus.DONE)

        with pytest.raises(InvalidStateTransitionError):
            await task_manager.update_status(task.id, TaskStatus.PENDING)

    @pytest.mark.asyncio
    async def test_update_status_done_to_blocked_invalid(self, task_manager: TaskManager, db_conn) -> None:
        """Test that transitioning from done to blocked is invalid."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="done-blocked-creator", role="tester")

        task = await task_manager.create_task(title="Done Blocked Test", created_by=agent.agent_id)
        await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)
        await task_manager.update_status(task.id, TaskStatus.DONE)

        with pytest.raises(InvalidStateTransitionError):
            await task_manager.update_status(task.id, TaskStatus.BLOCKED)

    @pytest.mark.asyncio
    async def test_blocked_to_in_progress(self, task_manager: TaskManager, db_conn) -> None:
        """Test transitioning from blocked to in_progress."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="blocked-creator-1", role="tester")

        task = await task_manager.create_task(title="Blocked Test", created_by=agent.agent_id)
        await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)
        await task_manager.update_status(task.id, TaskStatus.BLOCKED)
        updated = await task_manager.update_status(task.id, TaskStatus.IN_PROGRESS)

        assert updated.status == TaskStatus.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_assign_task(self, task_manager: TaskManager, db_conn) -> None:
        """Test assigning a task to an agent."""
        repo = AgentRepo(db_conn)
        creator = await repo.create(agent_id="assign-creator", role="tester")
        assignee = await repo.create(agent_id="assignee-1", role="developer")

        task = await task_manager.create_task(
            title="Assign Test",
            created_by=creator.agent_id,
        )

        assigned = await task_manager.assign_task(task.id, assignee.agent_id)
        assert assigned.assignee_id == assignee.agent_id

    @pytest.mark.asyncio
    async def test_delete_task(self, task_manager: TaskManager, db_conn) -> None:
        """Test deleting a task."""
        repo = AgentRepo(db_conn)
        agent = await repo.create(agent_id="delete-creator", role="tester")

        task = await task_manager.create_task(title="Delete Test", created_by=agent.agent_id)
        deleted = await task_manager.delete_task(task.id)

        assert deleted is True
        result = await task_manager.get_task(task.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_is_valid_transition(self, task_manager: TaskManager) -> None:
        """Test checking if transition is valid."""
        assert task_manager.is_valid_transition(TaskStatus.PENDING, TaskStatus.IN_PROGRESS) is True
        assert task_manager.is_valid_transition(TaskStatus.DONE, TaskStatus.PENDING) is False
        assert task_manager.is_valid_transition(TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED) is True

    @pytest.mark.asyncio
    async def test_update_status_not_found(self, task_manager: TaskManager) -> None:
        """Test updating status of non-existent task raises error."""
        with pytest.raises(ValueError, match="Task not found"):
            await task_manager.update_status("nonexistent-id", TaskStatus.IN_PROGRESS)