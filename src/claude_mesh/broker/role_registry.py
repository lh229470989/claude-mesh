"""Role registry with yaml loading and hot reload."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterator

import yaml

from claude_mesh.broker.role_model import Role


class RoleLoadError(Exception):
    """Raised when a role yaml fails to load."""

    pass


def _get_roles_dir() -> Path:
    """Get the roles directory path."""
    if Path(__name__).drive == "":  # Unix-like
        base = Path.home() / ".claude-mesh" / "roles"
    else:  # Windows
        base = Path.home() / ".claude-mesh" / "roles"
    return base


def _get_presets_dir() -> Path:
    """Get the presets directory path."""
    return Path(__file__).parent.parent / "presets"


async def ensure_initialized() -> None:
    """Ensure roles directory exists and presets are copied."""
    roles_dir = _get_roles_dir()
    roles_dir.mkdir(parents=True, exist_ok=True)

    presets_dir = _get_presets_dir()
    for preset_file in presets_dir.glob("*.yaml"):
        dest = roles_dir / preset_file.name
        if not dest.exists():
            shutil.copy(preset_file, dest)


class RoleRegistry:
    """Registry for loading and managing roles from yaml files."""

    def __init__(self, roles_dir: Path | None = None) -> None:
        self._roles_dir = roles_dir or _get_roles_dir()
        self._roles: dict[str, Role] = {}

    def load_role(self, file_path: Path) -> Role:
        """Load a single role from a yaml file."""
        try:
            with open(file_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            return Role.model_validate(data)
        except Exception as e:
            raise RoleLoadError(f"Failed to load role from {file_path}: {e}") from e

    def load_all(self) -> None:
        """Load all roles from the roles directory."""
        self._roles.clear()
        for yaml_file in sorted(self._roles_dir.glob("*.yaml")):
            try:
                role = self.load_role(yaml_file)
                self._roles[role.name] = role
            except RoleLoadError:
                # Skip invalid roles as per spec
                pass

    def get(self, name: str) -> Role | None:
        """Get a role by name."""
        return self._roles.get(name)

    def list_roles(self) -> list[Role]:
        """List all loaded roles."""
        return list(self._roles.values())

    def __iter__(self) -> Iterator[Role]:
        """Iterate over roles."""
        return iter(self._roles.values())

    def reload(self) -> None:
        """Hot reload all roles from disk."""
        self.load_all()