"""Tests for Orchestrator main functionality."""

import json
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient


class TestHealthCheck:
    """Test health check endpoint."""

    def test_healthcheck_all_healthy(self, client_with_mocks):
        """Test health check when all components are healthy."""
        response = client_with_mocks.get("/healthz")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "orchestrator"
        assert "timestamp" in data

        # Check configuration status
        config = data["configuration"]
        assert config["status"] == "healthy"
        assert len(config["agents_configured"]) == 3
        assert config["config_exists"] is True

        # Check context status
        context = data["context_aggregator"]
        assert context["status"] == "healthy"
        assert context["vector_service"] == "connected"
        assert context["storage_service"] == "connected"

        # Check agents status
        agents = data["agents"]
        assert len(agents) == 3
        assert "owner" in agents
        assert agents["owner"]["status"] == "healthy"

    def test_healthcheck_with_failures(
        self,
        failed_config_manager,
        failed_context_aggregator,
        failed_agent_client,
        monkeypatch,
    ):
        """Test health check with component failures."""
        # Mock failed components
        monkeypatch.setattr("app.main.config_manager", failed_config_manager)
        monkeypatch.setattr("app.main.context_aggregator", failed_context_aggregator)
        monkeypatch.setattr("app.main.agent_client", failed_agent_client)

        from app.main import app

        client = TestClient(app)

        response = client.get("/healthz")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "degraded"

        # Check individual component failures
        assert data["configuration"]["status"] == "unhealthy"
        assert data["context_aggregator"]["status"] == "unhealthy"
        assert len(data["agents"]) == 3

    def test_healthcheck_exception_handling(self, mock_config_manager, monkeypatch):
        """Test health check exception handling."""
        # Make config manager raise exception
        mock_config_manager.get_health_status.side_effect = Exception(
            "Unexpected error"
        )

        monkeypatch.setattr("app.main.config_manager", mock_config_manager)

        from app.main import app

        client = TestClient(app)

        response = client.get("/healthz")
        assert response.status_code == 500

        data = response.json()
        assert "Health check failed" in data["detail"]


class TestTaskDispatch:
    """Test task dispatch endpoint."""

    def test_dispatch_task_success(self, client_with_mocks, sample_task_request):
        """Test successful task dispatch."""
        response = client_with_mocks.post("/v1/dispatch", json=sample_task_request)
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "completed"
        assert data["agent"] == "owner"
        assert data["detail"] == "Task completed successfully by owner agent"
        assert data["correlation_id"] == "test-req-123"
        assert "result" in data

    def test_dispatch_task_invalid_type(self, client_with_mocks):
        """Test task dispatch with invalid task type - should default to developer."""
        invalid_request = {
            "task_type": "invalid_agent",
            "payload": {"action": "test"},
            "correlation_id": "test-123",
        }

        response = client_with_mocks.post("/v1/dispatch", json=invalid_request)
        assert response.status_code == 200  # Should succeed with default agent

        data = response.json()
        assert data["status"] == "completed"
        assert data["agent"] == "developer"  # Should default to developer

    def test_dispatch_task_missing_payload(self, client_with_mocks):
        """Test task dispatch with missing payload - should use default empty dict."""
        request_without_payload = {
            "task_type": "owner",
            # Missing payload - should default to empty dict
            "correlation_id": "test-123",
        }

        response = client_with_mocks.post("/v1/dispatch", json=request_without_payload)
        assert response.status_code == 200  # Should succeed with default payload

        data = response.json()
        assert data["status"] == "completed"
        assert data["agent"] == "owner"

    def test_dispatch_task_agent_failure(
        self,
        failed_agent_client,
        mock_config_manager,
        mock_context_aggregator,
        monkeypatch,
    ):
        """Test task dispatch when agent communication fails."""
        monkeypatch.setattr("app.main.config_manager", mock_config_manager)
        monkeypatch.setattr("app.main.context_aggregator", mock_context_aggregator)
        monkeypatch.setattr("app.main.agent_client", failed_agent_client)

        from app.main import app

        client = TestClient(app)

        task_request = {
            "task_type": "owner",
            "payload": {"action": "test"},
            "correlation_id": "test-123",
        }

        response = client.post("/v1/dispatch", json=task_request)
        assert response.status_code == 200  # Returns 200 but with failed status

        data = response.json()
        assert data["status"] == "failed"
        assert "Agent communication failed" in data["detail"]

    def test_dispatch_task_complex_payload(
        self, client_with_mocks, complex_task_payload
    ):
        """Test task dispatch with complex payload."""
        response = client_with_mocks.post("/v1/dispatch", json=complex_task_payload)
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "completed"
        assert data["correlation_id"] == "complex-task-456"

    def test_dispatch_task_without_correlation_id(self, client_with_mocks):
        """Test task dispatch without correlation ID."""
        request_without_id = {
            "task_type": "architect",
            "payload": {"action": "design_system", "requirements": "test"},
        }

        response = client_with_mocks.post("/v1/dispatch", json=request_without_id)
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "completed"
        # Should still have correlation_id from mock response


