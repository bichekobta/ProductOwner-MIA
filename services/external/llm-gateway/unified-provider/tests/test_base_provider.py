"""Tests for BaseLLMProvider abstract base class.

This module tests the abstract base class and Pydantic models that all
provider plugins must implement.
"""

import pytest
from pydantic import ValidationError

from app.core import (
    BaseLLMProvider,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    HealthCheckResponse,
    Message,
    ProviderConfig,
    Usage,
)


# ============================================================================
# PROVIDER CONFIG TESTS
# ============================================================================


class TestProviderConfig:
    """Test suite for ProviderConfig model."""

    def test_create_valid_config(self):
        """Test creating a valid ProviderConfig."""
        config = ProviderConfig(
            name="test-provider",
            api_key="sk-test123",
            timeout_seconds=30.0,
            cache_enabled=True,
            cache_ttl_seconds=300,
        )

        assert config.name == "test-provider"
        assert config.api_key == "sk-test123"
        assert config.timeout_seconds == 30.0
        assert config.cache_enabled is True
        assert config.cache_ttl_seconds == 300

    def test_config_with_defaults(self):
        """Test ProviderConfig with default values."""
        config = ProviderConfig(name="test", api_key="key")

        assert config.name == "test"
        assert config.api_key == "key"
        assert config.timeout_seconds == 30.0  # Default
        assert config.cache_enabled is True  # Default
        assert config.cache_ttl_seconds == 300  # Default

    def test_config_missing_required_fields(self):
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            ProviderConfig()  # Missing name and api_key

        with pytest.raises(ValidationError):
            ProviderConfig(name="test")  # Missing api_key

        with pytest.raises(ValidationError):
            ProviderConfig(api_key="key")  # Missing name

    def test_config_invalid_types(self):
        """Test that invalid types raise ValidationError."""
        with pytest.raises(ValidationError):
            ProviderConfig(
                name="test", api_key="key", timeout_seconds="invalid"  # Should be float
            )

        with pytest.raises(ValidationError):
            ProviderConfig(
                name="test", api_key="key", cache_enabled="yes"  # Should be bool
            )


# ============================================================================
# MESSAGE MODEL TESTS
# ============================================================================


class TestMessage:
    """Test suite for Message model."""

    def test_create_user_message(self):
        """Test creating a user message."""
        msg = Message(role="user", content="Hello!")

        assert msg.role == "user"
        assert msg.content == "Hello!"

    def test_create_system_message(self):
        """Test creating a system message."""
        msg = Message(role="system", content="You are helpful.")

        assert msg.role == "system"
        assert msg.content == "You are helpful."

    def test_create_assistant_message(self):
        """Test creating an assistant message."""
        msg = Message(role="assistant", content="Hi there!")

        assert msg.role == "assistant"
        assert msg.content == "Hi there!"

    def test_message_missing_required_fields(self):
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            Message()  # Missing role and content

        with pytest.raises(ValidationError):
            Message(role="user")  # Missing content

        with pytest.raises(ValidationError):
            Message(content="Hello")  # Missing role


# ============================================================================
# CHAT COMPLETION REQUEST TESTS
# ============================================================================


class TestChatCompletionRequest:
    """Test suite for ChatCompletionRequest model."""

    def test_create_valid_request(self):
        """Test creating a valid chat completion request."""
        req = ChatCompletionRequest(
            model="gpt-3.5-turbo",
            messages=[Message(role="user", content="Hello")],
            temperature=0.7,
            max_tokens=100,
            top_p=0.9,
            stream=False,
        )

        assert req.model == "gpt-3.5-turbo"
        assert len(req.messages) == 1
        assert req.messages[0].role == "user"
        assert req.temperature == 0.7
        assert req.max_tokens == 100
        assert req.top_p == 0.9
        assert req.stream is False

    def test_request_with_defaults(self):
        """Test request with default optional values."""
        req = ChatCompletionRequest(
            model="test-model", messages=[Message(role="user", content="Hi")]
        )

        assert req.model == "test-model"
        assert len(req.messages) == 1
        assert req.temperature == 1.0  # Default
        assert req.max_tokens is None  # Default
        assert req.top_p == 1.0  # Default
        assert req.stream is False  # Default

    def test_request_with_multiple_messages(self):
        """Test request with multiple messages."""
        req = ChatCompletionRequest(
            model="test-model",
            messages=[
                Message(role="system", content="You are helpful."),
                Message(role="user", content="Hi"),
                Message(role="assistant", content="Hello!"),
                Message(role="user", content="How are you?"),
            ],
        )

        assert len(req.messages) == 4
        assert req.messages[0].role == "system"
        assert req.messages[1].role == "user"
        assert req.messages[2].role == "assistant"
        assert req.messages[3].role == "user"

    def test_request_missing_required_fields(self):
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            ChatCompletionRequest()  # Missing model and messages

        with pytest.raises(ValidationError):
            ChatCompletionRequest(model="test")  # Missing messages

        with pytest.raises(ValidationError):
            ChatCompletionRequest(
                messages=[Message(role="user", content="Hi")]
            )  # Missing model

    def test_request_empty_messages(self):
        """Test that empty messages list raises ValidationError."""
        with pytest.raises(ValidationError):
            ChatCompletionRequest(model="test", messages=[])


