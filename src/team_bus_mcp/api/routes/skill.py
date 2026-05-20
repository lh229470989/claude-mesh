"""Skill routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from team_bus_mcp.broker.skill_registry import SkillRegistry, ensure_initialized

router = APIRouter()


def _format_skill(skill) -> dict:
    return {
        "name": skill.name,
        "display_name": skill.display_name or skill.name,
        "icon": skill.icon,
        "description": skill.description,
        "instructions": skill.instructions,
        "inputs": skill.inputs,
        "applicable_roles": skill.applicable_roles,
    }


def _registry() -> SkillRegistry:
    reg = SkillRegistry()
    reg.load_all()
    return reg


@router.get("")
async def list_skills(role: str | None = None) -> dict:
    """List all available skills, optionally filtered by role compatibility."""
    await ensure_initialized()
    reg = _registry()
    skills = reg.applicable_for_role(role) if role else reg.list_skills()
    return {"skills": [_format_skill(s) for s in skills]}


@router.get("/{name}")
async def get_skill(name: str) -> dict:
    await ensure_initialized()
    reg = _registry()
    skill = reg.get(name)
    if skill is None:
        raise HTTPException(status_code=404, detail=f"Skill not found: {name}")
    return _format_skill(skill)
