"""Schedule-related MCP tools."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from mcp.types import TextContent

from team_bus_mcp.broker.schedule_manager import get_schedule_manager
from team_bus_mcp.mcp_server.context import ServerContext


def _format(s: dict[str, Any]) -> dict[str, Any]:
    out = dict(s)
    for key in ("last_run_at", "next_run_at", "created_at"):
        value = out.get(key)
        if isinstance(value, datetime):
            out[key] = value.isoformat()
    return out


async def list_schedules(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_schedule_manager()
    schedules = await manager.list_all()
    payload = {"schedules": [_format(s) for s in schedules]}
    return [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]


async def create_schedule(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_schedule_manager()
    try:
        sched = await manager.create(
            name=arguments["name"],
            interval_seconds=int(arguments["interval_seconds"]),
            action_type=arguments["action_type"],
            action_data=arguments["action_data"],
            enabled=bool(arguments.get("enabled", True)),
        )
        return [TextContent(type="text", text=json.dumps(_format(sched), ensure_ascii=False))]
    except (ValueError, KeyError) as e:
        return [TextContent(type="text", text=f"Error: {e}")]


async def delete_schedule(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_schedule_manager()
    schedule_id = arguments["schedule_id"]
    if await manager.delete(schedule_id):
        return [TextContent(type="text", text=f"Schedule {schedule_id} deleted")]
    return [TextContent(type="text", text=f"Schedule not found: {schedule_id}")]
