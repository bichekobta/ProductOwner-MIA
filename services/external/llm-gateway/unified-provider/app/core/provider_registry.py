"""Provider registry for managing LLM provider plugins.

This module implements a registry pattern for managing LLM provider plugins.
Providers can be registered dynamically, and the registry ensures that each
provider implements the BaseLLMProvider interface.
"""

import logging
from typing import Type

from .base_provider import BaseLLMProvider
from .exceptions import ProviderAlreadyRegisteredError, ProviderNotFoundError

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Registry for LLM provider plugins.

    The registry maintains two dictionaries:
    - _providers: Maps provider names to provider classes
    - _instances: Maps provider names to singleton instances

    This allows for:
    1. Dynamic registration of provider plugins
    2. Lazy instantiation of providers
    3. Singleton pattern for provider instances
    4. Type checking to ensure providers implement BaseLLMProvider

    Example:
        ```python
        # Register a provider class
        registry = ProviderRegistry()
        registry.register("groq", GroqProvider)

        # Get the provider class
        provider_class = registry.get_provider_class("groq")

        # Create and store an instance
        instance = provider_class(config)
        registry.set_instance("groq", instance)

        # Get the instance
        provider = registry.get_instance("groq")
        ```
    """

    def __init__(self):
        """Initialize the registry with empty dictionaries."""
        self._providers: dict[str, Type[BaseLLMProvider]] = {}
        self._instances: dict[str, BaseLLMProvider] = {}
        logger.info("ProviderRegistry initialized")

    def register(
        self,
        name: str,
        provider_class: Type[BaseLLMProvider]
    ) -> None:
        """Register a provider class.

        Args:
            name: Unique name for the provider (e.g., "groq", "deepseek")
            provider_class: The provider class (must inherit from BaseLLMProvider)

        Raises:
            ProviderAlreadyRegisteredError: If a provider with this name already exists
            TypeError: If provider_class doesn't inherit from BaseLLMProvider

        Example:
            ```python
            registry.register("groq", GroqProvider)
            ```
        """
        # Check if already registered
        if name in self._providers:
            raise ProviderAlreadyRegisteredError(name)

        # Validate that it's a subclass of BaseLLMProvider
        if not issubclass(provider_class, BaseLLMProvider):
            raise TypeError(
                f"{provider_class.__name__} must inherit from BaseLLMProvider. "
                f"Got: {provider_class.__mro__}"
            )

        # Register the provider
        self._providers[name] = provider_class
        logger.info(
            f"Registered provider: '{name}' ({provider_class.__name__})"
        )

    def unregister(self, name: str) -> None:
        """Unregister a provider.

        This removes both the provider class and any existing instance.

        Args:
            name: Name of the provider to unregister

        Raises:
            ProviderNotFoundError: If provider is not registered
        """
        if name not in self._providers:
            raise ProviderNotFoundError(name, self.list_providers())

        # Remove from both dictionaries
        del self._providers[name]
        if name in self._instances:
            del self._instances[name]

        logger.info(f"Unregistered provider: '{name}'")

    def get_provider_class(self, name: str) -> Type[BaseLLMProvider]:
        """Get a provider class by name.

        Args:
            name: Name of the provider

        Returns:
            The provider class

        Raises:
            ProviderNotFoundError: If provider is not registered

        Example:
            ```python
            GroqProvider = registry.get_provider_class("groq")
            instance = GroqProvider(config)
            ```
        """
        if name not in self._providers:
            raise ProviderNotFoundError(name, self.list_providers())

        return self._providers[name]

    def set_instance(self, name: str, instance: BaseLLMProvider) -> None:
        """Store a provider instance.

        This implements the singleton pattern - only one instance per provider name.

        Args:
            name: Name of the provider
            instance: Provider instance to store

        Raises:
            ProviderNotFoundError: If provider class is not registered
            TypeError: If instance is not a BaseLLMProvider

        Example:
            ```python
            provider = GroqProvider(config)
            registry.set_instance("groq", provider)
            ```
        """
        # Verify the provider class is registered
        if name not in self._providers:
            raise ProviderNotFoundError(name, self.list_providers())

        # Verify the instance is of the correct type
        if not isinstance(instance, BaseLLMProvider):
            raise TypeError(
                f"Instance must be a BaseLLMProvider, got {type(instance)}"
            )

        # Store the instance
        self._instances[name] = instance
        logger.info(f"Provider instance created: '{name}'")

    def get_instance(self, name: str) -> BaseLLMProvider:
        """Get a provider instance by name.

        Args:
            name: Name of the provider

        Returns:
            The provider instance

        Raises:
            ProviderNotFoundError: If provider instance doesn't exist

        Example:
            ```python
            provider = registry.get_instance("groq")
            response = await provider.chat_completion(request)
            ```
        """
        if name not in self._instances:
            raise ProviderNotFoundError(
                name,
                list(self._instances.keys())
            )

        return self._instances[name]

    def has_instance(self, name: str) -> bool:
        """Check if a provider instance exists.

        Args:
            name: Name of the provider

        Returns:
            True if instance exists, False otherwise
        """
        return name in self._instances

    def list_providers(self) -> list[str]:
        """Get list of all registered provider names.

        Returns:
            List of provider names (e.g., ["groq", "deepseek", "gemini"])

        Example:
            ```python
            providers = registry.list_providers()
            print(f"Available providers: {providers}")
            ```
        """
        return list(self._providers.keys())

    def list_instances(self) -> list[str]:
        """Get list of all instantiated provider names.

        Returns:
            List of provider names that have instances

        Example:
            ```python
            active = registry.list_instances()
            print(f"Active providers: {active}")
            ```
        """
        return list(self._instances.keys())

    def is_registered(self, name: str) -> bool:
        """Check if a provider is registered.

        Args:
            name: Name of the provider

        Returns:
            True if registered, False otherwise

        Example:
            ```python
            if registry.is_registered("groq"):
                provider = registry.get_instance("groq")
            ```
        """
        return name in self._providers

    def clear(self) -> None:
        """Clear all providers and instances.

        This is mainly useful for testing.
        """
        self._providers.clear()
        self._instances.clear()
        logger.warning("⚠️ Registry cleared (all providers removed)")

    def get_stats(self) -> dict[str, any]:
        """Get registry statistics.

        Returns:
            Dictionary with registry stats

        Example:
            ```python
            stats = registry.get_stats()
            # {
            #     "registered_count": 4,
            #     "instantiated_count": 3,
            #     "registered": ["groq", "deepseek", "gemini", "anthropic"],
            #     "instantiated": ["groq", "deepseek", "gemini"]
            # }
            ```
        """
        return {
            "registered_count": len(self._providers),
            "instantiated_count": len(self._instances),
            "registered": self.list_providers(),
            "instantiated": self.list_instances()
        }

    def __repr__(self) -> str:
        """String representation of the registry."""
        return (
            f"<ProviderRegistry "
            f"registered={self.list_providers()} "
            f"instantiated={self.list_instances()}>"
        )

    def __len__(self) -> int:
        """Number of registered providers."""
        return len(self._providers)

    def __contains__(self, name: str) -> bool:
        """Check if provider is registered (enables 'in' operator)."""
        return name in self._providers


# ============================================================================
# GLOBAL SINGLETON REGISTRY
# ============================================================================

# Global singleton instance of the registry
# This is used throughout the application
registry = ProviderRegistry()

logger.info("Global ProviderRegistry created")
