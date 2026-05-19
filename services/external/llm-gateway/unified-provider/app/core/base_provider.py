"""Base provider interface for LLM plugins.

This module defines the abstract base class and Pydantic models that all LLM
providers must implement. It ensures a consistent interface across different
LLM providers (Groq, DeepSeek, Gemini, Anthropic, etc.).
"""

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Optional

from pydantic import BaseModel, Field


# ============================================================================
# CONFIGURATION MODELS
# ============================================================================


class ProviderConfig(BaseModel):
    """Configuration for an LLM provider.

    Attributes:
        name: Unique identifier for the provider (e.g., "groq", "deepseek")
        api_key: API key for authentication
        enabled: Whether the provider is enabled
        timeout_seconds: Request timeout in seconds
        max_retries: Maximum number of retry attempts
        cache_enabled: Whether to use Redis caching
        cache_ttl_seconds: Cache time-to-live in seconds
    """

    name: str = Field(..., description="Provider name (e.g., 'groq')")
    api_key: str = Field(..., description="API key for authentication")
    enabled: bool = Field(default=True, description="Whether provider is enabled")
    timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0, description="Request timeout")
    max_retries: int = Field(default=3, ge=0, le=10, description="Max retry attempts")
    cache_enabled: bool = Field(default=True, description="Enable Redis caching")
    cache_ttl_seconds: int = Field(default=300, ge=0, description="Cache TTL in seconds")


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================


class ChatMessage(BaseModel):
    """A single message in a chat conversation.

    Attributes:
        role: The role of the message sender (system, user, assistant)
        content: The text content of the message
    """

    role: str = Field(
        ...,
        description="Message role: 'system', 'user', or 'assistant'",
        pattern="^(system|user|assistant)$"
    )
    content: str = Field(..., description="Message content", min_length=1)

    class Config:
        json_schema_extra = {
            "example": {
                "role": "user",
                "content": "Hello, how are you?"
            }
        }


class ChatCompletionRequest(BaseModel):
    """Request for chat completion.

    Attributes:
        model: Model identifier to use for completion
        messages: List of chat messages
        temperature: Sampling temperature (0.0 to 2.0)
        max_tokens: Maximum tokens to generate
        top_p: Nucleus sampling parameter
        stream: Whether to stream the response
        response_mime_type: Preferred MIME type for response (optional)
        response_json_schema: JSON schema for structured outputs (optional)
    """

    model: str = Field(..., description="Model to use for completion")
    messages: list[ChatMessage] = Field(..., min_length=1, description="Chat messages")
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature"
    )
    max_tokens: Optional[int] = Field(
        default=None,
        ge=1,
        description="Maximum tokens to generate"
    )
    top_p: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Nucleus sampling parameter"
    )
    stream: bool = Field(default=False, description="Enable streaming")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type (e.g., 'application/json')"
    )
    response_json_schema: Optional[dict[str, Any]] = Field(
        default=None,
        description="JSON schema for structured outputs"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {"role": "user", "content": "What is the capital of France?"}
                ],
                "temperature": 0.7,
                "max_tokens": 100
            }
        }


class ChatCompletionChoice(BaseModel):
    """A single choice in a chat completion response.

    Attributes:
        index: The index of this choice
        message: The generated message
        finish_reason: Reason why generation stopped
    """

    index: int = Field(..., description="Choice index")
    message: dict[str, str] = Field(..., description="Generated message")
    finish_reason: Optional[str] = Field(
        default=None,
        description="Reason for completion (stop, length, etc.)"
    )


class ChatCompletionUsage(BaseModel):
    """Token usage statistics.

    Attributes:
        prompt_tokens: Tokens in the prompt
        completion_tokens: Tokens in the completion
        total_tokens: Total tokens used
    """

    prompt_tokens: int = Field(..., ge=0, description="Tokens in prompt")
    completion_tokens: int = Field(..., ge=0, description="Tokens in completion")
    total_tokens: int = Field(..., ge=0, description="Total tokens")


class ChatCompletionResponse(BaseModel):
    """Response from chat completion.

    Attributes:
        id: Unique identifier for this completion
        object: Object type (always "chat.completion")
        created: Unix timestamp of creation
        model: Model used for completion
        choices: List of completion choices
        usage: Token usage statistics
        provider: Name of the provider that generated this response
        cached: Whether this response was served from cache
    """

    id: str = Field(..., description="Completion ID")
    object: str = Field(default="chat.completion", description="Object type")
    created: int = Field(..., description="Unix timestamp")
    model: str = Field(..., description="Model used")
    choices: list[ChatCompletionChoice] = Field(..., description="Completion choices")
    usage: ChatCompletionUsage = Field(..., description="Token usage")
    provider: str = Field(..., description="Provider name")
    cached: bool = Field(default=False, description="Whether cached")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "chatcmpl-123",
                "object": "chat.completion",
                "created": 1677652288,
                "model": "llama-3.3-70b-versatile",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "The capital of France is Paris."
                        },
                        "finish_reason": "stop"
                    }
                ],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 20,
                    "total_tokens": 30
                },
                "provider": "groq",
                "cached": False
            }
        }


