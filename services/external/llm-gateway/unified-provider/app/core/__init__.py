"""Core module for the unified LLM provider system.

This module exports the main classes and functions for the plugin-based
LLM provider architecture.
"""

# Base provider interface and models
from .base_provider import (
    BaseLLMProvider,
    ChatCompletionChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionUsage,
    ChatMessage,
    HealthCheckResponse,
    ProviderConfig,
)

# Alias for convenience (used by plugins)
Message = ChatMessage
Choice = ChatCompletionChoice
Usage = ChatCompletionUsage

# Exceptions
from .exceptions import (
    APIKeyNotConfiguredError,
    ModelNotAvailableError,
    ProviderAlreadyRegisteredError,
    ProviderError,
    ProviderInitializationError,
    ProviderNotFoundError,
    ProviderUnavailableError,
)

# Provider factory
from .provider_factory import ProviderFactory

# Provider registry (singleton instance)
from .provider_registry import ProviderRegistry, registry

__all__ = [
    # Base provider
    "BaseLLMProvider",
    "ProviderConfig",
    # Request/Response models
    "ChatMessage",
    "ChatCompletionRequest",
    "ChatCompletionResponse",
    "ChatCompletionChoice",
    "ChatCompletionUsage",
    "HealthCheckResponse",
    # Convenient aliases (for plugins)
    "Message",
    "Choice",
    "Usage",
    # Exceptions
    "ProviderError",
    "ProviderNotFoundError",
    "ProviderAlreadyRegisteredError",
    "ModelNotAvailableError",
    "APIKeyNotConfiguredError",
    "ProviderUnavailableError",
    "ProviderInitializationError",
    # Registry
    "ProviderRegistry",
    "registry",  # Global singleton
    # Factory
    "ProviderFactory",
]
