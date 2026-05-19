"""Shared fixtures for Orchestrator tests."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
import responses
from fastapi.testclient import TestClient


@pytest.fixture(scope="session", autouse=True)
def setup_test_env():
    """Set up test environment variables before any imports."""
    # Set test environment variables for Orchestrator
    test_env = {
        "LOG_LEVEL": "DEBUG",
        "VECTOR_SERVICE_URL": "http://test-vector:8205",
        "STORAGE_SERVICE_URL": "http://test-storage:8206",
        "MCP_HUB_URL": "http://test-mcp:8001",
        "CONFIG_ROOT": "/tmp/test_config",
        "DEFAULT_CONFIG_FILE": "test_agents.json",
    }

    # Store original values
    original_env = {}
    for key, value in test_env.items():
        original_env[key] = os.environ.get(key)
        os.environ[key] = value

    yield

    # Restore original environment
    for key, original_value in original_env.items():
        if original_value is not None:
            os.environ[key] = original_value
        else:
            os.environ.pop(key, None)


@pytest.fixture
def temp_config_dir():
    """Create a temporary config directory with test files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_dir = Path(temp_dir)

        # Create test agents.json
        agents_config = {
            "owner": {
                "model": "gpt-4",
                "fallback": ["gpt-3.5-turbo"],
                "temperature": 0.1,
                "max_tokens": 2000,
            },
            "architect": {
                "model": "gpt-4",
                "fallback": ["gpt-3.5-turbo"],
                "temperature": 0.0,
                "max_tokens": 1500,
            },
            "developer": {
                "model": "gpt-4-turbo",
                "fallback": ["gpt-4", "gpt-3.5-turbo"],
                "temperature": 0.2,
                "max_tokens": 3000,
            },
        }

        agents_file = config_dir / "test_agents.json"
        with open(agents_file, "w") as f:
            json.dump(agents_config, f, indent=2)

        # Create additional test config
        test_config = {"test_setting": "test_value", "debug": True}
        test_file = config_dir / "test_config.json"
        with open(test_file, "w") as f:
            json.dump(test_config, f, indent=2)

        yield config_dir


@pytest.fixture
def mock_config_manager():
    """Create a mock ConfigurationManager."""
    mock_manager = Mock()

    # Mock health status
    mock_manager.get_health_status.return_value = {
        "status": "healthy",
        "config_file": "test_agents.json",
        "config_exists": True,
        "agents_configured": ["owner", "architect", "developer"],
        "available_files": ["test_agents.json", "test_config.json"],
        "using_fallback": False,
    }

    # Mock configuration data
    mock_manager.list_all_configs.return_value = {
        "owner": {
            "model": "gpt-4",
            "fallback": ["gpt-3.5-turbo"],
            "temperature": 0.1,
            "max_tokens": 2000,
        },
        "architect": {
            "model": "gpt-4",
            "fallback": ["gpt-3.5-turbo"],
            "temperature": 0.0,
            "max_tokens": 1500,
        },
        "developer": {
            "model": "gpt-4-turbo",
            "fallback": ["gpt-4", "gpt-3.5-turbo"],
            "temperature": 0.2,
            "max_tokens": 3000,
        },
    }

    # Mock individual agent config
    mock_manager.get_agent_config.return_value = {
        "model": "gpt-4",
        "fallback": ["gpt-3.5-turbo"],
        "temperature": 0.1,
        "max_tokens": 2000,
    }

    # Mock file operations - return config data directly for /v1/config/files
    mock_manager.list_config_files.return_value = {
        "model": "gpt-4",
        "fallback": ["gpt-3.5-turbo"],
        "temperature": 0.1,
        "max_tokens": 2000,
    }
    mock_manager.reload_config.return_value = {
        "success": True,
        "message": "Configuration reloaded successfully",
        "timestamp": "2024-01-01T12:00:00Z",
    }

    return mock_manager