class HealthCheckResponse(BaseModel):
    """Health check response from a provider.

    Attributes:
        status: Health status (healthy, degraded, unavailable)
        api_key_configured: Whether API key is present
        available_models: List of available model IDs
        details: Additional provider-specific details
    """

    status: str = Field(
        ...,
        description="Health status",
        pattern="^(healthy|degraded|unavailable)$"
    )
    api_key_configured: bool = Field(..., description="API key configured")
    available_models: list[str] = Field(default_factory=list, description="Available models")
    details: dict[str, Any] = Field(default_factory=dict, description="Additional details")


# ============================================================================
# BASE PROVIDER INTERFACE
# ============================================================================


class BaseLLMProvider(ABC):
    """Abstract base class for all LLM providers.

    All LLM providers must inherit from this class and implement the abstract
    methods. This ensures a consistent interface across different providers
    (Groq, DeepSeek, Gemini, Anthropic, etc.).

    The provider is responsible for:
    - Managing the connection to the LLM API
    - Translating requests to provider-specific format
    - Translating responses to our standard format
    - Handling errors and retries
    - Reporting health status

    Attributes:
        config: Provider configuration
        name: Provider name (from config)
        _client: Internal client instance (provider-specific)

    Example:
        ```python
        class GroqProvider(BaseLLMProvider):
            def __init__(self, config: ProviderConfig):
                super().__init__(config)
                self._client = Groq(api_key=config.api_key)

            async def chat_completion(self, request):
                # Implementation
                pass
        ```
    """

    def __init__(self, config: ProviderConfig):
        """Initialize the provider.

        Args:
            config: Provider configuration

        Raises:
            APIKeyNotConfiguredError: If API key is missing
            ProviderInitializationError: If initialization fails
        """
        self.config = config
        self.name = config.name
        self._client: Any = None  # To be set by subclass

    @abstractmethod
    async def chat_completion(
        self,
        request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """Execute a chat completion (synchronous, non-streaming).

        This method should:
        1. Validate the request (model available, etc.)
        2. Translate the request to provider-specific format
        3. Call the provider's API
        4. Translate the response to our standard format
        5. Handle errors appropriately

        Args:
            request: Chat completion request

        Returns:
            Chat completion response

        Raises:
            ModelNotAvailableError: If requested model is not available
            ProviderUnavailableError: If provider API is down
            ProviderError: For other provider-specific errors
        """
        pass

    @abstractmethod
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest
    ) -> AsyncIterator[dict[str, Any]]:
        """Execute a chat completion with streaming.

        This method should yield chunks of the response as they become
        available from the provider's API.

        Args:
            request: Chat completion request (with stream=True)

        Yields:
            Chunks of the response (provider-specific format)

        Raises:
            ModelNotAvailableError: If requested model is not available
            ProviderUnavailableError: If provider API is down
            ProviderError: For other provider-specific errors
        """
        pass

    @abstractmethod
    def get_available_models(self) -> list[str]:
        """Get list of available models from this provider.

        This should return a static list of model IDs that are supported
        by this provider. The list should be hardcoded in the provider
        implementation.

        Returns:
            List of model IDs (e.g., ["llama-3.3-70b-versatile", ...])
        """
        pass

    @abstractmethod
    async def health_check(self) -> HealthCheckResponse:
        """Perform a health check on the provider.

        This method should:
        1. Check if API key is configured
        2. Optionally ping the provider's API
        3. Return health status

        Returns:
            Health check response

        Example:
            ```python
            async def health_check(self):
                return HealthCheckResponse(
                    status="healthy" if self._client else "unavailable",
                    api_key_configured=bool(self.config.api_key),
                    available_models=self.get_available_models(),
                    details={"version": "1.0.0"}
                )
            ```
        """
        pass

    def __repr__(self) -> str:
        """String representation of the provider."""
        return f"<{self.__class__.__name__} name={self.name}>"

    def __str__(self) -> str:
        """Human-readable string representation."""
        return f"{self.__class__.__name__}({self.name})"
