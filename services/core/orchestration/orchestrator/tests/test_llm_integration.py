"""Tests for Orchestrator LLM integration functionality."""

import json
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient


class TestLLMIntegrationHealth:
    """Test LLM integration health checks."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_health_check_includes_llm_gateway(self, client, mock_llm_client):
        """Test that health check includes LLM Gateway status."""
        # Mock LLM Gateway health check
        mock_llm_client.health_check.return_value = AsyncMock(
            return_value={
                "gateway": {"status": "healthy"},
                "service": {"status": "healthy"},
            }
        )()

        response = client.get("/healthz")
        assert response.status_code == 200

        data = response.json()
        assert "llm_gateway" in data
        assert data["llm_gateway"]["status"] == "healthy"

    def test_health_check_llm_gateway_failure(self, client, mock_llm_client):
        """Test health check when LLM Gateway is unavailable."""
        # Mock LLM Gateway failure
        mock_llm_client.health_check.side_effect = Exception("LLM Gateway unavailable")

        response = client.get("/healthz")
        assert response.status_code == 200

        data = response.json()
        assert data["llm_gateway"]["status"] == "unhealthy"
        assert "error" in data["llm_gateway"]

    def test_startup_includes_llm_gateway_check(self, client, mock_llm_client):
        """Test that startup event includes LLM Gateway health check."""
        # Mock successful LLM Gateway health check
        mock_llm_client.health_check.return_value = AsyncMock(
            return_value={"gateway": {"status": "healthy"}}
        )()

        # Startup is called when creating the client
        # Verify that health check endpoint works (indicates successful startup)
        response = client.get("/healthz")
        assert response.status_code == 200


class TestLLMCompletionEndpoint:
    """Test LLM completion endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_llm_completion_success(self, client, mock_llm_client):
        """Test successful LLM completion."""
        # Mock LLM response
        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "content": "Hello! How can I help you today?",
                "model": "llama-3.1-8b-instant",
                "provider": "groq",
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 8,
                    "total_tokens": 18,
                },
            }
        )()

        request_data = {"messages": [{"role": "user", "content": "Hello"}]}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        data = response.json()
        assert data["success"] is True
        assert data["content"] == "Hello! How can I help you today?"
        assert data["model"] == "llama-3.1-8b-instant"
        assert data["provider"] == "groq"
        assert "usage" in data

    def test_llm_completion_with_agent_type(self, client, mock_llm_client):
        """Test LLM completion with agent type formatting."""
        # Mock formatted messages and LLM response
        mock_llm_client.format_messages_for_agent.return_value = [
            {"role": "system", "content": "You are an expert Software Architect AI."},
            {"role": "user", "content": "Design a system"},
        ]

        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "content": "Architect-specific response",
                "model": "llama-3.1-8b-instant",
                "provider": "groq",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Design a system"}],
            "agent_type": "architect",
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        data = response.json()
        assert data["success"] is True
        assert data["content"] == "Architect-specific response"

        # Verify format_messages_for_agent was called
        mock_llm_client.format_messages_for_agent.assert_called_once_with(
            agent_type="architect", prompt="Design a system", context={}
        )

    def test_llm_completion_with_parameters(self, client, mock_llm_client):
        """Test LLM completion with custom parameters."""
        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "content": "Creative response",
                "model": "deepseek-chat",
                "provider": "deepseek",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Be creative"}],
            "model": "deepseek-chat",
            "temperature": 0.8,
            "max_tokens": 500,
            "provider": "deepseek",
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        # Verify parameters were passed to LLM client
        mock_llm_client.chat_completion.assert_called_once()
        call_args = mock_llm_client.chat_completion.call_args
        assert call_args[1]["model"] == "deepseek-chat"
        assert call_args[1]["temperature"] == 0.8
        assert call_args[1]["max_tokens"] == 500
        assert call_args[1]["provider"] == "deepseek"

    def test_llm_completion_failure(self, client, mock_llm_client):
        """Test LLM completion failure handling."""
        # Mock LLM failure
        mock_llm_client.chat_completion.side_effect = Exception(
            "LLM service unavailable"
        )

        request_data = {"messages": [{"role": "user", "content": "Hello"}]}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        data = response.json()
        assert data["success"] is False
        assert data["content"] == ""
        assert "LLM service unavailable" in data["error"]

    def test_llm_completion_invalid_request(self, client):
        """Test LLM completion with invalid request."""
        # Missing required 'messages' field
        request_data = {"model": "llama-3.1-8b-instant"}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 422  # Validation error

    def test_llm_completion_empty_messages(self, client):
        """Test LLM completion with empty messages."""
        request_data = {"messages": []}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 422  # Validation error


