"""DeepSeek LLM Provider Plugin.

This module implements the DeepSeek provider plugin using the OpenAI SDK
with a custom base URL (DeepSeek API is OpenAI-compatible).

DeepSeek offers powerful reasoning and coding models with competitive pricing.

Features:
- DeepSeek V3: Advanced reasoning model
- DeepSeek Coder: Specialized coding model
- OpenAI-compatible API
- Streaming and non-streaming completions

Official Documentation: https://platform.deepseek.com/api-docs
"""

import logging
import time
from typing import Any, AsyncIterator

from openai import AsyncOpenAI, OpenAIError

from app.core import (
    BaseLLMProvider,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    HealthCheckResponse,
    Message,
    ProviderConfig,
    ProviderError,
    Usage,
    registry,
)

logger = logging.getLogger(__name__)

# ============================================================================
# DEEPSEEK PROVIDER
# ============================================================================


class DeepSeekProvider(BaseLLMProvider):
    """DeepSeek LLM provider implementation.

    This provider uses the OpenAI SDK with DeepSeek's API endpoint.
    DeepSeek provides an OpenAI-compatible API for seamless integration.

    Supported Models:
    - deepseek-chat: Latest chat model (recommended)
    - deepseek-reasoner: Advanced reasoning model
    - deepseek-coder: Specialized coding model

    Example:
        ```python
        config = ProviderConfig(name="deepseek", api_key="sk-...")
        provider = DeepSeekProvider(config)

        request = ChatCompletionRequest(
            model="deepseek-chat",
            messages=[Message(role="user", content="Hello!")]
        )

        response = await provider.chat_completion(request)
        print(response.choices[0].message.content)
        ```
    """

    # DeepSeek API endpoint
    BASE_URL = "https://api.deepseek.com"

    # Available models on DeepSeek
    AVAILABLE_MODELS = [
        "deepseek-chat",  # Latest chat model
        "deepseek-reasoner",  # Reasoning model (V3)
        "deepseek-coder",  # Coding model
    ]

    def __init__(self, config: ProviderConfig):
        """Initialize DeepSeek provider.

        Args:
            config: Provider configuration with API key
        """
        super().__init__(config)

        # Initialize OpenAI client with DeepSeek base URL
        self._client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=self.BASE_URL,
            timeout=config.timeout_seconds,
        )

        logger.info(f"DeepSeek provider initialized: {self.name}")

    async def chat_completion(
        self, request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """Execute a chat completion (non-streaming).

        Args:
            request: Chat completion request

        Returns:
            ChatCompletionResponse with the completion

        Raises:
            ProviderError: If the API call fails
        """
        try:
            # Convert messages to OpenAI format
            messages = [
                {"role": msg.role, "content": msg.content} for msg in request.messages
            ]

            # Call DeepSeek API (OpenAI-compatible)
            response = await self._client.chat.completions.create(
                model=request.model,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                stream=False,
            )

            # Convert response to unified format
            return ChatCompletionResponse(
                id=response.id,
                object="chat.completion",
                created=response.created,
                model=response.model,
                choices=[
                    Choice(
                        index=choice.index,
                        message=Message(
                            role=choice.message.role,
                            content=choice.message.content or "",
                        ),
                        finish_reason=choice.finish_reason,
                    )
                    for choice in response.choices
                ],
                usage=Usage(
                    prompt_tokens=response.usage.prompt_tokens,
                    completion_tokens=response.usage.completion_tokens,
                    total_tokens=response.usage.total_tokens,
                ),
                provider=self.name,
            )

        except OpenAIError as e:
            logger.error(f"DeepSeek API error: {e}")
            raise ProviderError(f"DeepSeek API error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in DeepSeek provider: {e}")
            raise ProviderError(f"DeepSeek provider error: {str(e)}") from e

    async def chat_completion_stream(
        self, request: ChatCompletionRequest
    ) -> AsyncIterator[dict[str, Any]]:
        """Execute a chat completion with streaming.

        Args:
            request: Chat completion request

        Yields:
            Streaming chunks in OpenAI-compatible format

        Raises:
            ProviderError: If the API call fails
        """
        try:
            # Convert messages to OpenAI format
            messages = [
                {"role": msg.role, "content": msg.content} for msg in request.messages
            ]

            # Call DeepSeek API with streaming
            stream = await self._client.chat.completions.create(
                model=request.model,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                stream=True,
            )

            # Stream chunks
            async for chunk in stream:
                # Convert chunk to unified format
                yield {
                    "id": chunk.id,
                    "object": "chat.completion.chunk",
                    "created": chunk.created,
                    "model": chunk.model,
                    "choices": [
                        {
                            "index": choice.index,
                            "delta": {
                                "role": choice.delta.role if choice.delta.role else None,
                                "content": choice.delta.content
                                if choice.delta.content
                                else "",
                            },
                            "finish_reason": choice.finish_reason,
                        }
                        for choice in chunk.choices
                    ],
                    "provider": self.name,
                }

        except OpenAIError as e:
            logger.error(f"DeepSeek streaming error: {e}")
            raise ProviderError(f"DeepSeek streaming error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in DeepSeek streaming: {e}")
            raise ProviderError(f"DeepSeek streaming error: {str(e)}") from e

    def get_available_models(self) -> list[str]:
        """Get list of available models from DeepSeek.

        Returns:
            List of model IDs
        """
        return self.AVAILABLE_MODELS.copy()

    async def health_check(self) -> HealthCheckResponse:
        """Perform health check on DeepSeek provider.

        Tests the provider by making a minimal API call and measuring latency.

        Returns:
            HealthCheckResponse with status and metrics
        """
        try:
            start_time = time.time()

            # Make a minimal test request
            await self._client.chat.completions.create(
                model="deepseek-chat",  # Use main chat model
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )

            latency_ms = (time.time() - start_time) * 1000

            return HealthCheckResponse(
                status="healthy",
                provider=self.name,
                latency_ms=round(latency_ms, 2),
                available_models=len(self.AVAILABLE_MODELS),
            )

        except OpenAIError as e:
            logger.error(f"DeepSeek health check failed: {e}")
            return HealthCheckResponse(
                status="unhealthy",
                provider=self.name,
                latency_ms=None,
                available_models=0,
                error=str(e),
            )
        except Exception as e:
            logger.error(f"DeepSeek health check unexpected error: {e}")
            return HealthCheckResponse(
                status="unhealthy",
                provider=self.name,
                latency_ms=None,
                available_models=0,
                error=str(e),
            )


# ============================================================================
# AUTO-REGISTRATION
# ============================================================================

# Register DeepSeek provider with global registry
registry.register("deepseek", DeepSeekProvider)

logger.info("DeepSeek plugin loaded and registered")
