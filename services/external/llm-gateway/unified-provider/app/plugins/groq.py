"""Groq LLM Provider Plugin.

This module implements the Groq provider plugin using the official Groq SDK.
Groq provides fast inference for open-source LLMs like Llama, Mixtral, and Gemma.

Features:
- Fast inference with LPU (Language Processing Unit)
- OpenAI-compatible API
- Support for Llama 3.3, Mixtral, Gemma models
- Streaming and non-streaming completions

Official Documentation: https://console.groq.com/docs
"""

import logging
import time
from typing import Any, AsyncIterator

from groq import AsyncGroq, GroqError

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
# GROQ PROVIDER
# ============================================================================


class GroqProvider(BaseLLMProvider):
    """Groq LLM provider implementation.

    This provider uses the official Groq SDK to interface with Groq's fast
    inference platform.

    Supported Models:
    - llama-3.3-70b-versatile: Llama 3.3 70B (most capable)
    - llama-3.1-70b-versatile: Llama 3.1 70B
    - llama-3.1-8b-instant: Llama 3.1 8B (fastest)
    - mixtral-8x7b-32768: Mixtral 8x7B
    - gemma2-9b-it: Google Gemma 2 9B

    Example:
        ```python
        config = ProviderConfig(name="groq", api_key="gsk_...")
        provider = GroqProvider(config)

        request = ChatCompletionRequest(
            model="llama-3.3-70b-versatile",
            messages=[Message(role="user", content="Hello!")]
        )

        response = await provider.chat_completion(request)
        print(response.choices[0].message.content)
        ```
    """

    # Available models on Groq
    AVAILABLE_MODELS = [
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
        "llama3-70b-8192",
        "llama3-8b-8192",
        "mixtral-8x7b-32768",
        "gemma2-9b-it",
        "gemma-7b-it",
    ]

    def __init__(self, config: ProviderConfig):
        """Initialize Groq provider.

        Args:
            config: Provider configuration with API key
        """
        super().__init__(config)

        # Initialize Groq async client
        self._client = AsyncGroq(
            api_key=config.api_key,
            timeout=config.timeout_seconds,
        )

        logger.info(f"Groq provider initialized: {self.name}")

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
            # Convert messages to Groq format
            messages = [
                {"role": msg.role, "content": msg.content} for msg in request.messages
            ]

            # Call Groq API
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

        except GroqError as e:
            logger.error(f"Groq API error: {e}")
            raise ProviderError(f"Groq API error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in Groq provider: {e}")
            raise ProviderError(f"Groq provider error: {str(e)}") from e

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
            # Convert messages to Groq format
            messages = [
                {"role": msg.role, "content": msg.content} for msg in request.messages
            ]

            # Call Groq API with streaming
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

        except GroqError as e:
            logger.error(f"Groq streaming error: {e}")
            raise ProviderError(f"Groq streaming error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in Groq streaming: {e}")
            raise ProviderError(f"Groq streaming error: {str(e)}") from e

    def get_available_models(self) -> list[str]:
        """Get list of available models from Groq.

        Returns:
            List of model IDs
        """
        return self.AVAILABLE_MODELS.copy()

    async def health_check(self) -> HealthCheckResponse:
        """Perform health check on Groq provider.

        Tests the provider by making a minimal API call and measuring latency.

        Returns:
            HealthCheckResponse with status and metrics
        """
        try:
            start_time = time.time()

            # Make a minimal test request
            await self._client.chat.completions.create(
                model="llama-3.1-8b-instant",  # Fastest model for health check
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

        except GroqError as e:
            logger.error(f"Groq health check failed: {e}")
            return HealthCheckResponse(
                status="unhealthy",
                provider=self.name,
                latency_ms=None,
                available_models=0,
                error=str(e),
            )
        except Exception as e:
            logger.error(f"Groq health check unexpected error: {e}")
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

# Register Groq provider with global registry
registry.register("groq", GroqProvider)

logger.info("Groq plugin loaded and registered")
