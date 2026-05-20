"""Task manager with state machine for task lifecycle management."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine

from team_bus_mcp.broker.events import EventEmitter, EventType, create_event
from team_bus_mcp.broker.message_broker import MessageBroker, get_message_broker
from team_bus_mcp.storage.db import get_db
from team_bus_mcp.storage.models import Task, TaskPriority, TaskStatus
from team_bus_mcp.storage.repo import TaskRepo


class InvalidStateTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""

    pass


TASK_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.PENDING: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {TaskStatus.DONE, TaskStatus.BLOCKED, TaskStatus.CANCELLED},
    TaskStatus.BLOCKED: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.DONE: set(),
    TaskStatus.CANCELLED: {TaskStatus.PENDING},
}


@dataclass
class TaskEvent:
    """Task event data."""

    task_id: str
    old_status: TaskStatus
    new_status: TaskStatus
    timestamp: datetime


TaskEventHandler = Callable[[TaskEvent], Coroutine[Any, Any, None]]


class TaskManager:
    """Manager for task lifecycle and state transitions."""

    def __init__(
        self,
        message_broker: MessageBroker | None = None,
    ) -> None:
        self._broker = message_broker or get_message_broker()
        self._emitter = EventEmitter()

    async def create_task(
        self,
        title: str,
        created_by: str,
        description: str | None = None,
        priority: TaskPriority = TaskPriority.MEDIUM,
        assignee_id: str | None = None,
        session_id: str | None = None,
    ) -> Task:
        """Create a new task."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            task = await repo.create(
                title=title,
                description=description,
                created_by=created_by,
                priority=priority,
                assignee_id=assignee_id,
                session_id=session_id,
            )

        await self._emit_task_event(
            task_id=task.id,
            old_status=TaskStatus.PENDING,
            new_status=TaskStatus.PENDING,
        )

        return task

    async def get_task(self, task_id: str) -> Task | None:
        """Get a task by ID."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            return await repo.get_by_id(task_id)

    async def list_tasks(
        self,
        status: TaskStatus | None = None,
        assignee_id: str | None = None,
        limit: int = 100,
        session_id: str | None = None,
    ) -> list[Task]:
        """List tasks, optionally filtered by status, assignee, or session."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            if status is not None:
                return await repo.list_by_status(status, limit=limit, session_id=session_id)
            if assignee_id is not None:
                return await repo.list_by_assignee(assignee_id, limit=limit, session_id=session_id)
            return await repo.list_all(limit=limit, session_id=session_id)

    async def update_status(self, task_id: str, new_status: TaskStatus) -> Task:
        """Update task status with state machine validation."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            task = await repo.get_by_id(task_id)
            if task is None:
                raise ValueError(f"Task not found: {task_id}")

            old_status_str = task.status if isinstance(task.status, str) else task.status.value
            old_status = TaskStatus(old_status_str)
            new_status_str = new_status.value if isinstance(new_status, TaskStatus) else new_status

            allowed = TASK_TRANSITIONS.get(old_status, set())
            if new_status not in allowed:
                raise InvalidStateTransitionError(
                    f"Cannot transition from {old_status_str} to {new_status_str}"
                )

            await repo.update_status(task_id, new_status)
            updated_task = await repo.get_by_id(task_id)

        if updated_task:
            updated_status_str = updated_task.status if isinstance(updated_task.status, str) else updated_task.status.value
            await self._emit_task_event(
                task_id=task_id,
                old_status=old_status,
                new_status=new_status,
            )

            await self._broker.send(
                from_agent_id="system",
                to_agent_id=None,
                msg_type="task_status_changed",
                content=f"Task '{updated_task.title}' status changed from {old_status_str} to {updated_status_str}",
            )

        return updated_task or task

    async def assign_task(self, task_id: str, assignee_id: str | None) -> Task:
        """Assign a task to an agent."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            await repo.assign(task_id, assignee_id)
            task = await repo.get_by_id(task_id)

        if task:
            await self._broker.send(
                from_agent_id="system",
                to_agent_id=assignee_id,
                msg_type="task_assigned",
                content=f"Task '{task.title}' assigned to you",
            )

        return task

    async def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        async with get_db() as conn:
            repo = TaskRepo(conn)
            return await repo.delete(task_id)

    async def _emit_task_event(
        self,
        task_id: str,
        old_status: TaskStatus,
        new_status: TaskStatus,
    ) -> None:
        """Emit a task event."""
        event = TaskEvent(
            task_id=task_id,
            old_status=old_status,
            new_status=new_status,
            timestamp=datetime.now(timezone.utc),
        )
        await self._emitter.emit(
            create_event(
                EventType.MESSAGE_SENT,
                {"task_event": event},
            )
        )

    def on_task_event(
        self,
        handler: Callable[[TaskEvent], Coroutine[Any, Any, None]],
    ) -> None:
        """Register a handler for task events."""

        async def wrapper(event_data: Any) -> None:
            task_event = event_data.data.get("task_event")
            if task_event:
                await handler(task_event)

        self._emitter.on(EventType.MESSAGE_SENT, wrapper)

    def is_valid_transition(self, from_status: TaskStatus, to_status: TaskStatus) -> bool:
        """Check if a state transition is valid."""
        return to_status in TASK_TRANSITIONS.get(from_status, set())


_task_manager_instance: TaskManager | None = None


def get_task_manager() -> TaskManager:
    """Get the global task manager instance."""
    global _task_manager_instance
    if _task_manager_instance is None:
        _task_manager_instance = TaskManager()
    return _task_manager_instance