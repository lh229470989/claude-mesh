"""Pydantic model for Role."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class SubscriptionRule(BaseModel):
    """Subscription rule for message routing."""

    msg_type: Annotated[str, Field(description="Message type to subscribe to")]
    pattern: Annotated[str | None, Field(default=None, description="Optional pattern match")]


HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class Role(BaseModel):
    """Role definition model."""

    name: Annotated[str, Field(description="Unique role name")]
    icon: Annotated[str, Field(description="Emoji icon for the role")]
    color: Annotated[str, Field(description="Hex color code for the role")]
    description: Annotated[str, Field(description="Role description")]
    system_prompt_hint: Annotated[str, Field(description="Hint for system prompt generation")]
    subscription_rules: Annotated[list[SubscriptionRule], Field(description="Message subscription rules")]
    onboarding_prompt: Annotated[str, Field(description="Recommended onboarding prompt")]

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str) -> str:
        """Validate that color is a valid hex color code."""
        if not HEX_COLOR_PATTERN.match(v):
            raise ValueError("Color must be a valid hex color code (e.g., #FF5733)")
        return v

    model_config = {"extra": "forbid"}