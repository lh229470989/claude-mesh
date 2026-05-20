"""Role routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from team_bus_mcp.broker.role_registry import RoleRegistry

router = APIRouter()


def _format_role(role) -> dict:
    """Format a role for response."""
    return {
        "name": role.name,
        "icon": role.icon,
        "color": role.color,
        "description": role.description,
        "system_prompt_hint": role.system_prompt_hint,
        "subscription_rules": [
            {"msg_type": r.msg_type, "pattern": r.pattern}
            for r in role.subscription_rules
        ],
        "onboarding_prompt": role.onboarding_prompt,
    }


def get_role_registry() -> RoleRegistry:
    """Get role registry instance."""
    registry = RoleRegistry()
    registry.load_all()
    return registry


@router.get("")
async def list_roles() -> dict:
    """List all available roles."""
    registry = get_role_registry()
    roles = registry.list_roles()
    return {"roles": [_format_role(r) for r in roles]}


@router.get("/{role_name}")
async def get_role(role_name: str) -> dict:
    """Get a specific role."""
    registry = get_role_registry()
    role = registry.get(role_name)

    if role is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Role not found: {role_name}")

    return _format_role(role)