@pytest.fixture
def mock_context_aggregator():
    """Create a mock ContextAggregator."""
    mock_aggregator = Mock()

    # Mock health status - this is called synchronously
    mock_aggregator.get_health_status.return_value = {
        "status": "healthy",
        "vector_service": "connected",
        "storage_service": "connected",
        "last_check": "2024-01-01T12:00:00Z",
    }

    # Mock context data - this is called asynchronously
    async_get_context = AsyncMock()
    async_get_context.return_value = {
        "task_id": "test-task-123",
        "conversation_history": [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ],
        "relevant_documents": [
            {"id": "doc1", "title": "Test Document", "content": "Test content"},
        ],
        "metadata": {"session_id": "test-session", "user_id": "test-user"},
    }
    mock_aggregator.get_context = async_get_context

    return mock_aggregator


@pytest.fixture
def mock_agent_client():
    """Create a mock AgentClient."""
    mock_client = AsyncMock()

    # Mock health check
    mock_client.health_check_all_agents.return_value = {
        "overall_status": "healthy",
        "total_agents": 3,
        "healthy_agents": 3,
        "agents": {
            "owner": {
                "agent": "owner",
                "status": "healthy",
                "agent_url": "http://owner:8201",
                "response": {"status": "healthy"},
                "error": None,
            },
            "architect": {
                "agent": "architect",
                "status": "healthy",
                "agent_url": "http://architect:8200",
                "response": {"status": "healthy"},
                "error": None,
            },
            "developer": {
                "agent": "developer",
                "status": "healthy",
                "agent_url": "http://developer:8202",
                "response": {"status": "healthy"},
                "error": None,
            },
        },
    }

    # Mock task dispatch - this should be an AsyncMock since it's awaited
    mock_client.dispatch_to_agent = AsyncMock(
        return_value={
            "success": True,
            "result": {"message": "Task executed", "data": {"test": "result"}},
            "error": None,
        }
    )

    return mock_client


@pytest.fixture
def mock_llm_client():
    """Create a mock LLMClient."""
    mock_client = AsyncMock()

    # Mock health check
    mock_client.health_check.return_value = {
        "gateway": {"status": "healthy"},
        "service": {"status": "healthy"},
    }

    return mock_client


@pytest.fixture
def client_with_mocks(
    mock_config_manager,
    mock_context_aggregator,
    mock_agent_client,
    mock_llm_client,
    monkeypatch,
):
    """Create a test client with all components mocked."""
    # Mock the components at module level
    monkeypatch.setattr("app.main.config_manager", mock_config_manager)
    monkeypatch.setattr("app.main.context_aggregator", mock_context_aggregator)
    monkeypatch.setattr("app.main.agent_client", mock_agent_client)
    monkeypatch.setattr("app.main.llm_client", mock_llm_client)

    # Import app after mocking
    from app.main import app

    return TestClient(app)


@pytest.fixture
def sample_task_request():
    """Sample task request payload."""
    return {
        "task_type": "owner",
        "payload": {
            "action": "analyze_requirements",
            "documents": ["doc1.pdf", "doc2.docx"],
            "priority": "high",
        },
        "correlation_id": "test-req-123",
    }


@pytest.fixture
def sample_mcp_tool_request():
    """Sample MCP tool request payload."""
    return {
        "tool_name": "confluence_search",
        "arguments": {"query": "test search", "space": "TEST", "limit": 10},
        "agent_id": "owner",
    }


