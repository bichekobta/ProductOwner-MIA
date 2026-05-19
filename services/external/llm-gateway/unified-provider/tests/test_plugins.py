"""Tests for LLM Provider Plugins.

This module contains tests for all provider plugins (Groq, DeepSeek, Gemini, Anthropic).
Tests are designed to work with mocked SDKs to avoid real API calls.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.core import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    HealthCheckResponse,
    Message,
    ProviderConfig,
    registry,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def groq_config():
    """Create a Groq provider config."""
    return ProviderConfig(
        name="groq",
        api_key="gsk-test-key",
        timeout_seconds=30.0,
        cache_enabled=False,
    )


@pytest.fixture
def deepseek_config():
    """Create a DeepSeek provider config."""
    return ProviderConfig(
        name="deepseek",
        api_key="sk-test-key",
        timeout_seconds=30.0,
        cache_enabled=False,
    )


@pytest.fixture
def gemini_config():
    """Create a Gemini provider config."""
    return ProviderConfig(
        name="gemini",
        api_key="AIza-test-key",
        timeout_seconds=30.0,
        cache_enabled=False,
    )


@pytest.fixture
def anthropic_config():
    """Create an Anthropic provider config."""
    return ProviderConfig(
        name="anthropic",
        api_key="sk-ant-test-key",
        timeout_seconds=30.0,
        cache_enabled=False,
    )


@pytest.fixture
def sample_request():
    """Create a sample chat completion request."""
    return ChatCompletionRequest(
        model="test-model",
        messages=[
            Message(role="system", content="You are a helpful assistant."),
            Message(role="user", content="Hello!"),
        ],
        temperature=0.7,
        max_tokens=100,
    )


# ============================================================================
# GROQ PLUGIN TESTS
# ============================================================================


class TestGroqPlugin:
    """Test suite for Groq provider plugin."""

    def test_groq_provider_initialization(self, groq_config):
        """Test Groq provider initialization."""
        with patch("app.plugins.groq.AsyncGroq"):
            from app.plugins.groq import GroqProvider

            provider = GroqProvider(groq_config)

            assert provider.name == "groq"
            assert provider.config == groq_config
            assert provider._client is not None

    def test_groq_available_models(self, groq_config):
        """Test getting available models from Groq."""
        with patch("app.plugins.groq.AsyncGroq"):
            from app.plugins.groq import GroqProvider

            provider = GroqProvider(groq_config)
            models = provider.get_available_models()

            assert isinstance(models, list)
            assert len(models) > 0
            assert "llama-3.3-70b-versatile" in models

    @pytest.mark.asyncio
    async def test_groq_chat_completion(self, groq_config, sample_request):
        """Test Groq chat completion."""
        # Mock Groq response
        mock_response = MagicMock()
        mock_response.id = "groq-123"
        mock_response.created = 1234567890
        mock_response.model = "llama-3.3-70b-versatile"
        mock_response.choices = [
            MagicMock(
                index=0,
                message=MagicMock(role="assistant", content="Hello! How can I help?"),
                finish_reason="stop",
            )
        ]
        mock_response.usage = MagicMock(
            prompt_tokens=15, completion_tokens=8, total_tokens=23
        )

        with patch("app.plugins.groq.AsyncGroq") as MockGroq:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.return_value = mock_response
            MockGroq.return_value = mock_client

            from app.plugins.groq import GroqProvider

            provider = GroqProvider(groq_config)
            response = await provider.chat_completion(sample_request)

            assert isinstance(response, ChatCompletionResponse)
            assert response.id == "groq-123"
            assert response.provider == "groq"
            assert len(response.choices) == 1
            assert response.choices[0].message.content == "Hello! How can I help?"
            assert response.usage.total_tokens == 23

    @pytest.mark.asyncio
    async def test_groq_health_check(self, groq_config):
        """Test Groq health check."""
        mock_response = MagicMock()
        mock_response.id = "health-check"

        with patch("app.plugins.groq.AsyncGroq") as MockGroq:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.return_value = mock_response
            MockGroq.return_value = mock_client

            from app.plugins.groq import GroqProvider

            provider = GroqProvider(groq_config)
            health = await provider.health_check()

            assert isinstance(health, HealthCheckResponse)
            assert health.status == "healthy"
            assert health.provider == "groq"
            assert health.latency_ms is not None
            assert health.available_models > 0


# ============================================================================
# DEEPSEEK PLUGIN TESTS
# ============================================================================


class TestDeepSeekPlugin:
    """Test suite for DeepSeek provider plugin."""

    def test_deepseek_provider_initialization(self, deepseek_config):
        """Test DeepSeek provider initialization."""
        with patch("app.plugins.deepseek.AsyncOpenAI"):
            from app.plugins.deepseek import DeepSeekProvider

            provider = DeepSeekProvider(deepseek_config)

            assert provider.name == "deepseek"
            assert provider.config == deepseek_config
            assert provider._client is not None

    def test_deepseek_available_models(self, deepseek_config):
        """Test getting available models from DeepSeek."""
        with patch("app.plugins.deepseek.AsyncOpenAI"):
            from app.plugins.deepseek import DeepSeekProvider

            provider = DeepSeekProvider(deepseek_config)
            models = provider.get_available_models()

            assert isinstance(models, list)
            assert len(models) > 0
            assert "deepseek-chat" in models

    @pytest.mark.asyncio
    async def test_deepseek_chat_completion(self, deepseek_config, sample_request):
        """Test DeepSeek chat completion."""
        # Mock DeepSeek response (OpenAI-compatible)
        mock_response = MagicMock()
        mock_response.id = "deepseek-123"
        mock_response.created = 1234567890
        mock_response.model = "deepseek-chat"
        mock_response.choices = [
            MagicMock(
                index=0,
                message=MagicMock(role="assistant", content="Hello from DeepSeek!"),
                finish_reason="stop",
            )
        ]
        mock_response.usage = MagicMock(
            prompt_tokens=10, completion_tokens=5, total_tokens=15
        )

        with patch("app.plugins.deepseek.AsyncOpenAI") as MockOpenAI:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.return_value = mock_response
            MockOpenAI.return_value = mock_client

            from app.plugins.deepseek import DeepSeekProvider

            provider = DeepSeekProvider(deepseek_config)
            response = await provider.chat_completion(sample_request)

            assert isinstance(response, ChatCompletionResponse)
            assert response.id == "deepseek-123"
            assert response.provider == "deepseek"
            assert response.choices[0].message.content == "Hello from DeepSeek!"


# ============================================================================
# GEMINI PLUGIN TESTS
# ============================================================================


class TestGeminiPlugin:
    """Test suite for Gemini provider plugin."""

    def test_gemini_provider_initialization(self, gemini_config):
        """Test Gemini provider initialization."""
        with patch("app.plugins.gemini.genai.configure"):
            from app.plugins.gemini import GeminiProvider

            provider = GeminiProvider(gemini_config)

            assert provider.name == "gemini"
            assert provider.config == gemini_config

    def test_gemini_available_models(self, gemini_config):
        """Test getting available models from Gemini."""
        with patch("app.plugins.gemini.genai.configure"):
            from app.plugins.gemini import GeminiProvider

            provider = GeminiProvider(gemini_config)
            models = provider.get_available_models()

            assert isinstance(models, list)
            assert len(models) > 0
            assert "gemini-1.5-pro" in models

    def test_gemini_message_conversion(self, gemini_config):
        """Test Gemini message format conversion."""
        with patch("app.plugins.gemini.genai.configure"):
            from app.plugins.gemini import GeminiProvider

            provider = GeminiProvider(gemini_config)

            messages = [
                Message(role="system", content="You are helpful."),
                Message(role="user", content="Hello"),
                Message(role="assistant", content="Hi there!"),
                Message(role="user", content="How are you?"),
            ]

            system_instruction, conversation = provider._convert_messages_to_gemini(
                messages
            )

            assert system_instruction == "You are helpful."
            assert len(conversation) == 3
            assert conversation[0]["role"] == "user"
            assert conversation[1]["role"] == "model"  # Gemini uses "model" not "assistant"
            assert conversation[2]["role"] == "user"

    @pytest.mark.asyncio
    async def test_gemini_chat_completion(self, gemini_config, sample_request):
        """Test Gemini chat completion."""
        # Mock Gemini response
        mock_response = MagicMock()
        mock_response.text = "Hello from Gemini!"

        with patch("app.plugins.gemini.genai.configure"):
            with patch("app.plugins.gemini.genai.GenerativeModel") as MockModel:
                mock_model = MagicMock()
                mock_model.generate_content.return_value = mock_response
                MockModel.return_value = mock_model

                from app.plugins.gemini import GeminiProvider

                provider = GeminiProvider(gemini_config)
                response = await provider.chat_completion(sample_request)

                assert isinstance(response, ChatCompletionResponse)
                assert response.provider == "gemini"
                assert response.choices[0].message.content == "Hello from Gemini!"


# ============================================================================
# ANTHROPIC PLUGIN TESTS
# ============================================================================


class TestAnthropicPlugin:
    """Test suite for Anthropic provider plugin."""

    def test_anthropic_provider_initialization(self, anthropic_config):
        """Test Anthropic provider initialization."""
        with patch("app.plugins.anthropic.AsyncAnthropic"):
            from app.plugins.anthropic import AnthropicProvider

            provider = AnthropicProvider(anthropic_config)

            assert provider.name == "anthropic"
            assert provider.config == anthropic_config
            assert provider._client is not None

    def test_anthropic_available_models(self, anthropic_config):
        """Test getting available models from Anthropic."""
        with patch("app.plugins.anthropic.AsyncAnthropic"):
            from app.plugins.anthropic import AnthropicProvider

            provider = AnthropicProvider(anthropic_config)
            models = provider.get_available_models()

            assert isinstance(models, list)
            assert len(models) > 0
            assert "claude-3-5-sonnet-20241022" in models

    def test_anthropic_message_conversion(self, anthropic_config):
        """Test Anthropic message format conversion."""
        with patch("app.plugins.anthropic.AsyncAnthropic"):
            from app.plugins.anthropic import AnthropicProvider

            provider = AnthropicProvider(anthropic_config)

            messages = [
                Message(role="system", content="You are helpful."),
                Message(role="user", content="Hello"),
                Message(role="assistant", content="Hi!"),
            ]

            system_message, conversation = provider._convert_messages_to_anthropic(
                messages
            )

            assert system_message == "You are helpful."
            assert len(conversation) == 2
            assert conversation[0]["role"] == "user"
            assert conversation[1]["role"] == "assistant"

    @pytest.mark.asyncio
    async def test_anthropic_chat_completion(self, anthropic_config, sample_request):
        """Test Anthropic chat completion."""
        # Mock Anthropic response
        mock_content_block = MagicMock()
        mock_content_block.text = "Hello from Claude!"

        mock_response = MagicMock()
        mock_response.id = "claude-123"
        mock_response.model = "claude-3-5-sonnet-20241022"
        mock_response.content = [mock_content_block]
        mock_response.stop_reason = "end_turn"
        mock_response.usage = MagicMock(input_tokens=12, output_tokens=6)

        with patch("app.plugins.anthropic.AsyncAnthropic") as MockAnthropic:
            mock_client = AsyncMock()
            mock_client.messages.create.return_value = mock_response
            MockAnthropic.return_value = mock_client

            from app.plugins.anthropic import AnthropicProvider

            provider = AnthropicProvider(anthropic_config)
            response = await provider.chat_completion(sample_request)

            assert isinstance(response, ChatCompletionResponse)
            assert response.id == "claude-123"
            assert response.provider == "anthropic"
            assert response.choices[0].message.content == "Hello from Claude!"
            assert response.usage.prompt_tokens == 12
            assert response.usage.completion_tokens == 6


# ============================================================================
# PLUGIN REGISTRATION TESTS
# ============================================================================


class TestPluginRegistration:
    """Test suite for plugin auto-registration."""

    def test_all_plugins_registered(self):
        """Test that all plugins are registered on import."""
        # Clear registry first
        registry.clear_all()

        # Import plugins module (triggers auto-registration)
        from app import plugins

        # Check all plugins are registered
        registered_providers = registry.list_providers()

        assert "groq" in registered_providers
        assert "deepseek" in registered_providers
        assert "gemini" in registered_providers
        assert "anthropic" in registered_providers

    def test_plugin_classes_retrievable(self):
        """Test that plugin classes can be retrieved from registry."""
        from app import plugins
        from app.plugins.groq import GroqProvider
        from app.plugins.deepseek import DeepSeekProvider
        from app.plugins.gemini import GeminiProvider
        from app.plugins.anthropic import AnthropicProvider

        # Get classes from registry
        groq_class = registry.get("groq")
        deepseek_class = registry.get("deepseek")
        gemini_class = registry.get("gemini")
        anthropic_class = registry.get("anthropic")

        assert groq_class == GroqProvider
        assert deepseek_class == DeepSeekProvider
        assert gemini_class == GeminiProvider
        assert anthropic_class == AnthropicProvider


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestPluginIntegration:
    """Integration tests for plugins with ProviderFactory."""

    @pytest.mark.asyncio
    async def test_create_provider_via_factory(self, monkeypatch):
        """Test creating a provider instance via ProviderFactory."""
        monkeypatch.setenv("GROQ_API_KEY", "gsk-test-key")

        from app.core import ProviderFactory
        from app import plugins

        # Create provider via factory
        with patch("app.plugins.groq.AsyncGroq"):
            provider = ProviderFactory.create_provider("groq")

            assert provider.name == "groq"
            assert provider.config.api_key == "gsk-test-key"

    @pytest.mark.asyncio
    async def test_create_all_providers_via_factory(self, monkeypatch):
        """Test creating all providers via ProviderFactory."""
        monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")

        from app.core import ProviderFactory
        from app import plugins

        # Create all enabled providers
        with patch("app.plugins.groq.AsyncGroq"):
            with patch("app.plugins.deepseek.AsyncOpenAI"):
                providers = ProviderFactory.create_all_providers(
                    enabled_providers=["groq", "deepseek"]
                )

                assert len(providers) == 2
                assert "groq" in providers
                assert "deepseek" in providers
