"""Tests for API routes."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient

from team_bus_mcp.api.app import create_app


@pytest.fixture
def client():
    """Create a test client with temporary database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        os.environ["TEAM_BUS_DB_PATH"] = str(db_path)
        app = create_app()
        yield TestClient(app)
        if "TEAM_BUS_DB_PATH" in os.environ:
            del os.environ["TEAM_BUS_DB_PATH"]


class TestHealthCheck:
    """Tests for health check endpoint."""

    def test_health_check(self, client: TestClient) -> None:
        """Test health check returns healthy."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestAgentRoutes:
    """Tests for agent/team routes."""

    @pytest.mark.asyncio
    async def test_list_team_empty(self, client: TestClient) -> None:
        """Test listing team when empty."""
        response = client.get("/api/team")
        assert response.status_code == 200
        assert "agents" in response.json()

    @pytest.mark.asyncio
    async def test_register_agent(self, client: TestClient) -> None:
        """Test registering an agent."""
        response = client.post(
            "/api/team/register",
            params={
                "agent_id": "test-agent",
                "session_name": "Test Session",
                "role": "developer",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == "test-agent"
        assert data["role"] == "developer"

    @pytest.mark.asyncio
    async def test_list_team_after_register(self, client: TestClient) -> None:
        """Test listing team after registration."""
        client.post(
            "/api/team/register",
            params={"agent_id": "list-test-agent", "role": "tester"},
        )
        response = client.get("/api/team")
        assert response.status_code == 200
        agents = response.json()["agents"]
        assert any(a["agent_id"] == "list-test-agent" for a in agents)


class TestRoleRoutes:
    """Tests for role routes."""

    @pytest.mark.asyncio
    async def test_list_roles(self, client: TestClient) -> None:
        """Test listing roles."""
        response = client.get("/api/roles")
        assert response.status_code == 200
        assert "roles" in response.json()

    @pytest.mark.asyncio
    async def test_get_role(self, client: TestClient) -> None:
        """Test getting a specific role."""
        from team_bus_mcp.broker.role_registry import ensure_initialized

        await ensure_initialized()
        response = client.get("/api/roles/architect")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "architect"


class TestSettingsRoutes:
    """Tests for settings routes."""

    @pytest.mark.asyncio
    async def test_get_settings(self, client: TestClient) -> None:
        """Test getting settings."""
        response = client.get("/api/settings")
        assert response.status_code == 200
        assert "port" in response.json()

    @pytest.mark.asyncio
    async def test_get_default_settings(self, client: TestClient) -> None:
        """Test getting default settings."""
        response = client.get("/api/settings/defaults")
        assert response.status_code == 200
        data = response.json()
        assert data["port"] == 51734
