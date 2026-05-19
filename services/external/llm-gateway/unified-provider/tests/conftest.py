"""Pytest configuration and shared fixtures.

This module provides common fixtures used across all tests.
"""

import os
from typing import Any, AsyncIterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from redis import Redis

# ============================================================================
# ENVIRONMENT SETUP
# ============================================================================


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    """Set up test environment variables for all tests.

    This fixture runs automatically before each test.
    """
    # Set test environment
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("DEBUG", "true")

    # Redis cache (disabled by default for tests)
    monkeypatch.setenv("ENABLE_CACHE", "false")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/15")  # Test DB
    monkeypatch.setenv("CACHE_TTL_SECONDS", "60")

    # Provider settings
    monkeypatch.setenv("ENABLED_PROVIDERS", "groq,deepseek")
    monkeypatch.setenv("PROVIDER_TIMEOUT_SECONDS", "10.0")
    monkeypatch.setenv("PROVIDER_MAX_RETRIES", "2")

    # Mock API keys
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key")

    # CORS
    monkeypatch.setenv("CORS_ORIGINS", "*")


# ============================================================================
# MOCK REDIS CLIENT
# ============================================================================


@pytest.fixture
def mock_redis():
    """Create a mock Redis client for testing.

    Returns:
        MagicMock: Mock Redis client with common methods
    """
    mock = MagicMock(spec=Redis)

    # Mock storage
    storage = {}

    # Mock methods
    def mock_get(key):
        return storage.get(key)

    def mock_setex(key, ttl, value):
        storage[key] = value
        return True

    def mock_delete(key):
        if key in storage:
            del storage[key]
            return 1
        return 0

    def mock_ping():
        return True

    def mock_scan_iter(match=None, count=100):
        """Mock scan_iter for pattern matching."""
        if match:
            # Simple pattern matching (supports * wildcard)
            pattern = match.replace("*", "")
            return (k for k in storage.keys() if k.startswith(pattern))
        return iter(storage.keys())

    def mock_info(section=None):
        """Mock Redis info command."""
        if section == "stats":
            return {"db0": {"keys": len(storage)}}
        elif section == "memory":
            return {"used_memory": 1024 * len(storage)}
        return {}

    mock.get.side_effect = mock_get
    mock.setex.side_effect = mock_setex
    mock.delete.side_effect = mock_delete
    mock.ping.side_effect = mock_ping
    mock.scan_iter.side_effect = mock_scan_iter
    mock.info.side_effect = mock_info

    # Store reference to storage for test assertions
    mock._storage = storage

    return mock


# ============================================================================
# MOCK PROVIDER
# ============================================================================


class MockProvider:
    """Mock LLM provider for testing.

    This mock provider implements the BaseLLMProvider interface for testing
    without making real API calls.
    """

    def __init__(self, config):
        """Initialize mock provider."""
        self.config = config
        self.name = config.name
        self._client = MagicMock()
        self.call_count = 0

    async def chat_completion(self, request):
        """Mock chat completion."""
        from app.core import ChatCompletionResponse, Choice, Message, Usage

        self.call_count += 1

        return ChatCompletionResponse(
            id=f"mock-{self.call_count}",
            object="chat.completion",
            created=1234567890,
            model=request.model,
            choices=[
                Choice(
                    index=0,
                    message=Message(
                        role="assistant", content=f"Mock response from {self.name}"
                    ),
                    finish_reason="stop",
                )
            ],
            usage=Usage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
            provider=self.name,
        )

    async def chat_completion_stream(self, request) -> AsyncIterator[dict[str, Any]]:
        """Mock streaming chat completion."""
        yield {
            "id": "mock-stream-1",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": request.model,
            "choices": [
                {
                    "index": 0,
                    "delta": {"role": "assistant", "content": "Mock "},
                    "finish_reason": None,
                }
            ],
        }
        yield {
            "id": "mock-stream-1",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": request.model,
            "choices": [
                {
                    "index": 0,
                    "delta": {"content": "streaming response"},
                    "finish_reason": None,
                }
            ],
        }
        yield {
            "id": "mock-stream-1",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": request.model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }

    def get_available_models(self) -> list[str]:
        """Mock available models."""
        return [f"{self.name}-model-1", f"{self.name}-model-2"]

    async def health_check(self):
        """Mock health check."""
        from app.core import HealthCheckResponse

        return HealthCheckResponse(
            status="healthy", provider=self.name, latency_ms=1.5, available_models=2
        )


@pytest.fixture
def mock_provider():
    """Create a mock provider instance.

    Returns:
        MockProvider: Mock provider for testing
    """
    from app.core import ProviderConfig

    config = ProviderConfig(
        name="mock-provider",
        api_key="test-key",
        timeout_seconds=10.0,
        cache_enabled=False,
        cache_ttl_seconds=300,
    )

    return MockProvider(config)


# ============================================================================
# SAMPLE DATA
# ============================================================================


@pytest.fixture
def sample_chat_request():
    """Create a sample ChatCompletionRequest for testing.

    Returns:
        ChatCompletionRequest: Sample request object
    """
    from app.core import ChatCompletionRequest, Message

    return ChatCompletionRequest(
        model="test-model",
        messages=[
            Message(role="system", content="You are a helpful assistant."),
            Message(role="user", content="Hello, how are you?"),
        ],
        temperature=0.7,
        max_tokens=100,
        top_p=1.0,
        stream=False,
    )


@pytest.fixture
def sample_provider_config():
    """Create a sample ProviderConfig for testing.

    Returns:
        ProviderConfig: Sample config object
    """
    from app.core import ProviderConfig

    return ProviderConfig(
        name="test-provider",
        api_key="test-api-key-12345",
        timeout_seconds=30.0,
        cache_enabled=True,
        cache_ttl_seconds=300,
    )


# ============================================================================
# ASYNC HELPERS
# ============================================================================


@pytest.fixture
def async_mock():
    """Create an AsyncMock for testing async functions.

    Returns:
        AsyncMock: Mock for async functions
    """
    return AsyncMock()
