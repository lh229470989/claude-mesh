"""Agent-related MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.types import TextContent

from team_bus_mcp.mcp_server.context import ServerContext


async def register_agent(ctx: ServerContext, arguments: dict[str, Any]) -> list[TextContent]:
    """Register an agent with the team bus and bind this server process to it."""
    agent_id = arguments["agent_id"]
    session_name = arguments.get("session_name")
    role = arguments.get("role", "agent")
    session_id = arguments.get("session_id") or agent_id

    await ctx._agent_registry.register(
        agent_id=agent_id,
        session_name=session_name,
        role=role,
    )

    ctx.bind_agent(agent_id, session_id=session_id)

    return [
        TextContent(
            type="text",
            text=(
                f"Registered agent {agent_id} (role={role}). "
                f"Subsequent tool calls can omit session_id; this process is now bound to {agent_id}."
            ),
        )
    ]


async def unregister_agent(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Unregister an agent (offline by default, hard-delete on request).

    By default unregisters the currently-bound agent. Pass ``target_agent_id``
    to act on a different agent (admin use). When ``hard_delete`` is true the
    DB row is removed; otherwise the agent is just marked OFFLINE so its
    history (messages, tasks) remains queryable.
    """
    target = arguments.get("target_agent_id") or agent_id
    hard_delete = bool(arguments.get("hard_delete", False))

    if hard_delete:
        ok = await ctx._agent_registry.delete(target)
        verb = "Deleted"
    else:
        ok = await ctx._agent_registry.unregister(target)
        verb = "Marked offline"

    if not ok:
        return [TextContent(type="text", text=f"Agent {target} not found")]

    if target == ctx.current_agent_id:
        ctx.clear_binding()

    return [TextContent(type="text", text=f"{verb}: {target}")]


async def prune_offline_agents(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Hard-delete all offline agents.

    Useful for cleaning out stale test/registration rows. ``keep`` is an
    optional list of agent_ids to spare. The currently-bound agent is always
    spared even if somehow listed as offline.
    """
    keep = set(arguments.get("keep") or [])
    if ctx.current_agent_id:
        keep.add(ctx.current_agent_id)

    agents = await ctx._agent_registry.list_agents()
    deleted: list[str] = []
    for agent in agents:
        if agent.status == "online":
            continue
        if agent.agent_id in keep:
            continue
        if await ctx._agent_registry.delete(agent.agent_id):
            deleted.append(agent.agent_id)

    if not deleted:
        return [TextContent(type="text", text="No offline agents to prune")]
    return [TextContent(type="text", text=f"Pruned {len(deleted)} offline agent(s): {', '.join(deleted)}")]


async def heartbeat(ctx: ServerContext, agent_id: str) -> list[TextContent]:
    """Send heartbeat to maintain agent online status."""
    success = await ctx._agent_registry.heartbeat(agent_id)
    if success:
        return [TextContent(type="text", text="Heartbeat received")]
    return [TextContent(type="text", text="Heartbeat failed - agent not found")]


async def list_team(ctx: ServerContext, agent_id: str, arguments: dict[str, Any]) -> list[TextContent]:
    """List all registered agents."""
    online_only = arguments.get("online_only", False)

    if online_only:
        agents = await ctx._agent_registry.list_online_agents()
    else:
        agents = await ctx._agent_registry.list_agents()

    if not agents:
        return [TextContent(type="text", text="No agents registered")]

    lines = ["Registered agents:"]
    for agent in agents:
        status = "ONLINE" if agent.status == "online" else "OFFLINE"
        lines.append(f"  - {agent.agent_id} ({agent.role}) [{status}]")

    return [TextContent(type="text", text="\n".join(lines))]


async def list_roles(ctx: ServerContext, agent_id: str, arguments: dict[str, Any]) -> list[TextContent]:
    """List all available roles."""
    roles = ctx._role_registry.list_roles()

    if not roles:
        return [TextContent(type="text", text="No roles defined")]

    lines = ["Available roles:"]
    for role in roles:
        lines.append(f"  - {role.icon} {role.name}: {role.description}")

    return [TextContent(type="text", text="\n".join(lines))]
