"""Settings routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

router = APIRouter()


DEFAULT_SETTINGS = {
    "port": 51734,
    "heartbeat_timeout_minutes": 5,
    "cleanup_interval_seconds": 60,
    "message_retention_days": 30,
}


def get_settings_path() -> Path:
    """Get the settings file path."""
    if Path(__name__).drive == "":
        base = Path.home() / ".claude-mesh"
    else:
        base = Path.home() / ".claude-mesh"
    base.mkdir(parents=True, exist_ok=True)
    return base / "settings.json"


@router.get("")
async def get_settings() -> dict:
    """Get current settings."""
    import json

    settings_path = get_settings_path()

    if settings_path.exists():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            return settings
        except Exception:
            pass

    return DEFAULT_SETTINGS.copy()


@router.post("")
async def update_settings(settings: dict) -> dict:
    """Update settings."""
    import json

    settings_path = get_settings_path()
    current = await get_settings()
    current.update(settings)
    settings_path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


@router.get("/defaults")
async def get_default_settings() -> dict:
    """Get default settings."""
    return DEFAULT_SETTINGS.copy()