class TestLLMModelsEndpoint:
    """Test LLM models endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_llm_models_success(self, client, mock_llm_client):
        """Test successful models retrieval."""
        mock_llm_client.get_available_models.return_value = AsyncMock(
            return_value={
                "models": [
                    {
                        "id": "llama-3.1-8b-instant",
                        "provider": "groq",
                        "description": "Fast Llama model",
                    },
                    {
                        "id": "deepseek-chat",
                        "provider": "deepseek",
                        "description": "DeepSeek chat model",
                    },
                    {
                        "id": "gemini-2.5-flash",
                        "provider": "gemini",
                        "description": "Google Gemini model",
                    },
                ]
            }
        )()

        response = client.get("/v1/llm/models")
        assert response.status_code == 200

        data = response.json()
        assert "models" in data
        assert len(data["models"]) == 3

        # Check specific models
        models = data["models"]
        assert any(model["id"] == "llama-3.1-8b-instant" for model in models)
        assert any(model["provider"] == "groq" for model in models)

    def test_llm_models_failure(self, client, mock_llm_client):
        """Test models endpoint failure handling."""
        mock_llm_client.get_available_models.side_effect = Exception(
            "Models service unavailable"
        )

        response = client.post("/v1/llm/models")
        assert response.status_code == 500

        data = response.json()
        assert "Models service unavailable" in data["detail"]


class TestLLMHealthEndpoint:
    """Test LLM health endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_llm_health_success(self, client, mock_llm_client):
        """Test successful LLM health check."""
        mock_llm_client.health_check.return_value = AsyncMock(
            return_value={
                "gateway": {
                    "status": "healthy",
                    "service": "llm-gateway",
                    "version": "v1",
                },
                "service": {
                    "status": "healthy",
                    "providers": {
                        "groq": "available",
                        "deepseek": "available",
                        "gemini": "available",
                    },
                },
            }
        )()

        response = client.get("/v1/llm/health")
        assert response.status_code == 200

        data = response.json()
        assert data["gateway"]["status"] == "healthy"
        assert data["service"]["status"] == "healthy"
        assert "providers" in data["service"]

    def test_llm_health_failure(self, client, mock_llm_client):
        """Test LLM health check failure."""
        mock_llm_client.health_check.side_effect = Exception("Health check failed")

        response = client.post("/v1/llm/health")
        assert response.status_code == 500

        data = response.json()
        assert "Health check failed" in data["detail"]


class TestLLMClientIntegration:
    """Test LLMClient integration in Orchestrator."""

    @pytest.fixture
    def mock_llm_client_class(self):
        """Mock LLMClient class."""
        with patch("app.main.LLMClient") as mock:
            yield mock

    def test_llm_client_initialization(self, mock_llm_client_class):
        """Test LLMClient initialization during startup."""
        mock_instance = Mock()
        mock_llm_client_class.return_value = mock_instance

        from app.main import app

        client = TestClient(app)

        # Verify LLMClient was initialized with correct URL
        mock_llm_client_class.assert_called_once()

        # Health check should work
        response = client.get("/healthz")
        assert response.status_code == 200

    def test_llm_client_with_custom_url(self, mock_llm_client_class):
        """Test LLMClient initialization with custom URL."""
        mock_instance = Mock()
        mock_llm_client_class.return_value = mock_instance

        with patch.dict("os.environ", {"LLM_GATEWAY_URL": "http://custom-llm:8080"}):
            from app.main import app

            client = TestClient(app)

            # Verify LLMClient was initialized with custom URL
            mock_llm_client_class.assert_called_once_with("http://custom-llm:8080")


