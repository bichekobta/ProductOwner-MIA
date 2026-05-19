"""Factory for creating LLM provider instances.

This module implements a factory pattern for creating and configuring
LLM provider instances. It reads configuration from environment variables
and creates provider instances using the ProviderRegistry.
"""

import logging
import os
from typing import Optional

from .base_provider import BaseLLMProvider, ProviderConfig
from .exceptions import (
    APIKeyNotConfiguredError,
    ProviderInitializationError,
    ProviderNotFoundError,
)
from .provider_registry import registry

logger = logging.getLogger(__name__)


class ProviderFactory:
    """Factory for creating LLM provider instances.

    The factory is responsible for:
    1. Reading configuration from environment variables
    2. Creating ProviderConfig objects
    3. Instantiating providers using the registry
    4. Handling initialization errors

    Example:
        ```python
        # Create a single provider
        provider = ProviderFactory.create_provider("groq")

        # Create all enabled providers
        providers = ProviderFactory.create_all_providers()
        # {"groq": <GroqProvider>, "deepseek": <DeepSeekProvider>, ...}
        ```
    """

    @staticmethod
    def create_provider_config(
        name: str,
        api_key: Optional[str] = None
    ) -> ProviderConfig:
        """Create a ProviderConfig from environment variables.

        Reads configuration from the following environment variables:
        - {NAME}_API_KEY: API key (required if api_key param not provided)
        - PROVIDER_TIMEOUT_SECONDS: Request timeout (default: 30.0)
        - ENABLE_CACHE: Enable caching (default: "true")
        - CACHE_TTL_SECONDS: Cache TTL (default: 300)
        - PROVIDER_MAX_RETRIES: Max retries (default: 3)

        Args:
            name: Provider name (e.g., "groq")
            api_key: Optional API key (if not provided, reads from env)

        Returns:
            ProviderConfig instance

        Raises:
            APIKeyNotConfiguredError: If API key is not found

        Example:
            ```python
            config = ProviderFactory.create_provider_config("groq")
            ```
        """
        # Get API key
        if api_key is None:
            env_var_name = f"{name.upper()}_API_KEY"
            api_key = os.getenv(env_var_name)

            if not api_key:
                raise APIKeyNotConfiguredError(name, env_var_name)

        # Read other configuration from environment
        timeout_seconds = float(os.getenv("PROVIDER_TIMEOUT_SECONDS", "30.0"))
        cache_enabled = os.getenv("ENABLE_CACHE", "true").lower() == "true"
        cache_ttl_seconds = int(os.getenv("CACHE_TTL_SECONDS", "300"))
        max_retries = int(os.getenv("PROVIDER_MAX_RETRIES", "3"))

        # Create config
        config = ProviderConfig(
            name=name,
            api_key=api_key,
            enabled=True,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            cache_enabled=cache_enabled,
            cache_ttl_seconds=cache_ttl_seconds
        )

        logger.debug(
            f"Created config for '{name}': "
            f"timeout={timeout_seconds}s, "
            f"cache={'enabled' if cache_enabled else 'disabled'}, "
            f"max_retries={max_retries}"
        )

        return config

    @staticmethod
    def create_provider(
        name: str,
        config: Optional[ProviderConfig] = None
    ) -> BaseLLMProvider:
        """Create a provider instance.

        Args:
            name: Provider name (must be registered)
            config: Optional provider config (if None, creates from env vars)

        Returns:
            Provider instance

        Raises:
            ProviderNotFoundError: If provider is not registered
            APIKeyNotConfiguredError: If API key is not configured
            ProviderInitializationError: If provider initialization fails

        Example:
            ```python
            # Auto-create config from env vars
            provider = ProviderFactory.create_provider("groq")

            # Or provide custom config
            config = ProviderConfig(name="groq", api_key="sk-...")
            provider = ProviderFactory.create_provider("groq", config)
            ```
        """
        try:
            # Create config if not provided
            if config is None:
                config = ProviderFactory.create_provider_config(name)

            # Get provider class from registry
            provider_class = registry.get_provider_class(name)

            # Instantiate provider
            instance = provider_class(config)

            # Store instance in registry
            registry.set_instance(name, instance)

            logger.info(f"Created provider: '{name}' ({provider_class.__name__})")

            return instance

        except ProviderNotFoundError:
            logger.error(
                f"Provider '{name}' not found in registry. "
                f"Available: {registry.list_providers()}"
            )
            raise

        except APIKeyNotConfiguredError as e:
            logger.error(f"{str(e)}")
            raise

        except Exception as e:
            logger.error(f"Failed to create provider '{name}': {e}")
            raise ProviderInitializationError(name, str(e))

    @staticmethod
    def create_all_providers(
        enabled_providers: Optional[list[str]] = None
    ) -> dict[str, BaseLLMProvider]:
        """Create all enabled provider instances.

        Reads the ENABLED_PROVIDERS environment variable to determine which
        providers to create. If a provider fails to initialize (e.g., missing
        API key), it logs a warning and continues with the next provider.

        Environment variables:
        - ENABLED_PROVIDERS: Comma-separated list (e.g., "groq,deepseek,gemini")

        Args:
            enabled_providers: Optional list of provider names to enable
                              (if None, reads from ENABLED_PROVIDERS env var)

        Returns:
            Dictionary mapping provider names to instances
            Only successfully initialized providers are included

        Example:
            ```python
            # Create all providers from ENABLED_PROVIDERS env var
            providers = ProviderFactory.create_all_providers()
            # {"groq": <GroqProvider>, "deepseek": <DeepSeekProvider>}

            # Or specify providers explicitly
            providers = ProviderFactory.create_all_providers(["groq", "gemini"])
            ```
        """
        # Get list of enabled providers
        if enabled_providers is None:
            enabled_env = os.getenv(
                "ENABLED_PROVIDERS",
                "groq,deepseek,gemini,anthropic"
            )
            enabled_providers = [p.strip() for p in enabled_env.split(",")]

        logger.info(f"Creating providers: {enabled_providers}")

        providers: dict[str, BaseLLMProvider] = {}

        for name in enabled_providers:
            try:
                # Create provider
                provider = ProviderFactory.create_provider(name)
                providers[name] = provider

            except APIKeyNotConfiguredError as e:
                logger.warning(f"⚠️ Skipping '{name}': {e}")
                continue

            except ProviderNotFoundError as e:
                logger.warning(f"⚠️ Skipping '{name}': {e}")
                continue

            except ProviderInitializationError as e:
                logger.error(f"Failed to initialize '{name}': {e}")
                # Continue with next provider instead of failing completely
                continue

            except Exception as e:
                logger.error(f"Unexpected error creating '{name}': {e}")
                continue

        # Log summary
        if providers:
            logger.info(
                f"Successfully initialized {len(providers)} provider(s): "
                f"{list(providers.keys())}"
            )
        else:
            logger.warning(
                "⚠️ No providers were successfully initialized! "
                "Check your configuration."
            )

        return providers

    @staticmethod
    def get_or_create_provider(name: str) -> BaseLLMProvider:
        """Get an existing provider instance or create a new one.

        This is a convenience method that checks if a provider instance
        already exists in the registry, and creates it if not.

        Args:
            name: Provider name

        Returns:
            Provider instance

        Raises:
            ProviderNotFoundError: If provider is not registered
            APIKeyNotConfiguredError: If API key is not configured
            ProviderInitializationError: If initialization fails

        Example:
            ```python
            # First call creates the provider
            provider1 = ProviderFactory.get_or_create_provider("groq")

            # Second call returns the same instance
            provider2 = ProviderFactory.get_or_create_provider("groq")
            assert provider1 is provider2  # True (singleton)
            ```
        """
        # Check if instance already exists
        if registry.has_instance(name):
            logger.debug(f"Using existing instance of '{name}'")
            return registry.get_instance(name)

        # Create new instance
        logger.debug(f"Creating new instance of '{name}'")
        return ProviderFactory.create_provider(name)
