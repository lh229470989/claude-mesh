"""MCP Server main entry point for team-bus-mcp."""

from __future__ import annotations

import asyncio
from typing import Any

from mcp.server import Server
from mcp.types import Tool, TextContent

from team_bus_mcp.mcp_server.context import get_context, ServerContext
from team_bus_mcp.mcp_server.tools.agent_tools import (
    register_agent,
    unregister_agent,
    prune_offline_agents,
    heartbeat,
    list_team,
    list_roles,
)
from team_bus_mcp.mcp_server.tools.message_tools import (
    send_message,
    check_inbox,
    wait_for_message,
    ack_message,
    reply,
)
from team_bus_mcp.mcp_server.tools.task_tools import (
    create_task,
    update_task,
    list_tasks,
)
from team_bus_mcp.mcp_server.tools.skill_tools import (
    list_skills,
    get_skill,
)
from team_bus_mcp.mcp_server.tools.schedule_tools import (
    list_schedules,
    create_schedule,
    delete_schedule,
)
from team_bus_mcp.mcp_server.tools.approval_tools import (
    request_approval,
    decide_approval,
    list_approvals,
)

APP_NAME = "team-bus-mcp"
APP_VERSION = "0.1.0"


server = Server(APP_NAME)


_SESSION_ID_PROP = {
    "type": "string",
    "description": "Optional MCP session ID. Omit after register_agent — this process is bound to one agent.",
}


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available tools."""
    return [
        Tool(
            name="register_agent",
            description=(
                "Register an agent with the team bus. After this call, the server "
                "process is bound to this agent and subsequent tool calls can omit "
                "session_id."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "agent_id": {"type": "string", "description": "Unique agent identifier"},
                    "session_name": {"type": "string", "description": "Human-readable session name"},
                    "role": {"type": "string", "description": "Agent role", "default": "agent"},
                    "session_id": _SESSION_ID_PROP,
                },
                "required": ["agent_id"],
            },
        ),
        Tool(
            name="unregister_agent",
            description=(
                "Unregister the current agent (or another agent by target_agent_id). "
                "By default marks OFFLINE; set hard_delete=true to remove the row."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "target_agent_id": {"type": "string", "description": "Agent to unregister (defaults to current agent)"},
                    "hard_delete": {"type": "boolean", "description": "Permanently delete the agent row", "default": False},
                },
            },
        ),
        Tool(
            name="prune_offline_agents",
            description="Hard-delete every offline agent. Pass keep[] to spare specific agent_ids.",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "keep": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Agent IDs to spare from deletion",
                    },
                },
            },
        ),
        Tool(
            name="heartbeat",
            description="Send heartbeat to maintain agent online status",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                },
            },
        ),
        Tool(
            name="send_message",
            description="Send a message to another agent or role",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "to_agent_id": {"type": "string", "description": "Target agent ID"},
                    "to_role": {"type": "string", "description": "Target role (picks one agent with this role)"},
                    "msg_type": {"type": "string", "description": "Message type", "default": "text"},
                    "content": {"type": "string", "description": "Message content"},
                    "subject": {"type": "string", "description": "Message subject"},
                    "session_id_thread": {"type": "string", "description": "Optional conversation/session thread ID for grouping related messages"},
                },
                "required": ["content"],
            },
        ),
        Tool(
            name="check_inbox",
            description="Check inbox for messages",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "unread_only": {"type": "boolean", "description": "Only show unread messages", "default": False},
                    "limit": {"type": "integer", "description": "Maximum messages to return", "default": 100},
                    "session_id_thread": {"type": "string", "description": "Optional thread ID to filter messages by"},
                },
            },
        ),
        Tool(
            name="wait_for_message",
            description="Wait for a message matching filter",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "msg_type": {"type": "string", "description": "Filter by message type"},
                    "from_agent_id": {"type": "string", "description": "Filter by sender agent ID"},
                    "timeout_sec": {"type": "number", "description": "Timeout in seconds", "default": 30.0},
                },
            },
        ),
        Tool(
            name="ack_message",
            description="Acknowledge a message as read",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "message_id": {"type": "string", "description": "Message ID to acknowledge"},
                },
                "required": ["message_id"],
            },
        ),
        Tool(
            name="reply",
            description="Reply to a message",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "to_message_id": {"type": "string", "description": "Original message ID to reply to"},
                    "content": {"type": "string", "description": "Reply content"},
                    "msg_type": {"type": "string", "description": "Message type", "default": "text"},
                },
                "required": ["to_message_id", "content"],
            },
        ),
        Tool(
            name="create_task",
            description="Create a new task",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "title": {"type": "string", "description": "Task title"},
                    "description": {"type": "string", "description": "Task description"},
                    "priority": {"type": "string", "description": "Task priority (low, medium, high, critical)", "default": "medium"},
                    "assignee_id": {"type": "string", "description": "Agent ID to assign to"},
                    "session_id_thread": {"type": "string", "description": "Optional conversation/session thread ID to associate the task with"},
                },
                "required": ["title"],
            },
        ),
        Tool(
            name="update_task",
            description="Update task status",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "task_id": {"type": "string", "description": "Task ID"},
                    "status": {"type": "string", "description": "New status (pending, in_progress, blocked, done, cancelled)"},
                },
                "required": ["task_id", "status"],
            },
        ),
        Tool(
            name="list_tasks",
            description="List tasks",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "status": {"type": "string", "description": "Filter by status"},
                    "assignee_id": {"type": "string", "description": "Filter by assignee"},
                    "session_id_thread": {"type": "string", "description": "Optional thread ID to filter tasks by"},
                    "limit": {"type": "integer", "description": "Maximum tasks to return", "default": 100},
                },
            },
        ),
        Tool(
            name="list_team",
            description="List all registered agents",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "online_only": {"type": "boolean", "description": "Only show online agents", "default": False},
                },
            },
        ),
        Tool(
            name="list_roles",
            description="List all available roles",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                },
            },
        ),
        Tool(
            name="list_skills",
            description="List capability packs (skills) usable by agents, optionally filtered by role",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "role": {"type": "string", "description": "Filter to skills applicable to this role"},
                },
            },
        ),
        Tool(
            name="get_skill",
            description="Get full skill details including instructions for an agent to follow",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "name": {"type": "string", "description": "Skill name"},
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="list_schedules",
            description="List recurring scheduled actions (interval-based)",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                },
            },
        ),
        Tool(
            name="create_schedule",
            description=(
                "Create a recurring action. action_type is 'create_task' or "
                "'send_message'; action_data is the payload (title/created_by, "
                "or from_agent_id/to_agent_id/content)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "name": {"type": "string", "description": "Human-readable schedule name"},
                    "interval_seconds": {"type": "integer", "description": "Repeat interval in seconds (>= 5)"},
                    "action_type": {"type": "string", "description": "'create_task' or 'send_message'"},
                    "action_data": {"type": "object", "description": "Payload passed to the action"},
                    "enabled": {"type": "boolean", "description": "Whether to start enabled", "default": True},
                },
                "required": ["name", "interval_seconds", "action_type", "action_data"],
            },
        ),
        Tool(
            name="delete_schedule",
            description="Delete a scheduled action by ID",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "schedule_id": {"type": "string", "description": "Schedule ID"},
                },
                "required": ["schedule_id"],
            },
        ),
        Tool(
            name="request_approval",
            description="Create a pending approval gate on a task; an agent with approver_role must decide",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "task_id": {"type": "string", "description": "Task ID to gate"},
                    "approver_role": {"type": "string", "description": "Role expected to approve"},
                    "reason": {"type": "string", "description": "Why approval is being requested"},
                },
                "required": ["task_id", "approver_role"],
            },
        ),
        Tool(
            name="decide_approval",
            description="Approve or reject a pending approval. Rejection moves the task to BLOCKED.",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "approval_id": {"type": "string", "description": "Approval ID"},
                    "approved": {"type": "boolean", "description": "true=approve, false=reject"},
                    "decided_by": {"type": "string", "description": "Decider identifier (defaults to current agent)"},
                    "reason": {"type": "string", "description": "Decision rationale"},
                },
                "required": ["approval_id", "approved"],
            },
        ),
        Tool(
            name="list_approvals",
            description="List approval gates, optionally filtered by status, role, or task",
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": _SESSION_ID_PROP,
                    "status": {"type": "string", "description": "Filter by 'pending'|'approved'|'rejected'"},
                    "approver_role": {"type": "string", "description": "Filter by approver role"},
                    "task_id": {"type": "string", "description": "Filter by task"},
                },
            },
        ),
    ]


def _require_registration(session_id: str) -> str:
    """Resolve the calling agent.

    Order: explicit session_id → process-bound agent. Raises if neither yields one.
    """
    ctx = get_context()
    agent_id = ctx.get_agent_id(session_id)
    if agent_id is None:
        raise PermissionError(
            "Agent not registered. Call register_agent first (this binds the server "
            "process to your agent_id; subsequent calls can omit session_id)."
        )
    return agent_id


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls."""
    ctx = get_context()
    session_id = arguments.get("session_id", "")

    if name == "register_agent":
        return await register_agent(ctx, arguments)
    elif name == "unregister_agent":
        agent_id = _require_registration(session_id)
        return await unregister_agent(ctx, agent_id, arguments)
    elif name == "prune_offline_agents":
        agent_id = _require_registration(session_id)
        return await prune_offline_agents(ctx, agent_id, arguments)
    elif name == "heartbeat":
        agent_id = _require_registration(session_id)
        return await heartbeat(ctx, agent_id)
    elif name == "send_message":
        agent_id = _require_registration(session_id)
        return await send_message(ctx, agent_id, arguments)
    elif name == "check_inbox":
        agent_id = _require_registration(session_id)
        return await check_inbox(ctx, agent_id, arguments)
    elif name == "wait_for_message":
        agent_id = _require_registration(session_id)
        return await wait_for_message(ctx, agent_id, arguments)
    elif name == "ack_message":
        agent_id = _require_registration(session_id)
        return await ack_message(ctx, agent_id, arguments)
    elif name == "reply":
        agent_id = _require_registration(session_id)
        return await reply(ctx, agent_id, arguments)
    elif name == "create_task":
        agent_id = _require_registration(session_id)
        return await create_task(ctx, agent_id, arguments)
    elif name == "update_task":
        agent_id = _require_registration(session_id)
        return await update_task(ctx, agent_id, arguments)
    elif name == "list_tasks":
        agent_id = _require_registration(session_id)
        return await list_tasks(ctx, agent_id, arguments)
    elif name == "list_team":
        agent_id = _require_registration(session_id)
        return await list_team(ctx, agent_id, arguments)
    elif name == "list_roles":
        agent_id = _require_registration(session_id)
        return await list_roles(ctx, agent_id, arguments)
    elif name == "list_skills":
        agent_id = _require_registration(session_id)
        return await list_skills(ctx, agent_id, arguments)
    elif name == "get_skill":
        agent_id = _require_registration(session_id)
        return await get_skill(ctx, agent_id, arguments)
    elif name == "list_schedules":
        agent_id = _require_registration(session_id)
        return await list_schedules(ctx, agent_id, arguments)
    elif name == "create_schedule":
        agent_id = _require_registration(session_id)
        return await create_schedule(ctx, agent_id, arguments)
    elif name == "delete_schedule":
        agent_id = _require_registration(session_id)
        return await delete_schedule(ctx, agent_id, arguments)
    elif name == "request_approval":
        agent_id = _require_registration(session_id)
        return await request_approval(ctx, agent_id, arguments)
    elif name == "decide_approval":
        agent_id = _require_registration(session_id)
        return await decide_approval(ctx, agent_id, arguments)
    elif name == "list_approvals":
        agent_id = _require_registration(session_id)
        return await list_approvals(ctx, agent_id, arguments)
    else:
        raise ValueError(f"Unknown tool: {name}")


async def main() -> None:
    """Main entry point for MCP server."""
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )
