"""Task routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from team_bus_mcp.broker.task_manager import get_task_manager, InvalidStateTransitionError
from team_bus_mcp.storage.models import TaskStatus

router = APIRouter()


def _format_task(task) -> dict:
    """Format a task for response."""
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status.value if hasattr(task.status, 'value') else task.status,
        "priority": task.priority.value if hasattr(task.priority, 'value') else task.priority,
        "assignee_id": task.assignee_id,
        "created_by": task.created_by,
        "session_id": getattr(task, "session_id", None),
        "created_at": task.created_at.isoformat() if hasattr(task.created_at, 'isoformat') else str(task.created_at),
        "updated_at": task.updated_at.isoformat() if hasattr(task.updated_at, 'isoformat') else str(task.updated_at),
        "completed_at": task.completed_at.isoformat() if task.completed_at and hasattr(task.completed_at, 'isoformat') else str(task.completed_at) if task.completed_at else None,
    }


@router.get("")
async def list_tasks(
    status: str | None = None,
    assignee_id: str | None = None,
    session_id: str | None = None,
    limit: int = 100,
) -> dict:
    """List tasks."""
    manager = get_task_manager()

    status_enum = None
    if status:
        try:
            status_enum = TaskStatus(status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    tasks = await manager.list_tasks(
        status=status_enum,
        assignee_id=assignee_id,
        limit=limit,
        session_id=session_id,
    )

    return {"tasks": [_format_task(t) for t in tasks]}


@router.get("/{task_id}")
async def get_task(task_id: str) -> dict:
    """Get a specific task."""
    manager = get_task_manager()
    task = await manager.get_task(task_id)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    return _format_task(task)


@router.post("")
async def create_task(
    title: str,
    created_by: str,
    description: str | None = None,
    priority: str = "medium",
    assignee_id: str | None = None,
    session_id: str | None = None,
) -> dict:
    """Create a new task."""
    from team_bus_mcp.storage.models import TaskPriority

    manager = get_task_manager()

    try:
        priority_enum = TaskPriority(priority)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid priority: {priority}")

    task = await manager.create_task(
        title=title,
        description=description,
        created_by=created_by,
        priority=priority_enum,
        assignee_id=assignee_id,
        session_id=session_id,
    )

    return _format_task(task)


@router.patch("/{task_id}/status")
async def update_task_status(task_id: str, status: str) -> dict:
    """Update task status."""
    manager = get_task_manager()

    try:
        status_enum = TaskStatus(status)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    try:
        task = await manager.update_status(task_id, status_enum)
        return _format_task(task)
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{task_id}/assign")
async def assign_task(task_id: str, assignee_id: str | None = None) -> dict:
    """Assign a task to an agent."""
    manager = get_task_manager()
    task = await manager.assign_task(task_id, assignee_id)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    return _format_task(task)


@router.delete("/{task_id}")
async def delete_task(task_id: str) -> dict:
    """Delete a task."""
    manager = get_task_manager()
    success = await manager.delete_task(task_id)

    if not success:
        raise HTTPException(status_code=404, detail="Task not found")

    return {"status": "ok", "message": f"Task {task_id} deleted"}
