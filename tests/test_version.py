"""Basic tests for team-bus-mcp."""

from __future__ import annotations

from team_bus_mcp import __version__


def test_version() -> None:
    """Test that version is defined."""
    assert __version__ == "0.1.0"