# ============================================================================
# USAGE MODEL TESTS
# ============================================================================


class TestUsage:
    """Test suite for Usage model."""

    def test_create_usage(self):
        """Test creating a Usage object."""
        usage = Usage(prompt_tokens=10, completion_tokens=20, total_tokens=30)

        assert usage.prompt_tokens == 10
        assert usage.completion_tokens == 20
        assert usage.total_tokens == 30

    def test_usage_missing_fields(self):
        """Test that missing fields raise ValidationError."""
        with pytest.raises(ValidationError):
            Usage()  # Missing all fields

        with pytest.raises(ValidationError):
            Usage(prompt_tokens=10)  # Missing other fields


# ============================================================================
# CHOICE MODEL TESTS
# ============================================================================


class TestChoice:
    """Test suite for Choice model."""

    def test_create_choice(self):
        """Test creating a Choice object."""
        choice = Choice(
            index=0,
            message=Message(role="assistant", content="Hello!"),
            finish_reason="stop",
        )

        assert choice.index == 0
        assert choice.message.role == "assistant"
        assert choice.message.content == "Hello!"
        assert choice.finish_reason == "stop"

    def test_choice_with_null_finish_reason(self):
        """Test choice with null finish_reason (streaming)."""
        choice = Choice(
            index=0,
            message=Message(role="assistant", content="Partial..."),
            finish_reason=None,
        )

        assert choice.index == 0
        assert choice.finish_reason is None


# ============================================================================
# CHAT COMPLETION RESPONSE TESTS
# ============================================================================


class TestChatCompletionResponse:
    """Test suite for ChatCompletionResponse model."""

    def test_create_valid_response(self):
        """Test creating a valid response."""
        response = ChatCompletionResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="gpt-3.5-turbo",
            choices=[
                Choice(
                    index=0,
                    message=Message(role="assistant", content="Hello!"),
                    finish_reason="stop",
                )
            ],
            usage=Usage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
            provider="openai",
        )

        assert response.id == "chatcmpl-123"
        assert response.object == "chat.completion"
        assert response.created == 1234567890
        assert response.model == "gpt-3.5-turbo"
        assert len(response.choices) == 1
        assert response.usage.total_tokens == 15
        assert response.provider == "openai"
        assert response.cached is False  # Default

    def test_response_with_cached_flag(self):
        """Test response with cached=True."""
        response = ChatCompletionResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="test-model",
            choices=[
                Choice(
                    index=0,
                    message=Message(role="assistant", content="Cached response"),
                    finish_reason="stop",
                )
            ],
            usage=Usage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
            provider="test",
            cached=True,
        )

        assert response.cached is True

    def test_response_missing_required_fields(self):
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            ChatCompletionResponse()  # Missing all fields


# ============================================================================
# HEALTH CHECK RESPONSE TESTS
# ============================================================================


class TestHealthCheckResponse:
    """Test suite for HealthCheckResponse model."""

    def test_create_healthy_response(self):
        """Test creating a healthy response."""
        health = HealthCheckResponse(
            status="healthy", provider="test", latency_ms=1.5, available_models=10
        )

        assert health.status == "healthy"
        assert health.provider == "test"
        assert health.latency_ms == 1.5
        assert health.available_models == 10
        assert health.error is None

    def test_create_unhealthy_response(self):
        """Test creating an unhealthy response with error."""
        health = HealthCheckResponse(
            status="unhealthy",
            provider="test",
            latency_ms=None,
            available_models=0,
            error="Connection timeout",
        )

        assert health.status == "unhealthy"
        assert health.latency_ms is None
        assert health.available_models == 0
        assert health.error == "Connection timeout"


# ============================================================================
# BASE PROVIDER ABSTRACT CLASS TESTS
# ============================================================================


