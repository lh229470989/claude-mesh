"""Message-related MCP tools."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import TextContent

from team_bus_mcp.mcp_server.context import ServerContext


def _format_message(msg: Any) -> str:
    """Format a message for display."""
    return json.dumps({
        "id": msg.id,
        "from": msg.from_agent_id,
        "to": msg.to_agent_id,
        "type": msg.msg_type,
        "content": msg.content,
        "session_id": getattr(msg, "session_id", None),
        "created_at": msg.created_at.isoformat() if hasattr(msg.created_at, 'isoformat') else str(msg.created_at),
    })


async def send_message(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Send a message to another agent or role."""
    to_agent_id = arguments.get("to_agent_id")
    to_role = arguments.get("to_role")
    msg_type = arguments.get("msg_type", "text")
    content = arguments["content"]
    subject = arguments.get("subject")
    session_id = arguments.get("session_id_thread")

    if not to_agent_id and not to_role:
        return [TextContent(type="text", text="Error: Must specify to_agent_id or to_role")]

    try:
        message = await ctx._message_broker.send(
            from_agent_id=agent_id,
            to_agent_id=to_agent_id,
            to_role=to_role,
            msg_type=msg_type,
            content=content,
            subject=subject,
            session_id=session_id,
        )
        return [TextContent(type="text", text=f"Message sent: {_format_message(message)}")]
    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]


async def check_inbox(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Check inbox for messages."""
    unread_only = arguments.get("unread_only", False)
    limit = arguments.get("limit", 100)
    session_id = arguments.get("session_id_thread")

    messages = await ctx._message_broker.check_inbox(
        agent_id=agent_id,
        unread_only=unread_only,
        limit=limit,
        session_id=session_id,
    )

    if not messages:
        return [TextContent(type="text", text="No messages in inbox")]

    lines = [f"Messages ({len(messages)}):"]
    for msg in messages:
        lines.append(f"  - [{msg.id}] from {msg.from_agent_id}: {msg.content[:50]}...")

    return [TextContent(type="text", text="\n".join(lines))]


async def wait_for_message(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Wait for a message matching filter."""
    msg_type = arguments.get("msg_type")
    from_agent_id = arguments.get("from_agent_id")
    timeout_sec = arguments.get("timeout_sec", 30.0)

    def make_filter(msg: Any) -> bool:
        if msg_type and msg.msg_type != msg_type:
            return False
        if from_agent_id and msg.from_agent_id != from_agent_id:
            return False
        return True

    message = await ctx._message_broker.wait(
        agent_id=agent_id,
        filter_func=make_filter,
        timeout_sec=timeout_sec,
    )

    if message is None:
        return [TextContent(type="text", text="Timed out waiting for message")]
    return [TextContent(type="text", text=f"Received: {_format_message(message)}")]


async def ack_message(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Acknowledge a message as read."""
    message_id = arguments["message_id"]

    success = await ctx._message_broker.ack(agent_id, message_id)
    if success:
        return [TextContent(type="text", text=f"Acknowledged message {message_id}")]
    return [TextContent(type="text", text=f"Failed to acknowledge message {message_id}")]


async def reply(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Reply to a message."""
    to_message_id = arguments["to_message_id"]
    content = arguments["content"]
    msg_type = arguments.get("msg_type", "text")

    inbox = await ctx._message_broker.check_inbox(agent_id, limit=1000)
    original = None
    for msg in inbox:
        if msg.id == to_message_id:
            original = msg
            break

    if original is None:
        return [TextContent(type="text", text=f"Original message {to_message_id} not found")]

    target_agent_id = original.from_agent_id

    try:
        message = await ctx._message_broker.send(
            from_agent_id=agent_id,
            to_agent_id=target_agent_id,
            msg_type=msg_type,
            content=content,
        )
        return [TextContent(type="text", text=f"Reply sent: {_format_message(message)}")]
    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]