# MCP Integration tests removed - these endpoints don't exist in current Orchestrator


class TestConfigurationEndpoints:
    """Test configuration management endpoints."""

    def test_get_all_configs(self, client_with_mocks):
        """Test getting all configurations."""
        response = client_with_mocks.get("/v1/config")
        assert response.status_code == 200

        data = response.json()
        assert "owner" in data
        assert "architect" in data
        assert "developer" in data

        # Check owner config structure
        owner_config = data["owner"]
        assert owner_config["model"] == "gpt-4"
        assert owner_config["temperature"] == 0.1
        assert owner_config["max_tokens"] == 2000

    def test_get_agent_config(self, client_with_mocks):
        """Test getting specific agent configuration."""
        response = client_with_mocks.get("/v1/config/owner")
        assert response.status_code == 200

        data = response.json()
        assert data["model"] == "gpt-4"
        assert data["fallback"] == ["gpt-3.5-turbo"]
        assert data["temperature"] == 0.1

    def test_get_agent_config_not_found(self, client_with_mocks, mock_config_manager):
        """Test getting configuration for non-existent agent."""
        mock_config_manager.get_agent_config.side_effect = KeyError("Agent not found")

        response = client_with_mocks.get("/v1/config/nonexistent")
        assert response.status_code == 404

        data = response.json()
        assert "not found" in data["detail"]

    def test_list_config_files(self, client_with_mocks):
        """Test listing available configuration files."""
        response = client_with_mocks.get("/v1/config/files")
        assert response.status_code == 200

        data = response.json()
        # Should return the config data or files list
        assert isinstance(data, dict)

    def test_reload_config(self, client_with_mocks):
        """Test configuration reload."""
        response = client_with_mocks.post("/v1/config/reload")
        assert response.status_code == 200

        data = response.json()
        # Should return success status
        assert isinstance(data, dict)

    def test_config_operations_with_failures(self, failed_config_manager, monkeypatch):
        """Test configuration operations with manager failures."""
        monkeypatch.setattr("app.main.config_manager", failed_config_manager)

        from app.main import app

        client = TestClient(app)

        # Test get all configs failure
        response = client.get("/v1/config")
        assert response.status_code == 500

        # Test get agent config failure
        response = client.get("/v1/config/owner")
        assert response.status_code in [
            404,
            500,
        ]  # Could be either depending on error type


class TestContextEndpoints:
    """Test context management endpoints."""

    def test_get_context_success(self, client_with_mocks):
        """Test successful context retrieval."""
        response = client_with_mocks.get("/v1/context/test-task-123")
        assert response.status_code == 200

        data = response.json()
        assert data["task_id"] == "test-task-123"
        assert "conversation_history" in data
        assert "relevant_documents" in data
        assert "metadata" in data

        # Check conversation history structure
        history = data["conversation_history"]
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_get_context_failure(self, failed_context_aggregator, monkeypatch):
        """Test context retrieval with aggregator failure."""
        monkeypatch.setattr("app.main.context_aggregator", failed_context_aggregator)

        from app.main import app

        client = TestClient(app)

        response = client.get("/v1/context/test-task-123")
        assert response.status_code == 500

        data = response.json()
        assert (
            "Service unavailable" in data["detail"]
            or "Failed to retrieve context" in data["detail"]
        )

    def test_get_context_empty_task_id(self, client_with_mocks):
        """Test context retrieval with empty task ID."""
        response = client_with_mocks.get("/v1/context/")
        # This should hit a different endpoint or return 404
        assert response.status_code in [404, 405]


class TestPydanticModels:
    """Test Pydantic model validation."""

    def test_task_request_valid(self):
        """Test TaskRequest with valid data."""
        from app.models import TaskRequest

        request = TaskRequest(
            task_type="owner",
            payload={"action": "analyze", "documents": ["doc1.pdf"]},
            correlation_id="test-123",
        )

        assert request.task_type == "owner"
        assert request.payload["action"] == "analyze"
        assert request.correlation_id == "test-123"

    def test_task_request_default_payload(self):
        """Test TaskRequest with default payload."""
        from app.models import TaskRequest

        request = TaskRequest(task_type="architect")
        assert request.payload == {}
        assert request.correlation_id is None

    def test_task_response_valid(self):
        """Test TaskResponse with valid data."""
        from app.models import TaskResponse

        response = TaskResponse(
            status="completed",
            agent="owner",
            detail="Task processed successfully",
            result={"output": "test"},
            correlation_id="test-123",
        )

        assert response.status == "completed"
        assert response.agent == "owner"
        assert response.result["output"] == "test"


