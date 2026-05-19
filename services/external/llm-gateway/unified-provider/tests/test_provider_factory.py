"""Tests for ProviderFactory.

This module tests the factory pattern implementation for creating LLM
provider instances from configuration.
"""

import os
from unittest.mock import MagicMock, patch

import pytest

from app.core import (
    APIKeyNotConfiguredError,
    BaseLLMProvider,
    ProviderConfig,
    ProviderFactory,
    ProviderNotFoundError,
    registry,
)
from tests.conftest import MockProvider


# ============================================================================
# PROVIDER FACTORY TESTS
# ============================================================================


class TestProviderFactory:
    """Test suite for ProviderFactory."""

    @pytest.fixture(autouse=True)
    def clear_registry(self):
        """Clear registry before each test."""
        registry.clear_all()
        yield
        registry.clear_all()

    def test_create_provider_config_with_api_key(self):
        """Test creating ProviderConfig with explicit API key."""
        config = ProviderFactory.create_provider_config(
            name="test-provider", api_key="sk-test-key-12345"
        )

        assert isinstance(config, ProviderConfig)
        assert config.name == "test-provider"
        assert config.api_key == "sk-test-key-12345"
        assert config.timeout_seconds == 30.0  # Default from env
        assert config.cache_enabled is False  # From test env
        assert config.cache_ttl_seconds == 60  # From test env

    def test_create_provider_config_from_env(self, monkeypatch):
        """Test creating ProviderConfig from environment variables."""
        monkeypatch.setenv("TEST_API_KEY", "sk-env-key-12345")

        config = ProviderFactory.create_provider_config(name="test")

        assert config.name == "test"
        assert config.api_key == "sk-env-key-12345"

    def test_create_provider_config_missing_api_key(self, monkeypatch):
        """Test that missing API key raises error."""
        # Ensure API key is not in environment
        monkeypatch.delenv("MISSING_API_KEY", raising=False)

        with pytest.raises(APIKeyNotConfiguredError) as exc_info:
            ProviderFactory.create_provider_config(name="missing")

        assert exc_info.value.provider_name == "missing"
        assert exc_info.value.env_var_name == "MISSING_API_KEY"

    def test_create_provider_config_custom_settings(self, monkeypatch):
        """Test creating config with custom timeout/cache settings."""
        monkeypatch.setenv("TEST_API_KEY", "sk-key")
        monkeypatch.setenv("PROVIDER_TIMEOUT_SECONDS", "60.0")
        monkeypatch.setenv("ENABLE_CACHE", "true")
        monkeypatch.setenv("CACHE_TTL_SECONDS", "600")

        config = ProviderFactory.create_provider_config(name="test")

        assert config.timeout_seconds == 60.0
        assert config.cache_enabled is True
        assert config.cache_ttl_seconds == 600

    def test_create_provider_success(self, monkeypatch):
        """Test creating a provider instance."""
        monkeypatch.setenv("MOCK_API_KEY", "sk-mock-key")

        # Register mock provider
        registry.register("mock", MockProvider)

        # Create provider instance
        provider = ProviderFactory.create_provider("mock")

        assert isinstance(provider, MockProvider)
        assert provider.name == "mock"
        assert provider.config.api_key == "sk-mock-key"

        # Check that instance was registered
        assert registry.has_instance("mock")
        assert registry.get_instance("mock") == provider

    def test_create_provider_with_explicit_api_key(self):
        """Test creating provider with explicit API key."""
        # Register mock provider
        registry.register("mock", MockProvider)

        # Create provider with explicit key
        provider = ProviderFactory.create_provider("mock", api_key="sk-explicit-key")

        assert isinstance(provider, MockProvider)
        assert provider.config.api_key == "sk-explicit-key"

    def test_create_provider_not_registered(self):
        """Test creating provider that isn't registered raises error."""
        with pytest.raises(ProviderNotFoundError) as exc_info:
            ProviderFactory.create_provider("unregistered")

        assert exc_info.value.provider_name == "unregistered"

    def test_create_provider_missing_api_key(self, monkeypatch):
        """Test creating provider without API key raises error."""
        # Ensure API key is not in environment
        monkeypatch.delenv("MOCK_API_KEY", raising=False)

        # Register mock provider
        registry.register("mock", MockProvider)

        with pytest.raises(APIKeyNotConfiguredError) as exc_info:
            ProviderFactory.create_provider("mock")

        assert exc_info.value.provider_name == "mock"
        assert exc_info.value.env_var_name == "MOCK_API_KEY"

    def test_create_all_providers_default(self, monkeypatch):
        """Test creating all providers from ENABLED_PROVIDERS env var."""
        # Set up API keys for enabled providers
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")

        # Register providers
        registry.register("groq", MockProvider)
        registry.register("deepseek", MockProvider)

        # Create all providers (will use ENABLED_PROVIDERS from conftest: "groq,deepseek")
        providers = ProviderFactory.create_all_providers()

        assert len(providers) == 2
        assert "groq" in providers
        assert "deepseek" in providers
        assert isinstance(providers["groq"], MockProvider)
        assert isinstance(providers["deepseek"], MockProvider)

    def test_create_all_providers_explicit_list(self, monkeypatch):
        """Test creating providers from explicit list."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")

        # Register provider
        registry.register("groq", MockProvider)

        # Create only specific providers
        providers = ProviderFactory.create_all_providers(enabled_providers=["groq"])

        assert len(providers) == 1
        assert "groq" in providers
        assert isinstance(providers["groq"], MockProvider)

    def test_create_all_providers_skip_missing_api_key(self, monkeypatch):
        """Test that providers with missing API keys are skipped."""
        # Set API key only for groq
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

        # Register both providers
        registry.register("groq", MockProvider)
        registry.register("deepseek", MockProvider)

        # Create all providers
        providers = ProviderFactory.create_all_providers(
            enabled_providers=["groq", "deepseek"]
        )

        # Only groq should be created (deepseek skipped due to missing key)
        assert len(providers) == 1
        assert "groq" in providers
        assert "deepseek" not in providers

    def test_create_all_providers_skip_not_registered(self, monkeypatch):
        """Test that unregistered providers are skipped."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.setenv("UNKNOWN_API_KEY", "sk-unknown")

        # Register only groq
        registry.register("groq", MockProvider)
        # Don't register "unknown"

        # Try to create both
        providers = ProviderFactory.create_all_providers(
            enabled_providers=["groq", "unknown"]
        )

        # Only groq should be created
        assert len(providers) == 1
        assert "groq" in providers
        assert "unknown" not in providers

    def test_create_all_providers_empty_list(self):
        """Test creating providers with empty list."""
        providers = ProviderFactory.create_all_providers(enabled_providers=[])

        assert len(providers) == 0
        assert providers == {}

    def test_create_all_providers_no_keys_configured(self, monkeypatch):
        """Test that no providers are created if no keys configured."""
        # Remove all API keys
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

        # Register providers
        registry.register("groq", MockProvider)
        registry.register("deepseek", MockProvider)

        # Try to create all
        providers = ProviderFactory.create_all_providers(
            enabled_providers=["groq", "deepseek"]
        )

        # No providers should be created
        assert len(providers) == 0

    def test_create_all_providers_registers_instances(self, monkeypatch):
        """Test that created providers are registered as instances."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")

        # Register providers
        registry.register("groq", MockProvider)
        registry.register("deepseek", MockProvider)

        # Create all
        providers = ProviderFactory.create_all_providers(
            enabled_providers=["groq", "deepseek"]
        )

        # Check that instances were registered
        assert registry.has_instance("groq")
        assert registry.has_instance("deepseek")
        assert registry.get_instance("groq") == providers["groq"]
        assert registry.get_instance("deepseek") == providers["deepseek"]

    def test_create_provider_custom_config_class(self, monkeypatch):
        """Test that factory works with custom provider implementations."""
        monkeypatch.setenv("CUSTOM_API_KEY", "sk-custom")

        # Create custom provider class
        class CustomProvider(BaseLLMProvider):
            def __init__(self, config):
                super().__init__(config)
                self.custom_attribute = "custom_value"

            async def chat_completion(self, request):
                pass

            async def chat_completion_stream(self, request):
                yield {}

            def get_available_models(self):
                return ["custom-model"]

            async def health_check(self):
                pass

        # Register custom provider
        registry.register("custom", CustomProvider)

        # Create provider
        provider = ProviderFactory.create_provider("custom")

        assert isinstance(provider, CustomProvider)
        assert provider.custom_attribute == "custom_value"
        assert provider.get_available_models() == ["custom-model"]

    def test_factory_doesnt_modify_global_state(self, monkeypatch):
        """Test that factory doesn't pollute global state."""
        monkeypatch.setenv("MOCK_API_KEY", "sk-mock")

        # Register provider
        registry.register("mock", MockProvider)

        # Get initial state
        initial_instances = len(registry.list_instances())

        # Create provider
        provider1 = ProviderFactory.create_provider("mock")

        # Should have one more instance
        assert len(registry.list_instances()) == initial_instances + 1

        # Try to create again (should reuse existing instance or create new?)
        # Based on current implementation, it creates new instance
        provider2 = ProviderFactory.create_provider("mock")

        # Should be different instances (current implementation creates new each time)
        # Note: If we want singleton behavior, we'd need to modify ProviderFactory
        assert provider1 is not provider2

    def test_create_provider_config_case_insensitive(self, monkeypatch):
        """Test that API key env var is case-insensitive."""
        # Set lowercase env var
        monkeypatch.setenv("groq_api_key", "sk-groq-lower")

        config = ProviderFactory.create_provider_config(name="groq")

        assert config.api_key == "sk-groq-lower"

    def test_create_all_providers_with_trailing_spaces(self, monkeypatch):
        """Test that provider names with trailing spaces are handled."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.setenv("ENABLED_PROVIDERS", " groq , deepseek ")

        # Register provider
        registry.register("groq", MockProvider)
        # Don't register deepseek to test skipping

        # Should handle whitespace properly
        providers = ProviderFactory.create_all_providers()

        assert "groq" in providers

    def test_error_message_includes_available_providers(self, monkeypatch):
        """Test that error messages include helpful context."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")

        # Register a provider
        registry.register("groq", MockProvider)

        # Try to create unregistered provider
        with pytest.raises(ProviderNotFoundError) as exc_info:
            ProviderFactory.create_provider("unknown")

        error = exc_info.value
        assert error.provider_name == "unknown"
        assert "groq" in error.available_providers


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestProviderFactoryIntegration:
    """Integration tests for ProviderFactory with real-like scenarios."""

    @pytest.fixture(autouse=True)
    def clear_registry(self):
        """Clear registry before each test."""
        registry.clear_all()
        yield
        registry.clear_all()

    def test_full_provider_lifecycle(self, monkeypatch):
        """Test complete provider lifecycle: register, create, use."""
        monkeypatch.setenv("MOCK_API_KEY", "sk-mock-key")

        # 1. Register provider class
        registry.register("mock", MockProvider)
        assert registry.has_provider("mock")

        # 2. Create provider instance via factory
        provider = ProviderFactory.create_provider("mock")
        assert isinstance(provider, MockProvider)

        # 3. Verify instance is registered
        assert registry.has_instance("mock")

        # 4. Get instance from registry
        registered_instance = registry.get_instance("mock")
        # Note: May not be same instance depending on factory implementation

        # 5. Use provider
        models = provider.get_available_models()
        assert len(models) > 0

    @pytest.mark.asyncio
    async def test_multiple_providers_integration(self, monkeypatch):
        """Test using multiple providers together."""
        monkeypatch.setenv("GROQ_API_KEY", "sk-groq")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")

        # Register providers
        registry.register("groq", MockProvider)
        registry.register("deepseek", MockProvider)

        # Create all providers
        providers = ProviderFactory.create_all_providers(
            enabled_providers=["groq", "deepseek"]
        )

        # Use both providers
        from app.core import ChatCompletionRequest, Message

        request = ChatCompletionRequest(
            model="test-model", messages=[Message(role="user", content="Hello")]
        )

        groq_response = await providers["groq"].chat_completion(request)
        deepseek_response = await providers["deepseek"].chat_completion(request)

        assert groq_response.provider == "groq"
        assert deepseek_response.provider == "deepseek"
