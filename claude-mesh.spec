# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for claude-mesh Windows executable."""

from pathlib import Path

block_cipher = None

# Get the project root (where this spec file lives)
SPEC_DIR = Path.cwd()
src_dir = SPEC_DIR / "src"
main_script = str(src_dir / "claude_mesh" / "cli" / "main.py")
web_dist = str(SPEC_DIR / "web-dashboard" / "out")

# Hidden imports for frameworks that do dynamic imports at runtime.
hiddenimports = [
    # Uvicorn protocols (it dynamically picks the available one)
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.loops.auto",
    "uvicorn.logging",
    # MCP Server
    "mcp.server.lowlevel.server",
    "mcp.server.fastmcp.server",
    "mcp.server.fastmcp.tools.base",
    "mcp.types",
    # FastAPI / Starlette middleware & static files
    "fastapi",
    "starlette",
    "starlette.middleware.cors",
    "starlette.staticfiles",
    "starlette.responses",
    # CLI / display
    "click",
    "click.core",
    "click.decorators",
    "rich.console",
    "rich.table",
    "rich.text",
    "rich.style",
    "rich.panel",
    "rich.columns",
    "rich.box",
    # Data
    "yaml",
    "yaml.constructor",
    "yaml.representer",
    "aiosqlite",
    "sqlite3",
    # Async & stdlib helpers
    "asyncio",
    "contextlib",
    "json",
    # Pydantic validators that may be resolved dynamically
    "pydantic.deprecated.decorator",
    "pydantic.v1",
    # ULID (used for ID generation)
    "ulid",
    "ulid.api",
    "ulid.ulid",
]

a = Analysis(
    [main_script],
    pathex=[str(src_dir)],
    binaries=[],
    datas=[
        # Bundle web dashboard
        (web_dist, "claude_mesh/web/dist"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="claude-mesh",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
