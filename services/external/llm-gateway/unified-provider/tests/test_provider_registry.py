"""Tests for ProviderRegistry.

This module tests the registry pattern implementation for managing LLM
provider plugins.
"""

import pytest

from app.core import (
    BaseLLMProvider,
    ProviderAlreadyRegisteredError,
    ProviderConfig,
    ProviderNotFoundError,
    ProviderRegistry,
)
from tests.conftest import MockProvider


# ============================================================================
# PROVIDER REGISTRY TESTS
# ============================================================================


class TestProviderRegistry:
    """Test suite for ProviderRegistry."""

    @pytest.fixture
    def registry(self):
        """Create a fresh registry for each test."""
        return ProviderRegistry()

    @pytest.fixture
    def mock_provider_class(self):
        """Return MockProvider class for registration."""
        return MockProvider

    def test_create_registry(self, registry):
        """Test creating a new registry."""
        assert isinstance(registry, ProviderRegistry)
        assert len(registry.list_providers()) == 0
        assert len(registry.list_instances()) == 0

    def test_register_provider(self, registry, mock_provider_class):
        """Test registering a provider class."""
        registry.register("mock", mock_provider_class)

        providers = registry.list_providers()
        assert "mock" in providers
        assert len(providers) == 1

    def test_register_multiple_providers(self, registry, mock_provider_class):
        """Test registering multiple provider classes."""
        # Create another mock provider class
        class AnotherMockProvider(BaseLLMProvider):
            async def chat_completion(self, request):
                pass

            async def chat_completion_stream(self, request):
                yield {}

            def get_available_models(self):
                return []

            async def health_check(self):
                pass

        registry.register("mock1", mock_provider_class)
        registry.register("mock2", AnotherMockProvider)

        providers = registry.list_providers()
        assert "mock1" in providers
        assert "mock2" in providers
        assert len(providers) == 2

    def test_register_duplicate_provider(self, registry, mock_provider_class):
        """Test that registering duplicate provider name raises error."""
        registry.register("mock", mock_provider_class)

        # Try to register again with same name
        with pytest.raises(ProviderAlreadyRegisteredError) as exc_info:
            registry.register("mock", mock_provider_class)

        assert exc_info.value.provider_name == "mock"

    def test_register_invalid_provider_class(self, registry):
        """Test that registering non-BaseLLMProvider class raises TypeError."""

        # Create a class that doesn't inherit from BaseLLMProvider
        class InvalidProvider:
            pass

        with pytest.raises(TypeError) as exc_info:
            registry.register("invalid", InvalidProvider)

        assert "must inherit from BaseLLMProvider" in str(exc_info.value)

    def test_get_provider_class(self, registry, mock_provider_class):
        """Test getting a registered provider class."""
        registry.register("mock", mock_provider_class)

        provider_class = registry.get("mock")
        assert provider_class == mock_provider_class

    def test_get_nonexistent_provider(self, registry):
        """Test that getting non-existent provider raises error."""
        with pytest.raises(ProviderNotFoundError) as exc_info:
            registry.get("nonexistent")

        assert exc_info.value.provider_name == "nonexistent"
        assert exc_info.value.available_providers == []

    def test_get_provider_with_available_list(self, registry, mock_provider_class):
        """Test that error includes list of available providers."""
        registry.register("mock1", mock_provider_class)
        registry.register("mock2", mock_provider_class)

        with pytest.raises(ProviderNotFoundError) as exc_info:
            registry.get("nonexistent")

        assert exc_info.value.provider_name == "nonexistent"
        assert set(exc_info.value.available_providers) == {"mock1", "mock2"}

    def test_list_providers(self, registry, mock_provider_class):
        """Test listing all registered providers."""
        assert registry.list_providers() == []

        registry.register("mock1", mock_provider_class)
        assert registry.list_providers() == ["mock1"]

        registry.register("mock2", mock_provider_class)
        providers = registry.list_providers()
        assert len(providers) == 2
        assert "mock1" in providers
        assert "mock2" in providers

    def test_has_provider(self, registry, mock_provider_class):
        """Test checking if provider exists."""
        assert not registry.has_provider("mock")

        registry.register("mock", mock_provider_class)
        assert registry.has_provider("mock")

    def test_register_instance(self, registry, mock_provider):
        """Test registering a provider instance."""
        registry.register_instance("mock", mock_provider)

        instances = registry.list_instances()
        assert "mock" in instances
        assert len(instances) == 1

    def test_register_multiple_instances(self, registry, mock_provider):
        """Test registering multiple provider instances."""
        from app.core import ProviderConfig

        # Create second instance
        config2 = ProviderConfig(
            name="mock2", api_key="key2", timeout_seconds=10.0, cache_enabled=False
        )
        mock_provider2 = MockProvider(config2)

        registry.register_instance("mock1", mock_provider)
        registry.register_instance("mock2", mock_provider2)

        instances = registry.list_instances()
        assert "mock1" in instances
        assert "mock2" in instances
        assert len(instances) == 2

    def test_register_duplicate_instance(self, registry, mock_provider):
        """Test that registering duplicate instance name raises error."""
        registry.register_instance("mock", mock_provider)

        with pytest.raises(ProviderAlreadyRegisteredError) as exc_info:
            registry.register_instance("mock", mock_provider)

        assert exc_info.value.provider_name == "mock"

    def test_register_invalid_instance(self, registry):
        """Test that registering non-BaseLLMProvider instance raises TypeError."""

        class InvalidInstance:
            pass

        invalid = InvalidInstance()

        with pytest.raises(TypeError) as exc_info:
            registry.register_instance("invalid", invalid)

        assert "must be an instance of BaseLLMProvider" in str(exc_info.value)

    def test_get_instance(self, registry, mock_provider):
        """Test getting a registered provider instance."""
        registry.register_instance("mock", mock_provider)

        instance = registry.get_instance("mock")
        assert instance == mock_provider

    def test_get_nonexistent_instance(self, registry):
        """Test that getting non-existent instance raises error."""
        with pytest.raises(ProviderNotFoundError) as exc_info:
            registry.get_instance("nonexistent")

        assert exc_info.value.provider_name == "nonexistent"

    def test_list_instances(self, registry, mock_provider):
        """Test listing all registered instances."""
        assert registry.list_instances() == []

        registry.register_instance("mock1", mock_provider)
        assert registry.list_instances() == ["mock1"]

    def test_has_instance(self, registry, mock_provider):
        """Test checking if instance exists."""
        assert not registry.has_instance("mock")

        registry.register_instance("mock", mock_provider)
        assert registry.has_instance("mock")

    def test_unregister_provider(self, registry, mock_provider_class):
        """Test unregistering a provider class."""
        registry.register("mock", mock_provider_class)
        assert registry.has_provider("mock")

        result = registry.unregister("mock")
        assert result is True
        assert not registry.has_provider("mock")

    def test_unregister_nonexistent_provider(self, registry):
        """Test unregistering non-existent provider returns False."""
        result = registry.unregister("nonexistent")
        assert result is False

    def test_unregister_instance(self, registry, mock_provider):
        """Test unregistering a provider instance."""
        registry.register_instance("mock", mock_provider)
        assert registry.has_instance("mock")

        result = registry.unregister_instance("mock")
        assert result is True
        assert not registry.has_instance("mock")

    def test_unregister_nonexistent_instance(self, registry):
        """Test unregistering non-existent instance returns False."""
        result = registry.unregister_instance("nonexistent")
        assert result is False

    def test_clear_all(self, registry, mock_provider_class, mock_provider):
        """Test clearing all providers and instances."""
        registry.register("mock-class", mock_provider_class)
        registry.register_instance("mock-instance", mock_provider)

        assert len(registry.list_providers()) == 1
        assert len(registry.list_instances()) == 1

        registry.clear_all()

        assert len(registry.list_providers()) == 0
        assert len(registry.list_instances()) == 0

    def test_registry_repr(self, registry, mock_provider_class):
        """Test string representation of registry."""
        repr_empty = repr(registry)
        assert "ProviderRegistry" in repr_empty
        assert "providers=0" in repr_empty
        assert "instances=0" in repr_empty

        registry.register("mock", mock_provider_class)
        repr_with_provider = repr(registry)
        assert "providers=1" in repr_with_provider

    def test_separate_class_and_instance_namespaces(
        self, registry, mock_provider_class, mock_provider
    ):
        """Test that provider classes and instances have separate namespaces."""
        # Register class and instance with same name
        registry.register("mock", mock_provider_class)
        registry.register_instance("mock", mock_provider)

        # Should not raise error (separate namespaces)
        assert registry.has_provider("mock")
        assert registry.has_instance("mock")

        # Getting them should return correct objects
        provider_class = registry.get("mock")
        provider_instance = registry.get_instance("mock")

        assert provider_class == mock_provider_class
        assert provider_instance == mock_provider
        assert provider_class != provider_instance


# ============================================================================
# GLOBAL REGISTRY TESTS
# ============================================================================


class TestGlobalRegistry:
    """Test suite for global registry singleton."""

    def test_global_registry_exists(self):
        """Test that global registry singleton exists."""
        from app.core import registry

        assert isinstance(registry, ProviderRegistry)

    def test_global_registry_is_singleton(self):
        """Test that importing registry multiple times returns same instance."""
        from app.core import registry as registry1
        from app.core.provider_registry import registry as registry2

        assert registry1 is registry2

    def test_global_registry_can_register(self, mock_provider_class):
        """Test that global registry can register providers."""
        from app.core import registry

        # Clear any existing registrations
        registry.clear_all()

        # Register provider
        registry.register("test-global", mock_provider_class)

        assert registry.has_provider("test-global")

        # Cleanup
        registry.unregister("test-global")