class TestStartupEvent:
    """Test startup event functionality."""

    @patch("app.main.config_manager")
    @patch("app.main.context_aggregator")
    @patch("app.main.agent_client")
    def test_startup_event_success(
        self, mock_agent_client, mock_context_aggregator, mock_config_manager
    ):
        """Test successful startup event."""
        # Mock successful component initialization
        mock_config_manager.list_all_configs.return_value = {
            "owner": {},
            "architect": {},
        }
        mock_config_manager.get_health_status.return_value = {"status": "healthy"}
        mock_context_aggregator.get_health_status.return_value = {"status": "healthy"}

        # Mock the async method properly
        mock_agent_client.health_check_all_agents = AsyncMock(
            return_value={
                "overall_status": "healthy",
                "healthy_agents": 2,
                "total_agents": 2,
            }
        )

        # Import and trigger startup
        import asyncio

        from app.main import startup_event

        # Run startup event (should not raise exception)
        asyncio.run(startup_event())

        # Verify components were checked
        mock_config_manager.list_all_configs.assert_called_once()
        mock_config_manager.get_health_status.assert_called_once()
        mock_context_aggregator.get_health_status.assert_called_once()
        mock_agent_client.health_check_all_agents.assert_called_once()

    @patch("app.main.config_manager")
    def test_startup_event_config_failure(self, mock_config_manager):
        """Test startup event with configuration failure."""
        mock_config_manager.list_all_configs.side_effect = Exception("Config error")

        import asyncio

        from app.main import startup_event

        # Should not raise exception even with config failure
        asyncio.run(startup_event())

        mock_config_manager.list_all_configs.assert_called_once()


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_task_dispatch_with_unicode_payload(self, client_with_mocks):
        """Test task dispatch with Unicode content in payload."""
        unicode_request = {
            "task_type": "owner",
            "payload": {
                "action": "analyze_document",
                "content": "Análisis de documentos con acentos: ñáéíóú",
                "description": "测试中文内容处理",
                "metadata": {
                    "emoji_data": "🚀🌟💡🔧📊",
                    "special_chars": "@#$%^&*()_+-={}[]|\\:;\"'<>,.?/",
                },
            },
            "correlation_id": "unicode-test-123",
        }

        response = client_with_mocks.post("/v1/dispatch", json=unicode_request)
        assert response.status_code == 200

    def test_task_dispatch_with_large_payload(self, client_with_mocks):
        """Test task dispatch with large payload."""
        large_content = "x" * 10000  # 10KB of content
        large_request = {
            "task_type": "developer",
            "payload": {
                "action": "process_large_data",
                "content": large_content,
                "metadata": {
                    "size": len(large_content),
                    "chunks": ["chunk"] * 1000,  # Large array
                },
            },
            "correlation_id": "large-payload-test",
        }

        response = client_with_mocks.post("/v1/dispatch", json=large_request)
        assert response.status_code == 200

    def test_malformed_json_request(self, client_with_mocks):
        """Test handling of malformed JSON requests."""
        response = client_with_mocks.post(
            "/v1/dispatch",
            data='{"task_type": "owner", "payload": {invalid json}',
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422  # Unprocessable Entity

    def test_extremely_long_correlation_id(self, client_with_mocks):
        """Test handling of extremely long correlation IDs."""
        long_correlation_id = "a" * 1000

        request = {
            "task_type": "owner",
            "payload": {"action": "test"},
            "correlation_id": long_correlation_id,
        }

        response = client_with_mocks.post("/v1/dispatch", json=request)
        assert response.status_code == 200

    def test_null_values_in_payload(self, client_with_mocks):
        """Test task dispatch with null values in payload."""
        null_request = {
            "task_type": "architect",
            "payload": {
                "action": "design",
                "requirements": None,
                "constraints": None,
                "metadata": {"key": None, "valid_key": "valid_value"},
            },
            "correlation_id": "null-test-123",
        }

        response = client_with_mocks.post("/v1/dispatch", json=null_request)
        assert response.status_code == 200

    def test_empty_task_type(self, client_with_mocks):
        """Test task dispatch with empty task type - should default to developer."""
        empty_request = {
            "task_type": "",
            "payload": {"action": "test"},
            "correlation_id": "empty-test",
        }

        response = client_with_mocks.post("/v1/dispatch", json=empty_request)
        assert response.status_code == 200  # Should succeed with default agent

        data = response.json()
        assert data["status"] == "completed"
        assert data["agent"] == "developer"  # Should default to developer

    def test_special_characters_in_task_type(self, client_with_mocks):
        """Test task dispatch with special characters in task type - should default to developer."""
        special_request = {
            "task_type": "owner@#$%",
            "payload": {"action": "test"},
            "correlation_id": "special-chars-test",
        }

        response = client_with_mocks.post("/v1/dispatch", json=special_request)
        assert response.status_code == 200  # Should succeed with default agent

        data = response.json()
        assert data["status"] == "completed"
        assert data["agent"] == "developer"  # Should default to developer
