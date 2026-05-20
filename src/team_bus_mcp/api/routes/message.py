"""Message routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException

from team_bus_mcp.broker.message_broker import get_message_broker

router = APIRouter()


@router.get("")
async def list_messages(
    agent_id: Optional[str] = None,
    unread_only: bool = False,
    limit: int = 100,
    session_id: Optional[str] = None,
) -> dict:
    """List messages for an agent, or all messages if no agent_id specified."""
    broker = get_message_broker()

    if agent_id:
        messages = await broker.check_inbox(
            agent_id=agent_id,
            unread_only=unread_only,
            limit=limit,
            session_id=session_id,
        )
    else:
        # For dashboard: get recent messages across all agents
        messages = await broker.list_recent(limit=limit, session_id=session_id)

    return {
        "messages": [
            {
                "id": m.id,
                "from_agent_id": m.from_agent_id,
                "to_agent_id": m.to_agent_id,
                "content": m.content,
                "msg_type": m.msg_type,
                "session_id": m.session_id,
                "created_at": m.created_at.isoformat() if hasattr(m.created_at, 'isoformat') else str(m.created_at),
            }
            for m in messages
        ],
        "has_more": False
    }


@router.get("/broadcasts")
async def list_broadcasts(limit: int = 100) -> dict:
    """List broadcast messages."""
    broker = get_message_broker()
    messages = await broker.list_broadcasts(limit=limit)

    return {
        "messages": [
            {
                "id": m.id,
                "from_agent_id": m.from_agent_id,
                "to_agent_id": m.to_agent_id,
                "content": m.content,
                "msg_type": m.msg_type,
                "created_at": m.created_at.isoformat() if hasattr(m.created_at, 'isoformat') else str(m.created_at),
            }
            for m in messages
        ]
    }


@router.get("/{message_id}")
async def get_message(message_id: str) -> dict:
    """Get a specific message."""
    broker = get_message_broker()
    message = await broker.check_inbox(message_id, limit=1)

    if not message:
        raise HTTPException(status_code=404, detail="Message not found")

    m = message[0]
    return {
        "id": m.id,
        "from_agent_id": m.from_agent_id,
        "to_agent_id": m.to_agent_id,
        "content": m.content,
        "msg_type": m.msg_type,
        "created_at": m.created_at.isoformat() if hasattr(m.created_at, 'isoformat') else str(m.created_at),
    }


@router.post("/send")
async def send_message(
    from_agent_id: str,
    content: str,
    to_agent_id: str | None = None,
    to_role: str | None = None,
    msg_type: str = "text",
    session_id: str | None = None,
) -> dict:
    """Send a message."""
    broker = get_message_broker()

    if not to_agent_id and not to_role:
        raise HTTPException(status_code=400, detail="Must specify to_agent_id or to_role")

    try:
        message = await broker.send(
            from_agent_id=from_agent_id,
            to_agent_id=to_agent_id,
            to_role=to_role,
            msg_type=msg_type,
            content=content,
            session_id=session_id,
        )
        return {
            "id": message.id,
            "from_agent_id": message.from_agent_id,
            "to_agent_id": message.to_agent_id,
            "content": message.content,
            "msg_type": message.msg_type,
            "session_id": message.session_id,
            "created_at": message.created_at.isoformat() if hasattr(message.created_at, 'isoformat') else str(message.created_at),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{message_id}/ack")
async def ack_message(message_id: str, agent_id: str) -> dict:
    """Acknowledge a message."""
    broker = get_message_broker()
    success = await broker.ack(agent_id, message_id)

    if not success:
        raise HTTPException(status_code=404, detail="Message not found or not for this agent")

    return {"status": "ok", "message": f"Message {message_id} acknowledged"}


@router.get("/{message_id}/unread-count")
async def get_unread_count(agent_id: str) -> dict:
    """Get unread message count for an agent."""
    broker = get_message_broker()
    count = await broker.get_unread_count(agent_id)
    return {"unread_count": count}
