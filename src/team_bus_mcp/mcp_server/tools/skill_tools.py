"""Skill-related MCP tools (read-only)."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import TextContent

from team_bus_mcp.broker.skill_registry import SkillRegistry, ensure_initialized
from team_bus_mcp.mcp_server.context import ServerContext


def _format_skill(skill: Any) -> dict[str, Any]:
    return {
        "name": skill.name,
        "display_name": skill.display_name or skill.name,
        "icon": skill.icon,
        "description": skill.description,
        "instructions": skill.instructions,
        "inputs": skill.inputs,
        "applicable_roles": skill.applicable_roles,
    }


async def _registry() -> SkillRegistry:
    await ensure_initialized()
    reg = SkillRegistry()
    reg.load_all()
    return reg


async def list_skills(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """List skills, optionally filtered by role compatibility."""
    role = arguments.get("role")
    reg = await _registry()
    skills = reg.applicable_for_role(role) if role else reg.list_skills()

    payload = {"skills": [_format_skill(s) for s in skills]}
    return [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]


async def get_skill(
    ctx: ServerContext,
    agent_id: str,
    arguments: dict[str, Any],
) -> list[TextContent]:
    """Get full details (incl. instructions) for one skill."""
    name = arguments["name"]
    reg = await _registry()
    skill = reg.get(name)
    if skill is None:
        return [TextContent(type="text", text=f"Skill not found: {name}")]
    return [
        TextContent(type="text", text=json.dumps(_format_skill(skill), ensure_ascii=False))
    ]
