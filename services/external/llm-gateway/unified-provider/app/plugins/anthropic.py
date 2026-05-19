"""Anthropic Claude LLM Provider Plugin.

This module implements the Anthropic provider plugin using the official
Anthropic SDK.

Claude offers advanced reasoning, analysis, and coding capabilities with
strong safety features.

Features:
- Claude 3.5 Sonnet: Most capable model
- Claude 3 Opus: Legacy flagship model
- Claude 3 Haiku: Fast and cost-effective
- Extended context windows (200K tokens)
- Strong reasoning and analysis

Official Documentation: https://docs.anthropic.com/
"""

import logging
import time
from typing import Any, AsyncIterator

from anthropic import AsyncAnthropic, AnthropicError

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
# ANTHROPIC PROVIDER
# ============================================================================


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude LLM provider implementation.

    This provider uses the official Anthropic SDK to interface with Claude models.

    Supported Models:
    - claude-3-5-sonnet-20241022: Claude 3.5 Sonnet (most capable)
    - claude-3-opus-20240229: Claude 3 Opus
    - claude-3-sonnet-20240229: Claude 3 Sonnet
    - claude-3-haiku-20240307: Claude 3 Haiku (fastest)

    Example:
        ```python
        config = ProviderConfig(name="anthropic", api_key="sk-ant-...")
        provider = AnthropicProvider(config)

        request = ChatCompletionRequest(
            model="claude-3-5-sonnet-20241022",
            messages=[Message(role="user", content="Hello!")]
        )

        response = await provider.chat_completion(request)
        print(response.choices[0].message.content)
        ```
    """

    # Available models on Anthropic
    AVAILABLE_MODELS = [
        "claude-3-5-sonnet-20241022",  # Claude 3.5 Sonnet (latest)
        "claude-3-opus-20240229",  # Claude 3 Opus
        "claude-3-sonnet-20240229",  # Claude 3 Sonnet
        "claude-3-haiku-20240307",  # Claude 3 Haiku
    ]

    def __init__(self, config: ProviderConfig):
        """Initialize Anthropic provider.

        Args:
            config: Provider configuration with API key
        """
        super().__init__(config)

        # Initialize Anthropic async client
        self._client = AsyncAnthropic(
            api_key=config.api_key,
            timeout=config.timeout_seconds,
        )

        logger.info(f"Anthropic provider initialized: {self.name}")

    def _convert_messages_to_anthropic(
        self, messages: list[Message]
    ) -> tuple[str | None, list[dict[str, str]]]:
        """Convert unified messages to Anthropic format.

        Anthropic separates system messages from conversation.

        Args:
            messages: List of Message objects

        Returns:
            Tuple of (system_message, conversation_messages)
        """
        system_message = None
        conversation = []

        for msg in messages:
            if msg.role == "system":
                # Anthropic uses system parameter separately
                system_message = msg.content
            else:
                # User and assistant messages
                conversation.append({"role": msg.role, "content": msg.content})

        return system_message, conversation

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
            # Convert messages to Anthropic format
            system_message, conversation = self._convert_messages_to_anthropic(
                request.messages
            )

            # Prepare request parameters
            request_params = {
                "model": request.model,
                "messages": conversation,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens or 4096,  # Anthropic requires max_tokens
                "top_p": request.top_p,
            }

            # Add system message if present
            if system_message:
                request_params["system"] = system_message

            # Call Anthropic API
            response = await self._client.messages.create(**request_params)

            # Extract content (Anthropic returns list of content blocks)
            content = ""
            if response.content:
                for block in response.content:
                    if hasattr(block, "text"):
                        content += block.text

            # Convert response to unified format
            return ChatCompletionResponse(
                id=response.id,
                object="chat.completion",
                created=int(time.time()),
                model=response.model,
                choices=[
                    Choice(
                        index=0,
                        message=Message(role="assistant", content=content),
                        finish_reason=response.stop_reason or "stop",
                    )
                ],
                usage=Usage(
                    prompt_tokens=response.usage.input_tokens,
                    completion_tokens=response.usage.output_tokens,
                    total_tokens=response.usage.input_tokens
                    + response.usage.output_tokens,
                ),
                provider=self.name,
            )

        except AnthropicError as e:
            logger.error(f"Anthropic API error: {e}")
            raise ProviderError(f"Anthropic API error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in Anthropic provider: {e}")
            raise ProviderError(f"Anthropic provider error: {str(e)}") from e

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
            # Convert messages to Anthropic format
            system_message, conversation = self._convert_messages_to_anthropic(
                request.messages
            )

            # Prepare request parameters
            request_params = {
                "model": request.model,
                "messages": conversation,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens or 4096,
                "top_p": request.top_p,
            }

            # Add system message if present
            if system_message:
                request_params["system"] = system_message

            # Call Anthropic API with streaming
            stream = await self._client.messages.create(**request_params, stream=True)

            chunk_id = f"anthropic-stream-{int(time.time())}"

            # Stream chunks
            async for event in stream:
                # Handle different event types
                if event.type == "content_block_start":
                    # Start of content
                    yield {
                        "id": chunk_id,
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": request.model,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"role": "assistant", "content": ""},
                                "finish_reason": None,
                            }
                        ],
                        "provider": self.name,
                    }
                elif event.type == "content_block_delta":
                    # Content delta (actual text)
                    if hasattr(event.delta, "text"):
                        yield {
                            "id": chunk_id,
                            "object": "chat.completion.chunk",
                            "created": int(time.time()),
                            "model": request.model,
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"content": event.delta.text},
                                    "finish_reason": None,
                                }
                            ],
                            "provider": self.name,
                        }
                elif event.type == "message_stop":
                    # End of stream
                    yield {
                        "id": chunk_id,
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": request.model,
                        "choices": [
                            {"index": 0, "delta": {}, "finish_reason": "stop"}
                        ],
                        "provider": self.name,
                    }

        except AnthropicError as e:
            logger.error(f"Anthropic streaming error: {e}")
            raise ProviderError(f"Anthropic streaming error: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error in Anthropic streaming: {e}")
            raise ProviderError(f"Anthropic streaming error: {str(e)}") from e

    def get_available_models(self) -> list[str]:
        """Get list of available models from Anthropic.

        Returns:
            List of model IDs
        """
        return self.AVAILABLE_MODELS.copy()

    async def health_check(self) -> HealthCheckResponse:
        """Perform health check on Anthropic provider.

        Tests the provider by making a minimal API call and measuring latency.

        Returns:
            HealthCheckResponse with status and metrics
        """
        try:
            start_time = time.time()

            # Make a minimal test request
            await self._client.messages.create(
                model="claude-3-haiku-20240307",  # Fastest model for health check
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

        except AnthropicError as e:
            logger.error(f"Anthropic health check failed: {e}")
            return HealthCheckResponse(
                status="unhealthy",
                provider=self.name,
                latency_ms=None,
                available_models=0,
                error=str(e),
            )
        except Exception as e:
            logger.error(f"Anthropic health check unexpected error: {e}")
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

# Register Anthropic provider with global registry
registry.register("anthropic", AnthropicProvider)

logger.info("Anthropic plugin loaded and registered")
