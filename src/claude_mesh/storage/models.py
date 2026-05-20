"""Pydantic models for storage entities."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Agent running status."""

    ONLINE = "online"
    OFFLINE = "offline"
    AWAY = "away"


class TaskStatus(str, Enum):
    """Task status."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    """Task priority."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Agent(BaseModel):
    """Agent entity."""

    id: Annotated[str, Field(description="ULID identifier")]
    agent_id: Annotated[str, Field(description="Unique agent identifier from session")]
    session_name: Annotated[str | None, Field(default=None, description="Human-readable session name")]
    role: Annotated[str, Field(default="agent", description="Agent role")]
    status: Annotated[AgentStatus, Field(default=AgentStatus.OFFLINE)]
    last_heartbeat: Annotated[datetime, Field(description="Last heartbeat timestamp")]
    created_at: Annotated[datetime, Field(description="Creation timestamp")]

    model_config = {"use_enum_values": True}


class Message(BaseModel):
    """Message entity."""

    id: Annotated[str, Field(description="ULID identifier")]
    from_agent_id: Annotated[str, Field(description="Sender agent ID")]
    to_agent_id: Annotated[str | None, Field(default=None, description="Recipient agent ID (None for broadcast)")]
    content: Annotated[str, Field(description="Message content")]
    msg_type: Annotated[str, Field(default="text", description="Message type")]
    session_id: Annotated[str | None, Field(default=None, description="Optional session/thread identifier")]
    created_at: Annotated[datetime, Field(description="Creation timestamp")]


class Task(BaseModel):
    """Task entity."""

    id: Annotated[str, Field(description="ULID identifier")]
    title: Annotated[str, Field(description="Task title")]
    description: Annotated[str | None, Field(default=None)]
    status: Annotated[TaskStatus, Field(default=TaskStatus.PENDING)]
    priority: Annotated[TaskPriority, Field(default=TaskPriority.MEDIUM)]
    assignee_id: Annotated[str | None, Field(default=None, description="Assigned agent ID")]
    created_by: Annotated[str, Field(description="Creator agent ID")]
    session_id: Annotated[str | None, Field(default=None, description="Optional session/thread identifier")]
    created_at: Annotated[datetime, Field(description="Creation timestamp")]
    updated_at: Annotated[datetime, Field(description="Last update timestamp")]
    completed_at: Annotated[datetime | None, Field(default=None)]

    model_config = {"use_enum_values": True}