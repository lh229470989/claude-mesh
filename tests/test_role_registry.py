"""Tests for role registry."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from team_bus_mcp.broker.role_model import Role
from team_bus_mcp.broker.role_registry import RoleLoadError, RoleRegistry, ensure_initialized


@pytest.fixture
def temp_roles_dir() -> Path:
    """Create a temporary directory for role files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def registry(temp_roles_dir: Path) -> RoleRegistry:
    """Create a RoleRegistry with a temp directory."""
    return RoleRegistry(roles_dir=temp_roles_dir)


class TestRoleRegistry:
    """Tests for RoleRegistry."""

    def test_load_role(self, temp_roles_dir: Path) -> None:
        """Test loading a single role from yaml."""
        role_file = temp_roles_dir / "test_role.yaml"
        role_file.write_text(
            """name: test_role
icon: "🧪"
color: "#FF5733"
description: A test role
system_prompt_hint: "You are a test role"
subscription_rules:
  - msg_type: test_message
onboarding_prompt: "Welcome to the test role"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        role = registry.load_role(role_file)
        assert role.name == "test_role"
        assert role.icon == "🧪"
        assert role.color == "#FF5733"
        assert len(role.subscription_rules) == 1
        assert role.subscription_rules[0].msg_type == "test_message"

    def test_load_role_with_pattern(self, temp_roles_dir: Path) -> None:
        """Test loading a role with pattern in subscription rule."""
        role_file = temp_roles_dir / "pattern_role.yaml"
        role_file.write_text(
            """name: pattern_role
icon: "📋"
color: "#00FF00"
description: A role with patterns
system_prompt_hint: "You use patterns"
subscription_rules:
  - msg_type: task
    pattern: "backend"
onboarding_prompt: "Welcome"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        role = registry.load_role(role_file)
        assert role.name == "pattern_role"
        assert role.subscription_rules[0].pattern == "backend"

    def test_load_role_missing_required_field(self, temp_roles_dir: Path) -> None:
        """Test loading a role with missing required field raises error."""
        role_file = temp_roles_dir / "invalid_role.yaml"
        role_file.write_text(
            """name: invalid_role
icon: "❌"
color: "#FF0000"
# missing description
system_prompt_hint: "Missing field"
subscription_rules: []
onboarding_prompt: "Test"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        with pytest.raises(RoleLoadError):
            registry.load_role(role_file)

    def test_load_role_invalid_color(self, temp_roles_dir: Path) -> None:
        """Test loading a role with invalid color format raises error."""
        role_file = temp_roles_dir / "bad_color_role.yaml"
        role_file.write_text(
            """name: bad_color
icon: "🎨"
color: "not-a-hex"
description: Invalid color
system_prompt_hint: "Test"
subscription_rules: []
onboarding_prompt: "Test"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        with pytest.raises(RoleLoadError):
            registry.load_role(role_file)

    def test_load_role_extra_field(self, temp_roles_dir: Path) -> None:
        """Test loading a role with extra fields raises error."""
        role_file = temp_roles_dir / "extra_field_role.yaml"
        role_file.write_text(
            """name: extra_field
icon: "📦"
color: "#AABBCC"
description: Extra fields not allowed
system_prompt_hint: "Test"
subscription_rules: []
onboarding_prompt: "Test"
extra_field: "not allowed"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        with pytest.raises(RoleLoadError):
            registry.load_role(role_file)

    def test_load_all(self, temp_roles_dir: Path) -> None:
        """Test loading all roles from directory."""
        role1 = temp_roles_dir / "role1.yaml"
        role1.write_text(
            """name: role1
icon: "1️⃣"
color: "#111111"
description: Role 1
system_prompt_hint: "Role 1"
subscription_rules: []
onboarding_prompt: "R1"
""",
            encoding="utf-8",
        )
        role2 = temp_roles_dir / "role2.yaml"
        role2.write_text(
            """name: role2
icon: "2️⃣"
color: "#222222"
description: Role 2
system_prompt_hint: "Role 2"
subscription_rules: []
onboarding_prompt: "R2"
""",
            encoding="utf-8",
        )
        invalid_role = temp_roles_dir / "invalid.yaml"
        invalid_role.write_text(
            """name: invalid
# missing all required fields
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        registry.load_all()
        assert len(registry._roles) == 2
        assert "role1" in registry._roles
        assert "role2" in registry._roles
        assert "invalid" not in registry._roles

    def test_get(self, temp_roles_dir: Path) -> None:
        """Test getting a role by name."""
        role_file = temp_roles_dir / "gettable.yaml"
        role_file.write_text(
            """name: gettable_role
icon: "🎯"
color: "#ABCDEF"
description: A gettable role
system_prompt_hint: "Get me"
subscription_rules: []
onboarding_prompt: "Got"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        registry.load_all()
        role = registry.get("gettable_role")
        assert role is not None
        assert role.name == "gettable_role"

    def test_get_not_found(self, registry: RoleRegistry) -> None:
        """Test getting a non-existent role returns None."""
        role = registry.get("nonexistent")
        assert role is None

    def test_list_roles(self, temp_roles_dir: Path) -> None:
        """Test listing all roles."""
        for i in range(3):
            role_file = temp_roles_dir / f"list_role_{i}.yaml"
            role_file.write_text(
                f"""name: list_role_{i}
icon: "{i}️⃣"
color: "#{'%02x' % (i * 40)}0000"
description: List role {i}
system_prompt_hint: "List {i}"
subscription_rules: []
onboarding_prompt: "L{i}"
""",
                encoding="utf-8",
            )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        registry.load_all()
        roles = registry.list_roles()
        assert len(roles) == 3
        names = {r.name for r in roles}
        assert "list_role_0" in names
        assert "list_role_1" in names
        assert "list_role_2" in names

    def test_reload(self, temp_roles_dir: Path) -> None:
        """Test hot reloading roles."""
        role_file = temp_roles_dir / "reload_test.yaml"
        role_file.write_text(
            """name: reload_test
icon: "🔄"
color: "#C0C0C0"
description: Reload test
system_prompt_hint: "Reload"
subscription_rules: []
onboarding_prompt: "Reload test"
""",
            encoding="utf-8",
        )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        registry.load_all()
        assert registry.get("reload_test") is not None

        role_file.write_text(
            """name: reload_test
icon: "✅"
color: "#00FF00"
description: Updated reload test
system_prompt_hint: "Reloaded"
subscription_rules: []
onboarding_prompt: "Reloaded test"
""",
            encoding="utf-8",
        )
        registry.reload()
        role = registry.get("reload_test")
        assert role is not None
        assert role.icon == "✅"
        assert role.color == "#00FF00"

    def test_iterator(self, temp_roles_dir: Path) -> None:
        """Test iterating over roles."""
        for i in range(2):
            role_file = temp_roles_dir / f"iter_role_{i}.yaml"
            role_file.write_text(
                f"""name: iter_role_{i}
icon: "{i}️⃣"
color: "#0000{'%02x' % (i * 80)}"
description: Iter role {i}
system_prompt_hint: "Iter {i}"
subscription_rules: []
onboarding_prompt: "I{i}"
""",
                encoding="utf-8",
            )
        registry = RoleRegistry(roles_dir=temp_roles_dir)
        registry.load_all()
        iterated = list(registry)
        assert len(iterated) == 2


class TestEnsureInitialized:
    """Tests for ensure_initialized function."""

    @pytest.mark.asyncio
    async def test_ensure_initialized_creates_dir(self) -> None:
        """Test that ensure_initialized creates the roles directory."""
        import os

        with tempfile.TemporaryDirectory() as tmpdir:
            roles_dir = Path(tmpdir) / "roles"
            import team_bus_mcp.broker.role_registry as rr

            original_get = rr._get_roles_dir
            rr._get_roles_dir = lambda: roles_dir

            try:
                await ensure_initialized()
                assert roles_dir.exists()
                assert roles_dir.is_dir()
            finally:
                rr._get_roles_dir = original_get

    @pytest.mark.asyncio
    async def test_ensure_initialized_copies_presets(self) -> None:
        """Test that ensure_initialized copies preset files."""
        import os

        with tempfile.TemporaryDirectory() as tmpdir:
            roles_dir = Path(tmpdir) / "roles"
            import team_bus_mcp.broker.role_registry as rr

            original_get = rr._get_roles_dir
            rr._get_roles_dir = lambda: roles_dir

            try:
                await ensure_initialized()
                preset_files = list(roles_dir.glob("*.yaml"))
                assert len(preset_files) >= 9
                names = {p.stem for p in preset_files}
                expected = {
                    "architect", "coordinator", "backend", "frontend",
                    "tester", "reviewer", "researcher", "devops", "doc_writer"
                }
                assert expected.issubset(names)
            finally:
                rr._get_roles_dir = original_get

    @pytest.mark.asyncio
    async def test_ensure_initialized_does_not_overwrite(self) -> None:
        """Test that ensure_initialized does not overwrite existing role files."""
        import os

        with tempfile.TemporaryDirectory() as tmpdir:
            roles_dir = Path(tmpdir) / "roles"
            roles_dir.mkdir()
            custom_file = roles_dir / "architect.yaml"
            custom_file.write_text(
                """name: architect
icon: "🧑‍🎨"
color: "#DEADBEEF"
description: Custom architect
system_prompt_hint: "Custom"
subscription_rules: []
onboarding_prompt: "Custom architect"
""",
                encoding="utf-8",
            )
            original_content = custom_file.read_text(encoding="utf-8")

            import team_bus_mcp.broker.role_registry as rr

            original_get = rr._get_roles_dir
            rr._get_roles_dir = lambda: roles_dir

            try:
                await ensure_initialized()
                assert custom_file.read_text(encoding="utf-8") == original_content
            finally:
                rr._get_roles_dir = original_get