"""Skill model — a reusable capability pack that can be attached to a role.

Distinct from Role: a Role is "who" the agent is, a Skill is "what specialised
ability the agent can apply" (e.g. code-review, db-migration). Skills are
composable across roles.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field


class Skill(BaseModel):
    """A named capability that can be attached to roles or invoked directly."""

    name: Annotated[str, Field(description="Unique skill identifier (snake_case)")]
    display_name: Annotated[str | None, Field(default=None, description="Human-readable name")]
    icon: Annotated[str, Field(default="🛠", description="Icon (emoji)")]
    description: Annotated[str, Field(description="What this skill does")]
    instructions: Annotated[
        str,
        Field(
            default="",
            description="System-prompt content given to an agent that invokes this skill.",
        ),
    ]
    inputs: Annotated[
        list[str],
        Field(default_factory=list, description="Optional list of input parameter hints."),
    ]
    applicable_roles: Annotated[
        list[str],
        Field(
            default_factory=list,
            description="Roles that may use this skill. Empty list = any role.",
        ),
    ]
