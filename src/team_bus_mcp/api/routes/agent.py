"""Agent/Team routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from team_bus_mcp.broker.agent_registry import get_agent_registry
from team_bus_mcp.storage.models import AgentStatus

router = APIRouter()


@router.get("")
async def list_team(online_only: bool = False) -> dict:
    """List all registered agents."""
    registry = get_agent_registry()

    if online_only:
        agents = await registry.list_online_agents()
    else:
        agents = await registry.list_agents()

    return {
        "agents": [
            {
                "id": a.id,
                "agent_id": a.agent_id,
                "session_name": a.session_name,
                "role": a.role,
                "status": a.status.value if hasattr(a.status, 'value') else a.status,
                "last_heartbeat": a.last_heartbeat.isoformat() if hasattr(a.last_heartbeat, 'isoformat') else str(a.last_heartbeat),
                "created_at": a.created_at.isoformat() if hasattr(a.created_at, 'isoformat') else str(a.created_at),
            }
            for a in agents
        ]
    }


@router.get("/{agent_id}")
async def get_agent(agent_id: str) -> dict:
    """Get a specific agent."""
    registry = get_agent_registry()
    agent = await registry.get_agent(agent_id)

    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    return {
        "id": agent.id,
        "agent_id": agent.agent_id,
        "session_name": agent.session_name,
        "role": agent.role,
        "status": agent.status.value if hasattr(agent.status, 'value') else agent.status,
        "last_heartbeat": agent.last_heartbeat.isoformat() if hasattr(agent.last_heartbeat, 'isoformat') else str(agent.last_heartbeat),
        "created_at": agent.created_at.isoformat() if hasattr(agent.created_at, 'isoformat') else str(agent.created_at),
    }


@router.post("/{agent_id}/heartbeat")
async def heartbeat(agent_id: str) -> dict:
    """Send heartbeat for an agent."""
    registry = get_agent_registry()
    success = await registry.heartbeat(agent_id)

    if not success:
        raise HTTPException(status_code=404, detail="Agent not found")

    return {"status": "ok", "message": "Heartbeat received"}


@router.post("/register")
async def register_agent(
    agent_id: str,
    session_name: str | None = None,
    role: str = "agent",
) -> dict:
    """Register a new agent."""
    registry = get_agent_registry()
    agent = await registry.register(
        agent_id=agent_id,
        session_name=session_name,
        role=role,
    )

    return {
        "id": agent.id,
        "agent_id": agent.agent_id,
        "session_name": agent.session_name,
        "role": agent.role,
        "status": agent.status.value if hasattr(agent.status, 'value') else agent.status,
    }


@router.post("/{agent_id}/unregister")
async def unregister_agent(agent_id: str) -> dict:
    """Unregister an agent."""
    registry = get_agent_registry()
    success = await registry.unregister(agent_id)

    if not success:
        raise HTTPException(status_code=404, detail="Agent not found")

    return {"status": "ok", "message": f"Agent {agent_id} unregistered"}
