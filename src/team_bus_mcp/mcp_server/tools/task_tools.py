"""Task-related MCP tools."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import TextContent

from team_bus_mcp.broker.task_manager import InvalidStateTransitionError
from team_bus_mcp.mcp_server.context import ServerContext
from team_bus_mcp.storage.models import TaskPriority, TaskStatus


def _format_task(task: Any) -> str:
    """Format a task for display."""
    return json.dumps({
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status.value if hasattr(task.status, 'value') else task.status,
        "priority": task.priority.value if hasattr(task.priority, 'value') else task.priority,
        "assignee_id": task.assignee_id,
        "created_by": task.created_by,
        "created_at": task.created_at.isoformat() if hasattr(task.created_at, 'isoformat') else str(task.created_at),
    })


async def create_task(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Create a new task."""
    title = arguments["title"]
    description = arguments.get("description")
    priority_str = arguments.get("priority", "medium")
    assignee_id = arguments.get("assignee_id")
    session_id = arguments.get("session_id_thread")

    try:
        priority = TaskPriority(priority_str)
    except ValueError:
        return [TextContent(type="text", text=f"Invalid priority: {priority_str}. Use low, medium, high, or critical.")]

    try:
        task = await ctx._task_manager.create_task(
            title=title,
            description=description,
            created_by=agent_id,
            priority=priority,
            assignee_id=assignee_id,
            session_id=session_id,
        )
        return [TextContent(type="text", text=f"Task created: {_format_task(task)}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error creating task: {e}")]


async def update_task(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Update task status."""
    task_id = arguments["task_id"]
    status_str = arguments["status"]

    try:
        new_status = TaskStatus(status_str)
    except ValueError:
        return [TextContent(type="text", text=f"Invalid status: {status_str}.")]

    try:
        task = await ctx._task_manager.update_status(task_id, new_status)
        return [TextContent(type="text", text=f"Task updated: {_format_task(task)}")]
    except InvalidStateTransitionError as e:
        return [TextContent(type="text", text=f"Invalid state transition: {e}")]
    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]


async def list_tasks(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """List tasks."""
    status_str = arguments.get("status")
    assignee_id = arguments.get("assignee_id")
    session_id = arguments.get("session_id_thread")
    limit = arguments.get("limit", 100)

    status = None
    if status_str:
        try:
            status = TaskStatus(status_str)
        except ValueError:
            return [TextContent(type="text", text=f"Invalid status: {status_str}")]

    try:
        tasks = await ctx._task_manager.list_tasks(
            status=status,
            assignee_id=assignee_id,
            limit=limit,
            session_id=session_id,
        )

        if not tasks:
            return [TextContent(type="text", text="No tasks found")]

        lines = [f"Tasks ({len(tasks)}):"]
        for task in tasks:
            lines.append(f"  - [{task.id}] {task.title} ({task.status})")

        return [TextContent(type="text", text="\n".join(lines))]
    except Exception as e:
        return [TextContent(type="text", text=f"Error listing tasks: {e}")]