@pytest.fixture
def mock_external_services():
    """Mock external service responses using responses library."""
    with responses.RequestsMock() as rsps:
        # Mock Vector Service
        rsps.add(
            responses.GET,
            "http://test-vector:8205/healthz",
            json={"status": "ok", "service": "vector-service"},
            status=200,
        )

        # Mock Storage Service
        rsps.add(
            responses.GET,
            "http://test-storage:8206/healthz",
            json={"status": "ok", "service": "storage-service"},
            status=200,
        )

        # Mock MCP Hub
        rsps.add(
            responses.GET,
            "http://test-mcp:8001/healthz",
            json={"status": "healthy", "service": "mcp-hub"},
            status=200,
        )

        # Mock MCP tool execution
        rsps.add(
            responses.POST,
            "http://test-mcp:8001/mcp/tools/atlassian/confluence_search",
            json={
                "success": True,
                "provider": "atlassian",
                "tool_name": "confluence_search",
                "result": {"data": "search results"},
                "error": None,
            },
            status=200,
        )

        # Mock Agent services
        rsps.add(
            responses.GET,
            "http://owner:8201/health",
            json={"status": "healthy", "agent": "owner"},
            status=200,
        )

        rsps.add(
            responses.GET,
            "http://architect:8200/health",
            json={"status": "healthy", "agent": "architect"},
            status=200,
        )

        rsps.add(
            responses.GET,
            "http://developer:8202/health",
            json={"status": "healthy", "agent": "developer"},
            status=200,
        )

        # Mock task dispatch to agents
        rsps.add(
            responses.POST,
            "http://owner:8201/v1/execute",
            json={
                "status": "success",
                "result": {"message": "Owner task completed", "artifacts": []},
                "execution_time": 1.5,
            },
            status=200,
        )

        yield rsps


@pytest.fixture
def failed_config_manager():
    """Create a mock ConfigurationManager with failures."""
    mock_manager = Mock()

    mock_manager.get_health_status.return_value = {
        "status": "unhealthy",
        "config_file": "missing.json",
        "config_exists": False,
        "agents_configured": [],
        "available_files": [],
        "using_fallback": True,
    }

    mock_manager.list_all_configs.side_effect = Exception("Config file not found")
    mock_manager.get_agent_config.side_effect = Exception("Agent not configured")

    return mock_manager


@pytest.fixture
def failed_context_aggregator():
    """Create a mock ContextAggregator with failures."""
    mock_aggregator = Mock()

    mock_aggregator.get_health_status.return_value = {
        "status": "unhealthy",
        "vector_service": "disconnected",
        "storage_service": "disconnected",
        "last_check": "2024-01-01T12:00:00Z",
        "error": "Connection timeout",
    }

    async_get_context = AsyncMock()
    async_get_context.side_effect = Exception("Service unavailable")
    mock_aggregator.get_context = async_get_context

    return mock_aggregator


@pytest.fixture
def failed_agent_client():
    """Create a mock AgentClient with failures."""
    mock_client = AsyncMock()

    mock_client.health_check_all_agents.return_value = {
        "overall_status": "degraded",
        "total_agents": 3,
        "healthy_agents": 1,
        "agents": {
            "owner": {
                "agent": "owner",
                "status": "healthy",
                "agent_url": "http://owner:8201",
                "response": {"status": "healthy"},
                "error": None,
            },
            "architect": {
                "agent": "architect",
                "status": "unhealthy",
                "agent_url": "http://architect:8200",
                "response": None,
                "error": "Connection refused",
            },
            "developer": {
                "agent": "developer",
                "status": "unhealthy",
                "agent_url": "http://developer:8202",
                "response": None,
                "error": "Timeout",
            },
        },
    }

    mock_client.dispatch_to_agent = AsyncMock(
        return_value={
            "success": False,
            "result": None,
            "error": "Agent communication failed",
        }
    )

    return mock_client


@pytest.fixture
def complex_task_payload():
    """Complex task payload for testing."""
    return {
        "task_type": "developer",
        "payload": {
            "action": "implement_feature",
            "requirements": {
                "feature_name": "user_authentication",
                "description": "Implement JWT-based authentication system",
                "acceptance_criteria": [
                    "User can login with email/password",
                    "JWT tokens are issued on successful login",
                    "Protected routes validate JWT tokens",
                    "Refresh token mechanism is implemented",
                ],
            },
            "technical_specs": {
                "framework": "FastAPI",
                "database": "PostgreSQL",
                "auth_library": "python-jose",
                "testing_framework": "pytest",
            },
            "constraints": {
                "max_execution_time": 3600,
                "code_quality_threshold": 0.85,
                "test_coverage_minimum": 0.90,
            },
            "context": {
                "existing_codebase": "/workspace/auth_service",
                "related_services": ["user-service", "api-gateway"],
                "dependencies": ["fastapi", "sqlalchemy", "python-jose"],
            },
        },
        "correlation_id": "complex-task-456",
    }
