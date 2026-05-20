"""Approval routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from team_bus_mcp.broker.approval_manager import get_approval_manager

router = APIRouter()


@router.post("")
async def request_approval(task_id: str, approver_role: str, reason: str | None = None) -> dict:
    """Create a pending approval against a task."""
    manager = get_approval_manager()
    try:
        return await manager.request(task_id, approver_role, reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("")
async def list_approvals(
    status: str | None = None,
    approver_role: str | None = None,
    task_id: str | None = None,
) -> dict:
    manager = get_approval_manager()
    return {
        "approvals": await manager.list(
            status=status, approver_role=approver_role, task_id=task_id
        )
    }


@router.get("/{approval_id}")
async def get_approval(approval_id: str) -> dict:
    manager = get_approval_manager()
    approval = await manager.get(approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    return approval


@router.post("/{approval_id}/decide")
async def decide_approval(
    approval_id: str,
    approved: bool,
    decided_by: str,
    reason: str | None = None,
) -> dict:
    manager = get_approval_manager()
    try:
        return await manager.decide(approval_id, approved, decided_by, reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
