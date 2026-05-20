"""Approval-related MCP tools."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import TextContent

from team_bus_mcp.broker.approval_manager import get_approval_manager
from team_bus_mcp.mcp_server.context import ServerContext


async def request_approval(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_approval_manager()
    try:
        approval = await manager.request(
            task_id=arguments["task_id"],
            approver_role=arguments["approver_role"],
            reason=arguments.get("reason"),
        )
        return [TextContent(type="text", text=json.dumps(approval, ensure_ascii=False))]
    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]


async def decide_approval(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_approval_manager()
    try:
        approval = await manager.decide(
            approval_id=arguments["approval_id"],
            approved=bool(arguments["approved"]),
            decided_by=arguments.get("decided_by", agent_id),
            reason=arguments.get("reason"),
        )
        return [TextContent(type="text", text=json.dumps(approval, ensure_ascii=False))]
    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]


async def list_approvals(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    manager = get_approval_manager()
    approvals = await manager.list(
        status=arguments.get("status"),
        approver_role=arguments.get("approver_role"),
        task_id=arguments.get("task_id"),
    )
    return [
        TextContent(
            type="text",
            text=json.dumps({"approvals": approvals}, ensure_ascii=False),
        )
    ]
