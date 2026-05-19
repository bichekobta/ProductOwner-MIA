"""Pytest configuration and shared fixtures for MCP server tests."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Add app directory to Python path
app_dir = Path(__file__).parent.parent / "app"
sys.path.insert(0, str(app_dir.parent))


@pytest.fixture
def test_env(monkeypatch):
    """Set up test environment variables."""
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("READ_ONLY_MODE", "true")
    monkeypatch.setenv("ENABLE_DEBUGPY", "false")
    
    # Jira config (optional, for testing without real credentials)
    monkeypatch.setenv("JIRA_URL", "https://test.atlassian.net")
    monkeypatch.setenv("ATLASSIAN_USERNAME", "test@example.com")
    monkeypatch.setenv("ATLASSIAN_API_TOKEN", "test-token")
    
    # Confluence config (optional)
    monkeypatch.setenv("CONFLUENCE_URL", "https://test.atlassian.net/wiki")


@pytest.fixture
def old_client(test_env):
    """Create test client for OLD main.py implementation."""
    from app.main import app
    return TestClient(app)


@pytest.fixture
def new_client(test_env):
    """Create test client for NEW main_new.py implementation."""
    from app.main_new import app
    return TestClient(app)


@pytest.fixture
def mock_registry():
    """Create a fresh registry for testing."""
    from app.core.registry import ToolRegistry
    return ToolRegistry()


@pytest.fixture
def sample_tool_metadata():
    """Sample tool metadata for testing."""
    from app.core.plugin_base import ToolMetadata
    
    async def dummy_handler(**kwargs):
        return {"result": "success", "args": kwargs}
    
    return ToolMetadata(
        name="test_tool",
        description="A test tool",
        parameters=[
            {
                "name": "param1",
                "type": "string",
                "description": "First parameter",
                "required": True,
            }
        ],
        handler=dummy_handler,
    )


@pytest.fixture
def mock_plugin(sample_tool_metadata):
    """Create a mock plugin for testing."""
    from app.core.plugin_base import MCPPlugin
    
    class MockPlugin(MCPPlugin):
        @property
        def name(self) -> str:
            return "mock_plugin"
        
        def is_configured(self) -> bool:
            return True
        
        def get_tools(self):
            return [sample_tool_metadata]
    
    return MockPlugin()


@pytest.fixture(autouse=True)
def reset_registry():
    """Reset global registry before each test."""
    from app.core import registry
    registry.clear()
    yield
    registry.clear()


