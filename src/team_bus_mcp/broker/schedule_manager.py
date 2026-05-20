"""Schedule manager — fires recurring actions (create_task / send_message)
on an interval. Background worker checks the schedules table every 5s
and runs anything whose next_run_at has passed.

This is the MVP: interval-based scheduling, no cron expressions yet.
Cron support would replace the ``interval_seconds`` column with a
``cron_expression`` parser without changing the rest of the design.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

from ulid import new as ulid_new

from team_bus_mcp.broker.message_broker import get_message_broker
from team_bus_mcp.broker.task_manager import get_task_manager
from team_bus_mcp.storage.db import get_db
from team_bus_mcp.storage.models import TaskPriority


class ScheduleAction(str, Enum):
    CREATE_TASK = "create_task"
    SEND_MESSAGE = "send_message"


class ScheduleManager:
    """In-process worker + CRUD facade for the schedules table."""

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()
        self._poll_seconds = 5

    # --- CRUD ---------------------------------------------------------

    async def create(
        self,
        name: str,
        interval_seconds: int,
        action_type: str,
        action_data: dict[str, Any],
        enabled: bool = True,
    ) -> dict[str, Any]:
        if interval_seconds < 5:
            raise ValueError("interval_seconds must be >= 5")
        if action_type not in {a.value for a in ScheduleAction}:
            raise ValueError(f"unknown action_type: {action_type}")

        now = datetime.now(timezone.utc)
        sched = {
            "id": ulid_new().str,
            "name": name,
            "interval_seconds": interval_seconds,
            "action_type": action_type,
            "action_data": action_data,
            "enabled": enabled,
            "last_run_at": None,
            "next_run_at": (now + timedelta(seconds=interval_seconds)),
            "created_at": now,
        }
        async with get_db() as conn:
            await conn.execute(
                """INSERT INTO schedules
                   (id, name, interval_seconds, action_type, action_data,
                    enabled, last_run_at, next_run_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    sched["id"],
                    sched["name"],
                    sched["interval_seconds"],
                    sched["action_type"],
                    json.dumps(sched["action_data"]),
                    1 if enabled else 0,
                    None,
                    sched["next_run_at"].isoformat(),
                    sched["created_at"].isoformat(),
                ),
            )
            await conn.commit()
        return self._dump(sched)

    async def list_all(self) -> list[dict[str, Any]]:
        async with get_db() as conn:
            cursor = await conn.execute(
                "SELECT * FROM schedules ORDER BY created_at DESC"
            )
            rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    async def get(self, schedule_id: str) -> dict[str, Any] | None:
        async with get_db() as conn:
            cursor = await conn.execute(
                "SELECT * FROM schedules WHERE id = ?", (schedule_id,)
            )
            row = await cursor.fetchone()
        return self._row_to_dict(row) if row else None

    async def set_enabled(self, schedule_id: str, enabled: bool) -> bool:
        async with get_db() as conn:
            cursor = await conn.execute(
                "UPDATE schedules SET enabled = ? WHERE id = ?",
                (1 if enabled else 0, schedule_id),
            )
            await conn.commit()
        return cursor.rowcount > 0

    async def delete(self, schedule_id: str) -> bool:
        async with get_db() as conn:
            cursor = await conn.execute(
                "DELETE FROM schedules WHERE id = ?", (schedule_id,)
            )
            await conn.commit()
        return cursor.rowcount > 0

    # --- Worker -------------------------------------------------------

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=2.0)
            except asyncio.TimeoutError:
                self._task.cancel()
        self._task = None

    async def _run_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await self._tick()
            except Exception:
                # Worker must survive bad schedules; bad row is recorded
                # via next_run_at advance so it does not spam every tick.
                pass
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._poll_seconds)
            except asyncio.TimeoutError:
                continue

    async def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        async with get_db() as conn:
            cursor = await conn.execute(
                """SELECT * FROM schedules
                   WHERE enabled = 1 AND next_run_at <= ?
                   ORDER BY next_run_at ASC""",
                (now.isoformat(),),
            )
            due_rows = await cursor.fetchall()

            for row in due_rows:
                schedule = self._row_to_dict(row)
                try:
                    await self._fire(schedule)
                except Exception:
                    pass
                next_run = now + timedelta(seconds=schedule["interval_seconds"])
                await conn.execute(
                    "UPDATE schedules SET last_run_at = ?, next_run_at = ? WHERE id = ?",
                    (now.isoformat(), next_run.isoformat(), schedule["id"]),
                )
            await conn.commit()

    async def _fire(self, schedule: dict[str, Any]) -> None:
        action_type = schedule["action_type"]
        data = schedule["action_data"]

        if action_type == ScheduleAction.CREATE_TASK.value:
            manager = get_task_manager()
            priority = TaskPriority(data.get("priority", "medium"))
            await manager.create_task(
                title=data.get("title", schedule["name"]),
                created_by=data.get("created_by", "scheduler"),
                description=data.get("description"),
                priority=priority,
                assignee_id=data.get("assignee_id"),
                session_id=data.get("session_id"),
            )
        elif action_type == ScheduleAction.SEND_MESSAGE.value:
            broker = get_message_broker()
            await broker.send(
                from_agent_id=data.get("from_agent_id", "scheduler"),
                to_agent_id=data.get("to_agent_id"),
                to_role=data.get("to_role"),
                content=data.get("content", ""),
                msg_type=data.get("msg_type", "text"),
                session_id=data.get("session_id"),
            )

    # --- Helpers ------------------------------------------------------

    @staticmethod
    def _row_to_dict(row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "interval_seconds": row["interval_seconds"],
            "action_type": row["action_type"],
            "action_data": json.loads(row["action_data"]),
            "enabled": bool(row["enabled"]),
            "last_run_at": datetime.fromisoformat(row["last_run_at"])
            if row["last_run_at"]
            else None,
            "next_run_at": datetime.fromisoformat(row["next_run_at"]),
            "created_at": datetime.fromisoformat(row["created_at"]),
        }

    @staticmethod
    def _dump(sched: dict[str, Any]) -> dict[str, Any]:
        out = dict(sched)
        for key in ("last_run_at", "next_run_at", "created_at"):
            value = out.get(key)
            if isinstance(value, datetime):
                out[key] = value.isoformat()
        return out


_manager_instance: ScheduleManager | None = None


def get_schedule_manager() -> ScheduleManager:
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = ScheduleManager()
    return _manager_instance
