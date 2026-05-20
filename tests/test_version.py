"""Basic tests for claude-mesh."""

from __future__ import annotations

from claude_mesh import __version__


def test_version() -> None:
    """Test that version is defined."""
    assert __version__ == "0.1.0"