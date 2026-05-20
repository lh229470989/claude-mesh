"""CLI entry point for claude-mesh."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import click

from claude_mesh import __version__
from claude_mesh.cli.commands import (
    init_cmd,
    doctor_cmd,
    role_list_cmd,
    role_add_cmd,
    role_edit_cmd,
    role_rm_cmd,
    role_export_cmd,
    role_import_cmd,
    serve_cmd,
    mcp_cmd,
)


@click.group(invoke_without_command=True)
@click.version_option(version=f"claude-mesh {__version__}")
def cli() -> None:
    """claude-mesh - Multi-agent communication hub for Claude Code collaboration."""
    pass


def main() -> None:
    """Entry point that runs serve by default."""
    import sys
    if len(sys.argv) == 1:
        # No arguments - run serve directly
        asyncio.run(serve_cmd(51734, "127.0.0.1"))
    else:
        cli()


@cli.command()
def version() -> None:
    """Show version information."""
    click.echo(f"claude-mesh {__version__}")


@cli.command()
def doctor() -> None:
    """Run diagnostics to check system health."""
    exit_code = asyncio.run(doctor_cmd())
    raise SystemExit(exit_code)


@cli.command()
def init() -> None:
    """Initialize claude-mesh configuration."""
    exit_code = asyncio.run(init_cmd())
    raise SystemExit(exit_code)


@cli.group("role")
def role_group() -> None:
    """Manage roles."""
    pass


@role_group.command("list")
def role_list() -> None:
    """List all roles."""
    exit_code = role_list_cmd()
    raise SystemExit(exit_code)


@role_group.command("add")
@click.argument("name")
@click.option("--icon", default="🤖", help="Role icon (emoji)")
@click.option("--color", default="#808080", help="Role color (hex)")
@click.option("--description", required=True, help="Role description")
@click.option("--system-prompt", default="", help="System prompt hint")
@click.option("--onboarding", default="", help="Onboarding prompt")
def role_add(name: str, icon: str, color: str, description: str, system_prompt: str, onboarding: str) -> None:
    """Add a new role."""
    exit_code = role_add_cmd(name, icon, color, description, system_prompt, onboarding)
    raise SystemExit(exit_code)


@role_group.command("edit")
@click.argument("name")
@click.option("--icon", help="Role icon (emoji)")
@click.option("--color", help="Role color (hex)")
@click.option("--description", help="Role description")
@click.option("--system-prompt", help="System prompt hint")
@click.option("--onboarding", help="Onboarding prompt")
def role_edit(name: str, icon: str, color: str, description: str, system_prompt: str, onboarding: str) -> None:
    """Edit an existing role."""
    from typing import Optional
    exit_code = role_edit_cmd(
        name,
        icon and icon or None,
        color and color or None,
        description and description or None,
        system_prompt and system_prompt or None,
        onboarding and onboarding or None,
    )
    raise SystemExit(exit_code)


@role_group.command("rm")
@click.argument("name")
def role_rm(name: str) -> None:
    """Remove a role."""
    exit_code = role_rm_cmd(name)
    raise SystemExit(exit_code)


@role_group.command("export")
@click.argument("name")
@click.option("--output", "-o", help="Output file path")
def role_export(name: str, output: str) -> None:
    """Export a role to a file."""
    exit_code = role_export_cmd(name, output)
    raise SystemExit(exit_code)


@role_group.command("import")
@click.argument("input_path")
def role_import(input_path: str) -> None:
    """Import a role from a file."""
    exit_code = role_import_cmd(input_path)
    raise SystemExit(exit_code)


@cli.command("serve")
@click.option("--port", default=51734, help="Port to listen on")
@click.option("--host", default="127.0.0.1", help="Host to bind to")
def serve(port: int, host: str) -> None:
    """Start the HTTP/WebSocket server."""
    asyncio.run(serve_cmd(port, host))


@cli.command("mcp")
def mcp() -> None:
    """Start the MCP stdio server."""
    asyncio.run(mcp_cmd())


if __name__ == "__main__":
    if getattr(sys, "frozen", False):
        # Running as compiled exe - run serve directly
        asyncio.run(serve_cmd(51734, "127.0.0.1"))
    else:
        cli()
