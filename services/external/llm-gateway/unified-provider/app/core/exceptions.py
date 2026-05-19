"""Custom exceptions for LLM providers."""


class ProviderError(Exception):
    """Base exception for all provider-related errors."""

    pass


class ProviderNotFoundError(ProviderError):
    """Exception raised when a provider is not found in the registry."""

    def __init__(self, provider_name: str, available_providers: list[str] = None):
        self.provider_name = provider_name
        self.available_providers = available_providers or []

        if self.available_providers:
            message = (
                f"Provider '{provider_name}' not found. "
                f"Available providers: {', '.join(self.available_providers)}"
            )
        else:
            message = f"Provider '{provider_name}' not found."

        super().__init__(message)


class ProviderAlreadyRegisteredError(ProviderError):
    """Exception raised when attempting to register a provider that already exists."""

    def __init__(self, provider_name: str):
        self.provider_name = provider_name
        message = f"Provider '{provider_name}' is already registered."
        super().__init__(message)


class ModelNotAvailableError(ProviderError):
    """Exception raised when a requested model is not available from the provider."""

    def __init__(self, model_name: str, provider_name: str, available_models: list[str] = None):
        self.model_name = model_name
        self.provider_name = provider_name
        self.available_models = available_models or []

        if self.available_models:
            message = (
                f"Model '{model_name}' not available in provider '{provider_name}'. "
                f"Available models: {', '.join(self.available_models)}"
            )
        else:
            message = f"Model '{model_name}' not available in provider '{provider_name}'."

        super().__init__(message)


class APIKeyNotConfiguredError(ProviderError):
    """Exception raised when an API key is not configured for a provider."""

    def __init__(self, provider_name: str, env_var_name: str = None):
        self.provider_name = provider_name
        self.env_var_name = env_var_name

        if env_var_name:
            message = (
                f"API key not configured for provider '{provider_name}'. "
                f"Please set environment variable '{env_var_name}'."
            )
        else:
            message = f"API key not configured for provider '{provider_name}'."

        super().__init__(message)


class ProviderUnavailableError(ProviderError):
    """Exception raised when a provider is unavailable (e.g., API down, network error)."""

    def __init__(self, provider_name: str, reason: str = None):
        self.provider_name = provider_name
        self.reason = reason

        if reason:
            message = f"Provider '{provider_name}' is unavailable: {reason}"
        else:
            message = f"Provider '{provider_name}' is unavailable."

        super().__init__(message)


class ProviderInitializationError(ProviderError):
    """Exception raised when a provider fails to initialize."""

    def __init__(self, provider_name: str, reason: str):
        self.provider_name = provider_name
        self.reason = reason
        message = f"Failed to initialize provider '{provider_name}': {reason}"
        super().__init__(message)
