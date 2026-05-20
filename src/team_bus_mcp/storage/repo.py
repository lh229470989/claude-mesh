"""Repository layer for database operations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import aiosqlite
from ulid import new as ulid_new

from team_bus_mcp.storage.models import Agent, AgentStatus, Message, Task, TaskPriority, TaskStatus


class BaseRepo:
    """Base repository with common functionality."""

    def __init__(self, conn: aiosqlite.Connection) -> None:
        self.conn = conn

    async def _execute(self, query: str, params: tuple[Any, ...] | dict[str, Any]) -> aiosqlite.Cursor:
        """Execute a query and commit."""
        cursor = await self.conn.execute(query, params)
        await self.conn.commit()
        return cursor


class AgentRepo(BaseRepo):
    """Repository for Agent entities."""

    async def create(
        self,
        agent_id: str,
        session_name: str | None = None,
        role: str = "agent",
    ) -> Agent:
        """Create a new agent."""
        now = datetime.now(timezone.utc)
        id_ = ulid_new().str
        await self._execute(
            """INSERT INTO agents (id, agent_id, session_name, role, status, last_heartbeat, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (id_, agent_id, session_name, role, AgentStatus.OFFLINE.value, now.isoformat(), now.isoformat()),
        )
        return Agent(
            id=id_,
            agent_id=agent_id,
            session_name=session_name,
            role=role,
            status=AgentStatus.OFFLINE,
            last_heartbeat=now,
            created_at=now,
        )

    async def get_by_id(self, id_: str) -> Agent | None:
        """Get agent by ULID id."""
        cursor = await self.conn.execute(
            "SELECT * FROM agents WHERE id = ?", (id_,)
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_agent(row)

    async def get_by_agent_id(self, agent_id: str) -> Agent | None:
        """Get agent by agent_id."""
        cursor = await self.conn.execute(
            "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_agent(row)

    async def list_all(self) -> list[Agent]:
        """List all agents."""
        cursor = await self.conn.execute("SELECT * FROM agents ORDER BY created_at DESC")
        rows = await cursor.fetchall()
        return [self._row_to_agent(row) for row in rows]

    async def update_status(self, agent_id: str, status: AgentStatus) -> bool:
        """Update agent status."""
        now = datetime.now(timezone.utc).isoformat()
        cursor = await self._execute(
            "UPDATE agents SET status = ?, last_heartbeat = ? WHERE agent_id = ?",
            (status.value, now, agent_id),
        )
        return cursor.rowcount > 0

    async def heartbeat(self, agent_id: str) -> bool:
        """Update agent heartbeat timestamp."""
        now = datetime.now(timezone.utc).isoformat()
        cursor = await self._execute(
            "UPDATE agents SET last_heartbeat = ?, status = ? WHERE agent_id = ?",
            (now, AgentStatus.ONLINE.value, agent_id),
        )
        return cursor.rowcount > 0

    async def delete(self, agent_id: str) -> bool:
        """Delete an agent."""
        cursor = await self._execute(
            "DELETE FROM agents WHERE agent_id = ?", (agent_id,)
        )
        return cursor.rowcount > 0

    def _row_to_agent(self, row: aiosqlite.Row) -> Agent:
        """Convert database row to Agent model."""
        return Agent(
            id=row["id"],
            agent_id=row["agent_id"],
            session_name=row["session_name"],
            role=row["role"],
            status=AgentStatus(row["status"]),
            last_heartbeat=datetime.fromisoformat(row["last_heartbeat"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )


class MessageRepo(BaseRepo):
    """Repository for Message entities."""

    async def create(
        self,
        from_agent_id: str,
        content: str,
        to_agent_id: str | None = None,
        msg_type: str = "text",
        session_id: str | None = None,
    ) -> Message:
        """Create a new message."""
        now = datetime.now(timezone.utc)
        id_ = ulid_new().str
        await self._execute(
            """INSERT INTO messages (id, from_agent_id, to_agent_id, content, msg_type, session_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (id_, from_agent_id, to_agent_id, content, msg_type, session_id, now.isoformat()),
        )
        return Message(
            id=id_,
            from_agent_id=from_agent_id,
            to_agent_id=to_agent_id,
            content=content,
            msg_type=msg_type,
            session_id=session_id,
            created_at=now,
        )

    async def get_by_id(self, id_: str) -> Message | None:
        """Get message by ULID id."""
        cursor = await self.conn.execute(
            "SELECT * FROM messages WHERE id = ?", (id_,)
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_message(row)

    async def list_by_agent(
        self,
        agent_id: str,
        limit: int = 100,
        session_id: str | None = None,
    ) -> list[Message]:
        """List messages for an agent (sent or received)."""
        if session_id is None:
            cursor = await self.conn.execute(
                """SELECT * FROM messages
                   WHERE from_agent_id = ? OR to_agent_id = ? OR to_agent_id IS NULL
                   ORDER BY created_at DESC LIMIT ?""",
                (agent_id, agent_id, limit),
            )
        else:
            cursor = await self.conn.execute(
                """SELECT * FROM messages
                   WHERE (from_agent_id = ? OR to_agent_id = ? OR to_agent_id IS NULL)
                     AND session_id = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (agent_id, agent_id, session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_message(row) for row in rows]

    async def list_broadcasts(self, limit: int = 100, session_id: str | None = None) -> list[Message]:
        """List broadcast messages (to_agent_id IS NULL)."""
        if session_id is None:
            cursor = await self.conn.execute(
                "SELECT * FROM messages WHERE to_agent_id IS NULL ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT * FROM messages WHERE to_agent_id IS NULL AND session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_message(row) for row in rows]

    async def list_recent(self, limit: int = 100, session_id: str | None = None) -> list[Message]:
        """List recent messages across all agents (for dashboard)."""
        if session_id is None:
            cursor = await self.conn.execute(
                "SELECT * FROM messages ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_message(row) for row in rows]

    async def delete(self, id_: str) -> bool:
        """Delete a message."""
        cursor = await self._execute("DELETE FROM messages WHERE id = ?", (id_,))
        return cursor.rowcount > 0

    def _row_to_message(self, row: aiosqlite.Row) -> Message:
        """Convert database row to Message model."""
        return Message(
            id=row["id"],
            from_agent_id=row["from_agent_id"],
            to_agent_id=row["to_agent_id"],
            content=row["content"],
            msg_type=row["msg_type"],
            session_id=row["session_id"] if "session_id" in row.keys() else None,
            created_at=datetime.fromisoformat(row["created_at"]),
        )


class TaskRepo(BaseRepo):
    """Repository for Task entities."""

    async def create(
        self,
        title: str,
        created_by: str,
        description: str | None = None,
        priority: TaskPriority = TaskPriority.MEDIUM,
        assignee_id: str | None = None,
        session_id: str | None = None,
    ) -> Task:
        """Create a new task."""
        now = datetime.now(timezone.utc)
        id_ = ulid_new().str
        await self._execute(
            """INSERT INTO tasks (id, title, description, status, priority, assignee_id, created_by, session_id, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                id_,
                title,
                description,
                TaskStatus.PENDING.value,
                priority.value,
                assignee_id,
                created_by,
                session_id,
                now.isoformat(),
                now.isoformat(),
            ),
        )
        return Task(
            id=id_,
            title=title,
            description=description,
            status=TaskStatus.PENDING,
            priority=priority,
            assignee_id=assignee_id,
            created_by=created_by,
            session_id=session_id,
            created_at=now,
            updated_at=now,
        )

    async def get_by_id(self, id_: str) -> Task | None:
        """Get task by ULID id."""
        cursor = await self.conn.execute("SELECT * FROM tasks WHERE id = ?", (id_,))
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._row_to_task(row)

    async def list_all(self, limit: int = 100, session_id: str | None = None) -> list[Task]:
        """List all tasks."""
        if session_id is None:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        else:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    async def list_by_status(
        self, status: TaskStatus, limit: int = 100, session_id: str | None = None
    ) -> list[Task]:
        """List tasks by status."""
        if session_id is None:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status.value, limit),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks WHERE status = ? AND session_id = ? ORDER BY created_at DESC LIMIT ?",
                (status.value, session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    async def list_by_assignee(
        self, assignee_id: str, limit: int = 100, session_id: str | None = None
    ) -> list[Task]:
        """List tasks by assignee."""
        if session_id is None:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks WHERE assignee_id = ? ORDER BY created_at DESC LIMIT ?",
                (assignee_id, limit),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT * FROM tasks WHERE assignee_id = ? AND session_id = ? ORDER BY created_at DESC LIMIT ?",
                (assignee_id, session_id, limit),
            )
        rows = await cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    async def update_status(self, id_: str, status: TaskStatus) -> bool:
        """Update task status."""
        now = datetime.now(timezone.utc)
        completed_at = now.isoformat() if status == TaskStatus.DONE else None
        cursor = await self._execute(
            "UPDATE tasks SET status = ?, updated_at = ?, completed_at = ? WHERE id = ?",
            (status.value, now.isoformat(), completed_at, id_),
        )
        return cursor.rowcount > 0

    async def assign(self, id_: str, assignee_id: str | None) -> bool:
        """Assign task to an agent."""
        now = datetime.now(timezone.utc)
        cursor = await self._execute(
            "UPDATE tasks SET assignee_id = ?, updated_at = ? WHERE id = ?",
            (assignee_id, now.isoformat(), id_),
        )
        return cursor.rowcount > 0

    async def delete(self, id_: str) -> bool:
        """Delete a task."""
        cursor = await self._execute("DELETE FROM tasks WHERE id = ?", (id_,))
        return cursor.rowcount > 0

    def _row_to_task(self, row: aiosqlite.Row) -> Task:
        """Convert database row to Task model."""
        completed_at = None
        if row["completed_at"]:
            completed_at = datetime.fromisoformat(row["completed_at"])
        return Task(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            status=TaskStatus(row["status"]),
            priority=TaskPriority(row["priority"]),
            assignee_id=row["assignee_id"],
            created_by=row["created_by"],
            session_id=row["session_id"] if "session_id" in row.keys() else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            completed_at=completed_at,
        )