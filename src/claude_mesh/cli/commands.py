"""CLI commands for claude-mesh."""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from pathlib import Path
from typing import Optional

import click
import yaml
from rich.console import Console
from rich.table import Table

from claude_mesh import __version__
from claude_mesh.broker.role_registry import RoleRegistry, ensure_initialized, RoleLoadError


console = Console()


async def init_cmd() -> int:
    """Initialize claude-mesh configuration."""
    console.print("[bold blue]Initializing claude-mesh...[/bold blue]")

    await ensure_initialized()

    roles_dir = Path.home() / ".claude-mesh" / "roles"
    config_dir = Path.home() / ".claude-mesh"
    config_file = config_dir / "settings.json"

    if not config_file.exists():
        config_file.write_text(
            json.dumps(
                {
                    "port": 51734,
                    "heartbeat_timeout_minutes": 5,
                    "cleanup_interval_seconds": 60,
                    "message_retention_days": 30,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        console.print(f"[green]Created settings file: {config_file}[/green]")

    console.print(f"[green]Initialized successfully![/green]")
    console.print(f"  Roles directory: {roles_dir}")
    console.print(f"  Config file: {config_file}")
    return 0


async def doctor_cmd() -> int:
    """Run diagnostics to check system health."""
    console.print("[bold blue]Running diagnostics...[/bold blue]\n")

    issues = []
    warnings = []

    roles_dir = Path.home() / ".claude-mesh" / "roles"
    config_dir = Path.home() / ".claude-mesh"
    config_file = config_dir / "settings.json"

    if not roles_dir.exists():
        issues.append("Roles directory does not exist. Run 'claude-mesh init' first.")
    elif not list(roles_dir.glob("*.yaml")):
        warnings.append("No role files found in roles directory")

    if not config_file.exists():
        warnings.append("Settings file not found. Run 'claude-mesh init' first.")

    try:
        registry = RoleRegistry()
        registry.load_all()
        role_count = len(registry.list_roles())
        console.print(f"[green]Role Registry:[/green] {role_count} roles loaded")
    except Exception as e:
        issues.append(f"Failed to load roles: {e}")

    try:
        from claude_mesh.storage.db import get_db_path
        db_path = get_db_path()
        console.print(f"[green]Database:[/green] {db_path}")
        if db_path.exists():
            console.print(f"  Database size: {db_path.stat().st_size} bytes")
        else:
            warnings.append("Database file does not exist yet")
    except Exception as e:
        issues.append(f"Database check failed: {e}")

    console.print()
    if issues:
        console.print("[bold red]Issues:[/bold red]")
        for issue in issues:
            console.print(f"  [red]✗[/red] {issue}")
    else:
        console.print("[bold green]No issues found[/bold green]")

    if warnings:
        console.print("\n[bold yellow]Warnings:[/bold yellow]")
        for warning in warnings:
            console.print(f"  [yellow]![/yellow] {warning}")

    return 0 if not issues else 1


def role_list_cmd() -> int:
    """List all roles."""
    try:
        registry = RoleRegistry()
        registry.load_all()
        roles = registry.list_roles()

        if not roles:
            console.print("[yellow]No roles found[/yellow]")
            return 0

        table = Table(title="Available Roles")
        table.add_column("Name", style="cyan")
        table.add_column("Icon", style="magenta")
        table.add_column("Description", style="white")

        for role in roles:
            table.add_row(role.name, role.icon, role.description)

        console.print(table)
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


def role_add_cmd(name: str, icon: str, color: str, description: str, system_prompt: str, onboarding: str) -> int:
    """Add a new role."""
    try:
        roles_dir = Path.home() / ".claude-mesh" / "roles"
        roles_dir.mkdir(parents=True, exist_ok=True)

        role_file = roles_dir / f"{name}.yaml"
        if role_file.exists():
            console.print(f"[red]Role '{name}' already exists[/red]")
            return 1

        role_data = {
            "name": name,
            "icon": icon,
            "color": color,
            "description": description,
            "system_prompt_hint": system_prompt,
            "subscription_rules": [],
            "onboarding_prompt": onboarding,
        }

        role_file.write_text(yaml.dump(role_data, default_flow_style=False), encoding="utf-8")
        console.print(f"[green]Role '{name}' created successfully[/green]")
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


def role_edit_cmd(name: str, icon: Optional[str], color: Optional[str], description: Optional[str],
                  system_prompt: Optional[str], onboarding: Optional[str]) -> int:
    """Edit an existing role."""
    try:
        roles_dir = Path.home() / ".claude-mesh" / "roles"
        role_file = roles_dir / f"{name}.yaml"

        if not role_file.exists():
            console.print(f"[red]Role '{name}' not found[/red]")
            return 1

        role_data = yaml.safe_load(role_file.read_text(encoding="utf-8"))

        if icon:
            role_data["icon"] = icon
        if color:
            role_data["color"] = color
        if description:
            role_data["description"] = description
        if system_prompt:
            role_data["system_prompt_hint"] = system_prompt
        if onboarding:
            role_data["onboarding_prompt"] = onboarding

        role_file.write_text(yaml.dump(role_data, default_flow_style=False), encoding="utf-8")
        console.print(f"[green]Role '{name}' updated successfully[/green]")
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


def role_rm_cmd(name: str) -> int:
    """Remove a role."""
    try:
        roles_dir = Path.home() / ".claude-mesh" / "roles"
        role_file = roles_dir / f"{name}.yaml"

        if not role_file.exists():
            console.print(f"[red]Role '{name}' not found[/red]")
            return 1

        role_file.unlink()
        console.print(f"[green]Role '{name}' removed successfully[/green]")
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


def role_export_cmd(name: str, output: Optional[str]) -> int:
    """Export a role to a file."""
    try:
        registry = RoleRegistry()
        registry.load_all()
        role = registry.get(name)

        if not role:
            console.print(f"[red]Role '{name}' not found[/red]")
            return 1

        role_data = {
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

        output_path = Path(output) if output else Path(f"{name}.yaml")
        output_path.write_text(yaml.dump(role_data, default_flow_style=False), encoding="utf-8")
        console.print(f"[green]Role '{name}' exported to {output_path}[/green]")
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


def role_import_cmd(input_path: str) -> int:
    """Import a role from a file."""
    try:
        source = Path(input_path)
        if not source.exists():
            console.print(f"[red]File '{input_path}' not found[/red]")
            return 1

        role_data = yaml.safe_load(source.read_text(encoding="utf-8"))

        registry = RoleRegistry()
        try:
            RoleRegistry.load_role.__func__(registry, source)
        except RoleLoadError as e:
            console.print(f"[red]Invalid role file: {e}[/red]")
            return 1

        roles_dir = Path.home() / ".claude-mesh" / "roles"
        roles_dir.mkdir(parents=True, exist_ok=True)

        dest = roles_dir / source.name
        shutil.copy(source, dest)

        console.print(f"[green]Role imported to {dest}[/green]")
        return 0
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


async def serve_cmd(port: int, host: str) -> int:
    """Start the HTTP/WebSocket server."""
    import uvicorn
    from claude_mesh.api.app import app

    console.print(f"[bold blue]Starting claude-mesh server on {host}:{port}...[/bold blue]")
    access_url_host = "localhost" if host in ("0.0.0.0", "127.0.0.1", "::1") else host
    console.print(f"[green]Dashboard: http://{access_url_host}:{port}[/green]")
    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()
    return 0


async def mcp_cmd() -> int:
    """Start the MCP stdio server."""
    import sys
    from claude_mesh.mcp_server.server import main as mcp_main

    # MCP stdio protocol owns stdout for JSON-RPC frames. Any chatty
    # output must go to stderr or it corrupts the framing.
    print("Starting MCP server...", file=sys.stderr, flush=True)
    await mcp_main()
    return 0