class TestLLMMessageFormatting:
    """Test LLM message formatting for different agent types."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_owner_agent_message_formatting(self, client, mock_llm_client):
        """Test message formatting for owner agent."""
        mock_llm_client.format_messages_for_agent.return_value = [
            {"role": "system", "content": "You are an expert Business Analyst AI."},
            {"role": "user", "content": "Analyze requirements"},
        ]

        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Business analysis response"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Analyze requirements"}],
            "agent_type": "owner",
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        # Verify correct agent type was used
        mock_llm_client.format_messages_for_agent.assert_called_once_with(
            agent_type="owner", prompt="Analyze requirements", context={}
        )

    def test_architect_agent_message_formatting(self, client, mock_llm_client):
        """Test message formatting for architect agent."""
        mock_llm_client.format_messages_for_agent.return_value = [
            {"role": "system", "content": "You are an expert Software Architect AI."},
            {"role": "user", "content": "Design architecture"},
        ]

        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Architecture design response"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Design architecture"}],
            "agent_type": "architect",
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        mock_llm_client.format_messages_for_agent.assert_called_once_with(
            agent_type="architect", prompt="Design architecture", context={}
        )

    def test_developer_agent_message_formatting(self, client, mock_llm_client):
        """Test message formatting for developer agent."""
        mock_llm_client.format_messages_for_agent.return_value = [
            {"role": "system", "content": "You are an expert Software Developer AI."},
            {"role": "user", "content": "Implement feature"},
        ]

        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Implementation response"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Implement feature"}],
            "agent_type": "developer",
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        mock_llm_client.format_messages_for_agent.assert_called_once_with(
            agent_type="developer", prompt="Implement feature", context={}
        )

    def test_no_agent_type_formatting(self, client, mock_llm_client):
        """Test message handling without agent type."""
        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Generic response"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Help me"},
            ]
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        # Verify format_messages_for_agent was not called
        mock_llm_client.format_messages_for_agent.assert_not_called()

        # Verify chat_completion was called with original messages
        mock_llm_client.chat_completion.assert_called_once()
        call_args = mock_llm_client.chat_completion.call_args
        assert len(call_args[1]["messages"]) == 2


class TestLLMIntegrationEdgeCases:
    """Test edge cases for LLM integration."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from app.main import app

        return TestClient(app)

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLMClient."""
        with patch("app.main.llm_client") as mock:
            yield mock

    def test_llm_completion_with_unicode(self, client, mock_llm_client):
        """Test LLM completion with Unicode characters."""
        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Unicode response 🚀 世界"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {
            "messages": [{"role": "user", "content": "Hello 世界! How are you? 🌍"}]
        }

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        data = response.json()
        assert data["content"] == "Unicode response 🚀 世界"

    def test_llm_completion_with_large_context(self, client, mock_llm_client):
        """Test LLM completion with large context."""
        # Create large conversation history
        large_messages = []
        for i in range(50):
            large_messages.append({"role": "user", "content": f"Message {i}" * 100})
            large_messages.append(
                {"role": "assistant", "content": f"Response {i}" * 100}
            )

        mock_llm_client.chat_completion.return_value = AsyncMock(
            return_value={
                "choices": [{"message": {"content": "Response to large context"}}],
                "model": "test-model",
                "provider": "test-provider",
            }
        )()

        request_data = {"messages": large_messages}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

    def test_llm_completion_timeout_handling(self, client, mock_llm_client):
        """Test LLM completion timeout handling."""
        import asyncio

        mock_llm_client.chat_completion.side_effect = asyncio.TimeoutError(
            "Request timeout"
        )

        request_data = {"messages": [{"role": "user", "content": "This might timeout"}]}

        response = client.post("/v1/llm/completion", json=request_data)
        assert response.status_code == 200

        data = response.json()
        assert data["success"] is False
        assert "timeout" in data["error"].lower()

    def test_llm_models_empty_response(self, client, mock_llm_client):
        """Test LLM models endpoint with empty response."""
        mock_llm_client.get_available_models.return_value = AsyncMock(
            return_value={"models": []}
        )()

        response = client.get("/v1/llm/models")
        assert response.status_code == 200

        data = response.json()
        assert data["models"] == []

    def test_llm_health_partial_failure(self, client, mock_llm_client):
        """Test LLM health check with partial failure."""
        mock_llm_client.health_check.return_value = AsyncMock(
            return_value={
                "gateway": {"status": "healthy"},
                "service": {
                    "status": "degraded",
                    "providers": {
                        "groq": "available",
                        "deepseek": "unavailable",
                        "gemini": "available",
                    },
                },
            }
        )()

        response = client.get("/v1/llm/health")
        assert response.status_code == 200

        data = response.json()
        assert data["gateway"]["status"] == "healthy"
        assert data["service"]["status"] == "degraded"
        assert data["service"]["providers"]["deepseek"] == "unavailable"
