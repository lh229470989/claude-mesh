"""Skill registry — mirrors RoleRegistry but for capability packs.

Skills live under ~/.team-bus/skills/ as one yaml file each. Bundled
presets live alongside this package under presets/skills/ and are copied
into the user dir on first run (without overwriting customizations).
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterator

import yaml

from claude_mesh.broker.skill_model import Skill


class SkillLoadError(Exception):
    """Raised when a skill yaml fails to load."""

    pass


def _get_skills_dir() -> Path:
    return Path.home() / ".claude-mesh" / "skills"


def _get_presets_dir() -> Path:
    return Path(__file__).parent.parent / "presets" / "skills"


async def ensure_initialized() -> None:
    """Ensure skills directory exists and presets are seeded."""
    skills_dir = _get_skills_dir()
    skills_dir.mkdir(parents=True, exist_ok=True)

    presets_dir = _get_presets_dir()
    if not presets_dir.exists():
        return
    for preset_file in presets_dir.glob("*.yaml"):
        dest = skills_dir / preset_file.name
        if not dest.exists():
            shutil.copy(preset_file, dest)


class SkillRegistry:
    def __init__(self, skills_dir: Path | None = None) -> None:
        self._skills_dir = skills_dir or _get_skills_dir()
        self._skills: dict[str, Skill] = {}

    def load_skill(self, file_path: Path) -> Skill:
        try:
            with open(file_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            return Skill.model_validate(data)
        except Exception as e:
            raise SkillLoadError(f"Failed to load skill from {file_path}: {e}") from e

    def load_all(self) -> None:
        self._skills.clear()
        if not self._skills_dir.exists():
            return
        for yaml_file in sorted(self._skills_dir.glob("*.yaml")):
            try:
                skill = self.load_skill(yaml_file)
                self._skills[skill.name] = skill
            except SkillLoadError:
                continue

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def list_skills(self) -> list[Skill]:
        return list(self._skills.values())

    def applicable_for_role(self, role: str) -> list[Skill]:
        """Skills compatible with the given role (or unrestricted)."""
        return [
            s
            for s in self._skills.values()
            if not s.applicable_roles or role in s.applicable_roles
        ]

    def __iter__(self) -> Iterator[Skill]:
        return iter(self._skills.values())

    def reload(self) -> None:
        self.load_all()
