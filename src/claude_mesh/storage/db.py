"""Database connection and initialization management."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

import aiosqlite

DB_PATH_ENV = "TEAM_BUS_DB_PATH"
DEFAULT_DB_NAME = "data.db"


def get_default_db_path() -> Path:
    """Get default database path respecting XDG conventions on Unix."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".claude-mesh"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / ".claude-mesh"
    base.mkdir(parents=True, exist_ok=True)
    return base / DEFAULT_DB_NAME


def get_db_path() -> Path:
    """Get database path from environment or default."""
    env_path = os.environ.get(DB_PATH_ENV)
    if env_path:
        return Path(env_path)
    return get_default_db_path()


async def init_db(db_path: Path | None = None) -> aiosqlite.Connection:
    """Initialize database and run migrations.

    Migrations are tracked in ``schema_migrations`` so each file runs once.
    File names must sort lexicographically in the desired apply order
    (use a zero-padded numeric prefix).
    """
    if db_path is None:
        db_path = get_db_path()

    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row

    await conn.executescript(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " name TEXT PRIMARY KEY,"
        " applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP"
        ");"
    )
    cursor = await conn.execute("SELECT name FROM schema_migrations")
    applied = {row["name"] for row in await cursor.fetchall()}
    await cursor.close()

    migration_dir = Path(__file__).parent / "migrations"
    for migration_file in sorted(migration_dir.glob("*.sql")):
        if migration_file.name in applied:
            continue
        sql = migration_file.read_text(encoding="utf-8")
        # executescript() does an implicit COMMIT and resets the txn
        # state, so the bookkeeping INSERT must be appended to the same
        # script to atomically record the applied migration alongside
        # the schema change.
        bookkeeping = (
            "\nINSERT OR REPLACE INTO schema_migrations(name) VALUES ('"
            + migration_file.name.replace("'", "''")
            + "');\n"
        )
        await conn.executescript(sql + bookkeeping)

    await conn.commit()
    return conn


@asynccontextmanager
async def get_db(db_path: Path | None = None) -> AsyncGenerator[aiosqlite.Connection, None]:
    """Context manager for database connections."""
    conn = await init_db(db_path)
    try:
        yield conn
    finally:
        await conn.close()