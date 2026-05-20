"""Schedule routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from team_bus_mcp.broker.schedule_manager import get_schedule_manager

router = APIRouter()


class CreateScheduleRequest(BaseModel):
    name: str
    interval_seconds: int
    action_type: str
    action_data: dict[str, Any]
    enabled: bool = True


def _format(s: dict[str, Any]) -> dict[str, Any]:
    out = dict(s)
    for key in ("last_run_at", "next_run_at", "created_at"):
        value = out.get(key)
        if value is not None and not isinstance(value, str):
            out[key] = value.isoformat()
    return out


@router.get("")
async def list_schedules() -> dict:
    manager = get_schedule_manager()
    schedules = await manager.list_all()
    return {"schedules": [_format(s) for s in schedules]}


@router.post("")
async def create_schedule(req: CreateScheduleRequest) -> dict:
    manager = get_schedule_manager()
    try:
        return _format(
            await manager.create(
                name=req.name,
                interval_seconds=req.interval_seconds,
                action_type=req.action_type,
                action_data=req.action_data,
                enabled=req.enabled,
            )
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{schedule_id}")
async def get_schedule(schedule_id: str) -> dict:
    manager = get_schedule_manager()
    sched = await manager.get(schedule_id)
    if sched is None:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return _format(sched)


@router.patch("/{schedule_id}/enabled")
async def set_enabled(schedule_id: str, enabled: bool) -> dict:
    manager = get_schedule_manager()
    if not await manager.set_enabled(schedule_id, enabled):
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"status": "ok", "enabled": enabled}


@router.delete("/{schedule_id}")
async def delete_schedule(schedule_id: str) -> dict:
    manager = get_schedule_manager()
    if not await manager.delete(schedule_id):
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"status": "ok"}