class TestBaseLLMProvider:
    """Test suite for BaseLLMProvider abstract base class."""

    def test_cannot_instantiate_abstract_class(self):
        """Test that BaseLLMProvider cannot be instantiated directly."""
        config = ProviderConfig(name="test", api_key="key")

        with pytest.raises(TypeError):
            # Cannot instantiate abstract class
            BaseLLMProvider(config)

    def test_concrete_implementation_required_methods(self, sample_provider_config):
        """Test that concrete implementation must implement all abstract methods."""

        # Create incomplete implementation (missing some methods)
        class IncompleteProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                pass
            # Missing: chat_completion_stream, get_available_models, health_check

        # Should raise TypeError because not all abstract methods are implemented
        with pytest.raises(TypeError):
            IncompleteProvider(sample_provider_config)

    def test_concrete_implementation_all_methods(self, sample_provider_config):
        """Test that concrete implementation with all methods works."""

        # Create complete implementation
        class CompleteProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                return ChatCompletionResponse(
                    id="test-1",
                    object="chat.completion",
                    created=123,
                    model=request.model,
                    choices=[
                        Choice(
                            index=0,
                            message=Message(role="assistant", content="Test"),
                            finish_reason="stop",
                        )
                    ],
                    usage=Usage(prompt_tokens=5, completion_tokens=5, total_tokens=10),
                    provider=self.name,
                )

            async def chat_completion_stream(self, request):
                yield {"test": "chunk"}

            def get_available_models(self):
                return ["model-1", "model-2"]

            async def health_check(self):
                return HealthCheckResponse(
                    status="healthy",
                    provider=self.name,
                    latency_ms=1.0,
                    available_models=2,
                )

        # Should work without errors
        provider = CompleteProvider(sample_provider_config)

        assert provider.name == sample_provider_config.name
        assert provider.config == sample_provider_config
        assert provider._client is None  # Not initialized yet

    @pytest.mark.asyncio
    async def test_concrete_provider_chat_completion(
        self, sample_provider_config, sample_chat_request
    ):
        """Test that concrete provider can perform chat completion."""

        class TestProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                return ChatCompletionResponse(
                    id="test-response",
                    object="chat.completion",
                    created=1234567890,
                    model=request.model,
                    choices=[
                        Choice(
                            index=0,
                            message=Message(
                                role="assistant", content="Test response content"
                            ),
                            finish_reason="stop",
                        )
                    ],
                    usage=Usage(prompt_tokens=10, completion_tokens=8, total_tokens=18),
                    provider=self.name,
                )

            async def chat_completion_stream(self, request):
                yield {"test": "chunk"}

            def get_available_models(self):
                return ["test-model"]

            async def health_check(self):
                return HealthCheckResponse(
                    status="healthy",
                    provider=self.name,
                    latency_ms=1.0,
                    available_models=1,
                )

        provider = TestProvider(sample_provider_config)
        response = await provider.chat_completion(sample_chat_request)

        assert isinstance(response, ChatCompletionResponse)
        assert response.id == "test-response"
        assert response.model == sample_chat_request.model
        assert len(response.choices) == 1
        assert response.choices[0].message.role == "assistant"
        assert response.choices[0].message.content == "Test response content"
        assert response.usage.total_tokens == 18
        assert response.provider == sample_provider_config.name

    @pytest.mark.asyncio
    async def test_concrete_provider_health_check(self, sample_provider_config):
        """Test that concrete provider can perform health check."""

        class TestProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                pass

            async def chat_completion_stream(self, request):
                yield {"test": "chunk"}

            def get_available_models(self):
                return ["model-1", "model-2", "model-3"]

            async def health_check(self):
                return HealthCheckResponse(
                    status="healthy",
                    provider=self.name,
                    latency_ms=2.5,
                    available_models=len(self.get_available_models()),
                )

        provider = TestProvider(sample_provider_config)
        health = await provider.health_check()

        assert isinstance(health, HealthCheckResponse)
        assert health.status == "healthy"
        assert health.provider == sample_provider_config.name
        assert health.latency_ms == 2.5
        assert health.available_models == 3

    def test_concrete_provider_get_available_models(self, sample_provider_config):
        """Test that concrete provider can return available models."""

        class TestProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                pass

            async def chat_completion_stream(self, request):
                yield {}

            def get_available_models(self):
                return [
                    "model-alpha",
                    "model-beta",
                    "model-gamma",
                ]

            async def health_check(self):
                return HealthCheckResponse(
                    status="healthy", provider=self.name, latency_ms=1.0, available_models=3
                )

        provider = TestProvider(sample_provider_config)
        models = provider.get_available_models()

        assert isinstance(models, list)
        assert len(models) == 3
        assert "model-alpha" in models
        assert "model-beta" in models
        assert "model-gamma" in models
