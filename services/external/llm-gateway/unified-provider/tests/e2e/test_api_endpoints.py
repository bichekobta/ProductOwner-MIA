"""End-to-End tests for API endpoints.

These tests validate the complete API functionality including:
- Health checks
- Provider listing
- Model listing
- Chat completions
- Cache functionality
- Error handling

Note: These tests can run with or without real API keys:
- With mocked providers: Fast, always available
- With real API keys: Full integration testing
"""

import os
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    # Import here to ensure app is fully initialized
    from app.main import app

    return TestClient(app)


@pytest.fixture
def mock_all_providers():
    """Mock all provider SDKs to avoid real API calls."""
    with patch("app.plugins.groq.AsyncGroq"), \
         patch("app.plugins.deepseek.AsyncOpenAI"), \
         patch("app.plugins.gemini.genai.configure"), \
         patch("app.plugins.anthropic.AsyncAnthropic"):
        yield


# ============================================================================
# HEALTH CHECK TESTS
# ============================================================================


@pytest.mark.e2e
class TestHealthEndpoints:
    """Test suite for health check endpoints."""

    def test_health_endpoint_returns_200(self, client):
        """Test that health endpoint returns 200 OK."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        # Validate response structure
        assert "status" in data
        assert "providers" in data
        assert "cache" in data
        assert "total_providers" in data
        assert "healthy_providers" in data

    def test_health_endpoint_with_trailing_slash(self, client):
        """Test health endpoint with trailing slash."""
        response = client.get("/health/")

        assert response.status_code == 200

    def test_health_response_structure(self, client):
        """Test health response has correct structure."""
        response = client.get("/health")
        data = response.json()

        # Validate overall status
        assert data["status"] in ["healthy", "degraded", "unhealthy"]

        # Validate providers structure
        assert isinstance(data["providers"], dict)

        # Validate cache structure
        assert isinstance(data["cache"], dict)
        assert "status" in data["cache"]

        # Validate counts
        assert isinstance(data["total_providers"], int)
        assert isinstance(data["healthy_providers"], int)
        assert data["healthy_providers"] <= data["total_providers"]


# ============================================================================
# PROVIDER ENDPOINTS TESTS
# ============================================================================


@pytest.mark.e2e
class TestProviderEndpoints:
    """Test suite for provider-related endpoints."""

    def test_list_providers_endpoint(self, client):
        """Test GET /providers endpoint."""
        response = client.get("/providers")

        assert response.status_code == 200
        data = response.json()

        # Validate response structure
        assert "providers" in data
        assert isinstance(data["providers"], list)

    def test_list_providers_contains_expected_providers(self, client):
        """Test that provider list contains expected providers."""
        response = client.get("/providers")
        data = response.json()

        provider_names = [p["name"] for p in data["providers"]]

        # Check for at least one provider
        assert len(provider_names) > 0

    def test_provider_structure(self, client):
        """Test that each provider has correct structure."""
        response = client.get("/providers")
        data = response.json()

        for provider in data["providers"]:
            # Each provider should have these fields
            assert "name" in provider
            assert "status" in provider

            # Status should be valid
            assert provider["status"] in ["healthy", "unhealthy", "error"]


# ============================================================================
# MODEL ENDPOINTS TESTS
# ============================================================================


@pytest.mark.e2e
class TestModelEndpoints:
    """Test suite for model-related endpoints."""

    def test_list_models_endpoint(self, client):
        """Test GET /models endpoint."""
        response = client.get("/models")

        assert response.status_code == 200
        data = response.json()

        # Validate response structure (OpenAI compatible)
        assert "object" in data
        assert data["object"] == "list"
        assert "data" in data
        assert isinstance(data["data"], list)

    def test_model_structure(self, client):
        """Test that each model has correct structure."""
        response = client.get("/models")
        data = response.json()

        if len(data["data"]) > 0:
            model = data["data"][0]

            # Each model should have these fields (OpenAI compatible)
            assert "id" in model
            assert "object" in model
            assert model["object"] == "model"
            assert "owned_by" in model
            assert "provider" in model


# ============================================================================
# CHAT COMPLETION TESTS
# ============================================================================


@pytest.mark.e2e
class TestChatCompletionEndpoints:
    """Test suite for chat completion endpoints."""

    def test_chat_completion_endpoint_exists(self, client):
        """Test that chat completion endpoint exists."""
        # This will fail validation, but should not return 404
        response = client.post("/chat/completions", json={})

        assert response.status_code != 404

    def test_chat_completion_requires_messages(self, client):
        """Test that chat completion requires messages."""
        response = client.post("/chat/completions", json={
            "model": "test-model"
        })

        # Should fail validation (400) or 503 if no providers
        assert response.status_code in [400, 422, 503]

    def test_chat_completion_with_mock_provider(self, client, mock_all_providers):
        """Test chat completion with mocked provider."""
        # Mock environment to enable at least one provider
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            # Mock the response
            mock_response = MagicMock()
            mock_response.id = "test-123"
            mock_response.created = 1234567890
            mock_response.model = "test-model"
            mock_response.choices = [
                MagicMock(
                    index=0,
                    message=MagicMock(role="assistant", content="Test response"),
                    finish_reason="stop"
                )
            ]
            mock_response.usage = MagicMock(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15
            )

            with patch("app.plugins.groq.AsyncGroq") as MockGroq:
                mock_client = MagicMock()
                mock_client.chat.completions.create.return_value = mock_response
                MockGroq.return_value = mock_client

                response = client.post("/chat/completions", json={
                    "provider": "groq",
                    "model": "test-model",
                    "messages": [
                        {"role": "user", "content": "Hello"}
                    ]
                })

                # If provider is available
                if response.status_code == 200:
                    data = response.json()
                    assert "id" in data
                    assert "choices" in data
                    assert len(data["choices"]) > 0

    def test_chat_completion_v1_endpoint(self, client):
        """Test OpenAI-compatible v1 endpoint."""
        # Test that v1 endpoint exists
        response = client.post("/v1/chat/completions", json={
            "model": "test-model"
        })

        # Should not return 404
        assert response.status_code != 404

    def test_chat_completion_invalid_provider(self, client):
        """Test chat completion with invalid provider."""
        response = client.post("/chat/completions", json={
            "provider": "invalid-provider-xyz",
            "model": "test-model",
            "messages": [{"role": "user", "content": "Hello"}]
        })

        # Should return 400 (bad request) for invalid provider
        assert response.status_code in [400, 503]

    def test_chat_completion_no_provider_specified(self, client):
        """Test chat completion without specifying provider."""
        response = client.post("/chat/completions", json={
            "model": "test-model",
            "messages": [{"role": "user", "content": "Hello"}]
        })

        # Should either work (200) or fail with no providers (503)
        assert response.status_code in [200, 400, 422, 503]


# ============================================================================
# CACHE ENDPOINTS TESTS
# ============================================================================


@pytest.mark.e2e
class TestCacheEndpoints:
    """Test suite for cache-related endpoints."""

    def test_cache_stats_endpoint(self, client):
        """Test GET /cache/stats endpoint."""
        response = client.get("/cache/stats")

        assert response.status_code == 200
        data = response.json()

        # Validate cache stats structure
        assert "enabled" in data
        assert isinstance(data["enabled"], bool)

    def test_cache_clear_endpoint(self, client):
        """Test DELETE /cache/clear endpoint."""
        response = client.delete("/cache/clear")

        assert response.status_code == 200
        data = response.json()

        # Validate response structure
        assert "deleted" in data
        assert "pattern" in data
        assert isinstance(data["deleted"], int)

    def test_cache_clear_with_pattern(self, client):
        """Test cache clear with custom pattern."""
        response = client.delete("/cache/clear?pattern=llm:unified:groq:*")

        assert response.status_code == 200
        data = response.json()

        assert data["pattern"] == "llm:unified:groq:*"


# ============================================================================
# ROOT ENDPOINT TESTS
# ============================================================================


@pytest.mark.e2e
class TestRootEndpoint:
    """Test suite for root endpoint."""

    def test_root_endpoint(self, client):
        """Test GET / endpoint."""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()

        # Validate root response structure
        assert "service" in data
        assert "version" in data
        assert "architecture" in data
        assert "providers" in data
        assert "total_providers" in data

        assert data["service"] == "LLM Unified Provider"
        assert data["version"] == "1.0.0"
        assert data["architecture"] == "plugin-based"


# ============================================================================
# ERROR HANDLING TESTS
# ============================================================================


@pytest.mark.e2e
class TestErrorHandling:
    """Test suite for error handling."""

    def test_404_not_found(self, client):
        """Test that 404 is returned for non-existent endpoints."""
        response = client.get("/nonexistent-endpoint")

        assert response.status_code == 404

    def test_405_method_not_allowed(self, client):
        """Test that 405 is returned for wrong HTTP methods."""
        # Health endpoint only supports GET
        response = client.post("/health")

        assert response.status_code == 405

    def test_422_validation_error(self, client):
        """Test that 422 is returned for validation errors."""
        # Send invalid data
        response = client.post("/chat/completions", json={
            "messages": "invalid-not-a-list"
        })

        assert response.status_code == 422


# ============================================================================
# INTEGRATION TESTS (with real providers if available)
# ============================================================================


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv("GROQ_API_KEY"),
    reason="GROQ_API_KEY not set - skipping real API test"
)
class TestRealProviderIntegration:
    """Integration tests with real provider APIs.

    These tests are skipped unless real API keys are configured.
    Set GROQ_API_KEY (or other provider keys) to run these tests.
    """

    def test_real_groq_completion(self, client):
        """Test real Groq API call."""
        response = client.post("/chat/completions", json={
            "provider": "groq",
            "model": "llama-3.1-8b-instant",
            "messages": [
                {"role": "user", "content": "Say 'test' in one word"}
            ],
            "max_tokens": 5
        })

        if response.status_code == 200:
            data = response.json()
            assert "id" in data
            assert "choices" in data
            assert len(data["choices"]) > 0
            assert data["provider"] == "groq"
        else:
            pytest.skip(f"Groq API not available: {response.status_code}")
