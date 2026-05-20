"""FastAPI application for team-bus-mcp."""

from __future__ import annotations

import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse

from team_bus_mcp.broker.agent_registry import get_agent_registry
from team_bus_mcp.broker.message_broker import get_message_broker
from team_bus_mcp.broker.role_registry import ensure_initialized
from team_bus_mcp.storage.models import AgentStatus

from team_bus_mcp.api.routes import agent, message, task, role, settings, skill, schedule, approval


def _get_static_dir() -> Path | None:
    """Get the dashboard static files directory."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled = Path(sys._MEIPASS) / "team_bus_mcp" / "web" / "dist"
        if bundled.exists():
            return bundled
    # Development: project root -> web-dashboard/out
    project_root = Path(__file__).parent.parent.parent.parent
    dev_path = project_root / "web-dashboard" / "out"
    if dev_path.exists():
        return dev_path
    legacy = project_root / "src" / "team_bus_mcp" / "web" / "dist"
    if legacy.exists():
        return legacy
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    await ensure_initialized()
    registry = get_agent_registry()
    await registry.start_cleanup()
    _wire_event_bridges()

    from team_bus_mcp.broker.schedule_manager import get_schedule_manager

    schedule_manager = get_schedule_manager()
    await schedule_manager.start()
    try:
        yield
    finally:
        await schedule_manager.stop()
        await registry.stop_cleanup()


def _wire_event_bridges() -> None:
    """Connect broker/task-manager events to WS+SSE broadcast.

    Broker layers emit events for their own callers; this bridges those
    to the dashboard delivery channels so /ws and /api/events/stream
    receive every mutation.
    """
    from team_bus_mcp.broker.message_broker import get_message_broker
    from team_bus_mcp.broker.task_manager import get_task_manager

    broker = get_message_broker()
    task_manager = get_task_manager()

    async def _message_to_dict(message) -> dict:
        return {
            "id": message.id,
            "from_agent_id": message.from_agent_id,
            "to_agent_id": getattr(message, "to_agent_id", None),
            "content": message.content,
            "msg_type": message.msg_type,
            "created_at": message.created_at.isoformat()
            if hasattr(message.created_at, "isoformat")
            else str(message.created_at),
        }

    async def on_msg_sent(_event_type, message) -> None:
        await broadcast_event("message.created", await _message_to_dict(message))

    async def on_msg_acked(_event_type, message) -> None:
        await broadcast_event("message.acked", await _message_to_dict(message))

    async def on_task(task_event) -> None:
        await broadcast_event(
            "task.state_change",
            {
                "task_id": task_event.task_id,
                "old_status": task_event.old_status.value
                if hasattr(task_event.old_status, "value")
                else str(task_event.old_status),
                "new_status": task_event.new_status.value
                if hasattr(task_event.new_status, "value")
                else str(task_event.new_status),
                "timestamp": task_event.timestamp.isoformat()
                if hasattr(task_event.timestamp, "isoformat")
                else str(task_event.timestamp),
            },
        )

    broker.on_message_sent(on_msg_sent)
    broker.on_message_acked(on_msg_acked)
    task_manager.on_task_event(on_task)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="team-bus-mcp",
        description="Multi-agent communication hub API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API routes (must be registered before catch-all static routes)
    app.include_router(agent.router, prefix="/api/team", tags=["team"])
    app.include_router(message.router, prefix="/api/messages", tags=["messages"])
    app.include_router(task.router, prefix="/api/tasks", tags=["tasks"])
    app.include_router(role.router, prefix="/api/roles", tags=["roles"])
    app.include_router(skill.router, prefix="/api/skills", tags=["skills"])
    app.include_router(schedule.router, prefix="/api/schedules", tags=["schedules"])
    app.include_router(approval.router, prefix="/api/approvals", tags=["approvals"])
    app.include_router(settings.router, prefix="/api/settings", tags=["settings"])

    @app.get("/api/health")
    async def health_check() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "healthy"}

    @app.get("/api/debug-paths")
    async def debug_paths() -> dict:
        """Debug route paths."""
        static_dir = _get_static_dir()
        return {
            "frozen": getattr(sys, "frozen", False),
            "meipass": getattr(sys, "_MEIPASS", None),
            "static_dir": str(static_dir) if static_dir else None,
            "static_dir_exists": static_dir.exists() if static_dir else False,
        }

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        """WebSocket endpoint for real-time updates."""
        from team_bus_mcp.api.ws_manager import get_ws_manager

        manager = get_ws_manager()
        client_id = f"{websocket.client.host}:{websocket.client.port}" if websocket.client else "unknown"

        await manager.connect(client_id, websocket)
        try:
            while True:
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                    if msg.get("type") == "ping":
                        await websocket.send_json({"type": "pong"})
                except json.JSONDecodeError:
                    pass
        except WebSocketDisconnect:
            await manager.disconnect(client_id)
        except Exception:
            await manager.disconnect(client_id)

    @app.get("/api/events/stream")
    async def sse_endpoint(request: Request) -> StreamingResponse:
        """Server-Sent Events stream of broker events.

        Same payloads as the /ws WebSocket, but over HTTP/1.1 with native
        EventSource auto-reconnect. Use this when you only need to receive.
        """
        from team_bus_mcp.api.sse_manager import get_sse_manager

        manager = get_sse_manager()
        client_id, queue = await manager.subscribe()

        async def event_stream():
            async for chunk in manager.stream(client_id, queue):
                if await request.is_disconnected():
                    break
                yield chunk

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # Dashboard static files and SPA fallback
    static_dir = _get_static_dir()
    if static_dir and static_dir.exists():
        # Mount Next.js built assets first so catch-all doesn't intercept them
        next_static = static_dir / "_next"
        if next_static.exists():
            app.mount("/_next", StaticFiles(directory=next_static), name="next-static")

        @app.api_route("/{path:path}", methods=["GET", "HEAD"], response_model=None)
        async def serve_static(request: Request):
            raw_path = request.url.path.lstrip("/")
            is_head = request.method == "HEAD"

            # Root path -> index.html
            if not raw_path:
                if is_head:
                    return Response(headers={"content-type": "text/html"})
                index_path = static_dir / "index.html"
                return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

            # Direct file match (favicon.ico, .svg, etc.)
            file_path = static_dir / raw_path
            if file_path.is_file():
                if is_head:
                    stat = file_path.stat()
                    return Response(
                        headers={
                            "content-length": str(stat.st_size),
                            "content-type": "application/octet-stream",
                        }
                    )
                return FileResponse(file_path)

            # HTML page match (tasks -> tasks.html)
            html_path = static_dir / f"{raw_path}.html"
            if html_path.is_file():
                if is_head:
                    return Response(headers={"content-type": "text/html"})
                return HTMLResponse(content=html_path.read_text(encoding="utf-8"))

            # SPA fallback for client-side routing
            index_path = static_dir / "index.html"
            if index_path.is_file():
                if is_head:
                    return Response(headers={"content-type": "text/html"})
                return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

            return HTMLResponse(content="<h1>Not found</h1>", status_code=404)
    else:
        @app.get("/")
        async def no_dashboard() -> HTMLResponse:
            return HTMLResponse(
                content=(
                    "<h1>Dashboard not found</h1>"
                    "<p>Run 'npm run build' in web-dashboard/ to build the dashboard.</p>"
                ),
                status_code=404,
            )

    return app


app = create_app()


async def broadcast_event(event_type: str, data: dict) -> None:
    """Broadcast an event to all WebSocket and SSE clients."""
    from team_bus_mcp.api.ws_manager import get_ws_manager
    from team_bus_mcp.api.sse_manager import get_sse_manager

    payload = {"type": event_type, "data": data}
    await get_ws_manager().broadcast(payload)
    await get_sse_manager().broadcast(payload)
