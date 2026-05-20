"""Approval gates — request review before a task proceeds.

An approval is a yes/no decision asked of an approver_role about a task.
Decisions are independent from the task state machine; on rejection the
manager moves the task to BLOCKED with the reason. On approval the task
is left unchanged so the caller decides when to start it.

A message is broadcast on request/decision so approver agents can react.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from ulid import new as ulid_new

from team_bus_mcp.broker.message_broker import get_message_broker
from team_bus_mcp.broker.task_manager import (
    InvalidStateTransitionError,
    get_task_manager,
)
from team_bus_mcp.storage.db import get_db
from team_bus_mcp.storage.models import TaskStatus


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ApprovalManager:
    """CRUD + decision flow for approvals."""

    async def request(
        self,
        task_id: str,
        approver_role: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Create a new pending approval for a task."""
        task = await get_task_manager().get_task(task_id)
        if task is None:
            raise ValueError(f"Task not found: {task_id}")

        now = datetime.now(timezone.utc)
        approval_id = ulid_new().str
        async with get_db() as conn:
            await conn.execute(
                """INSERT INTO approvals
                   (id, task_id, approver_role, status, reason,
                    decided_by, created_at, decided_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    approval_id,
                    task_id,
                    approver_role,
                    ApprovalStatus.PENDING.value,
                    reason,
                    None,
                    now.isoformat(),
                    None,
                ),
            )
            await conn.commit()

        broker = get_message_broker()
        try:
            await broker.send(
                from_agent_id="approval-system",
                to_role=approver_role,
                msg_type="approval_request",
                content=json.dumps(
                    {
                        "approval_id": approval_id,
                        "task_id": task_id,
                        "task_title": task.title,
                        "reason": reason,
                    }
                ),
                session_id=getattr(task, "session_id", None),
            )
        except ValueError:
            # No agent online with that role — approval still queues.
            pass

        return await self.get(approval_id)

    async def decide(
        self,
        approval_id: str,
        approved: bool,
        decided_by: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        approval = await self.get(approval_id)
        if approval is None:
            raise ValueError(f"Approval not found: {approval_id}")
        if approval["status"] != ApprovalStatus.PENDING.value:
            raise ValueError(
                f"Approval already decided: {approval['status']}"
            )

        new_status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
        now = datetime.now(timezone.utc)
        async with get_db() as conn:
            await conn.execute(
                """UPDATE approvals
                   SET status = ?, reason = COALESCE(?, reason),
                       decided_by = ?, decided_at = ?
                   WHERE id = ?""",
                (
                    new_status.value,
                    reason,
                    decided_by,
                    now.isoformat(),
                    approval_id,
                ),
            )
            await conn.commit()

        # Rejection forces the task to BLOCKED so callers cannot start it.
        if not approved:
            tm = get_task_manager()
            task = await tm.get_task(approval["task_id"])
            if task is not None:
                current_status = (
                    task.status if isinstance(task.status, str) else task.status.value
                )
                if current_status not in {
                    TaskStatus.BLOCKED.value,
                    TaskStatus.CANCELLED.value,
                    TaskStatus.DONE.value,
                }:
                    try:
                        await tm.update_status(task.id, TaskStatus.BLOCKED)
                    except InvalidStateTransitionError:
                        # Some terminal/initial states cannot transition to
                        # BLOCKED directly. Leave the task alone; the
                        # approval rejection is recorded so callers can see.
                        pass

        broker = get_message_broker()
        try:
            await broker.send(
                from_agent_id=decided_by,
                to_agent_id=None,  # broadcast
                msg_type="approval_decided",
                content=json.dumps(
                    {
                        "approval_id": approval_id,
                        "task_id": approval["task_id"],
                        "approved": approved,
                        "decided_by": decided_by,
                        "reason": reason,
                    }
                ),
            )
        except Exception:
            pass

        return await self.get(approval_id)

    async def get(self, approval_id: str) -> dict[str, Any] | None:
        async with get_db() as conn:
            cursor = await conn.execute(
                "SELECT * FROM approvals WHERE id = ?", (approval_id,)
            )
            row = await cursor.fetchone()
        return self._row_to_dict(row) if row else None

    async def list(
        self,
        status: str | None = None,
        approver_role: str | None = None,
        task_id: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        args: list[Any] = []
        if status:
            clauses.append("status = ?")
            args.append(status)
        if approver_role:
            clauses.append("approver_role = ?")
            args.append(approver_role)
        if task_id:
            clauses.append("task_id = ?")
            args.append(task_id)
        sql = "SELECT * FROM approvals"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY created_at DESC"
        async with get_db() as conn:
            cursor = await conn.execute(sql, tuple(args))
            rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "task_id": row["task_id"],
            "approver_role": row["approver_role"],
            "status": row["status"],
            "reason": row["reason"],
            "decided_by": row["decided_by"],
            "created_at": row["created_at"],
            "decided_at": row["decided_at"],
        }


_manager_instance: ApprovalManager | None = None


def get_approval_manager() -> ApprovalManager:
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = ApprovalManager()
    return _manager_instance
