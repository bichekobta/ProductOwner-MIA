"""Google Gemini LLM Provider Plugin.

This module implements the Gemini provider plugin using the official Google
Generative AI SDK.

Google Gemini offers multimodal AI capabilities with strong performance on
reasoning, coding, and creative tasks.

Features:
- Gemini 2.0 Flash: Fast and efficient
- Gemini 1.5 Pro: Most capable model
- Multimodal support (text, images, video)
- Long context windows

Official Documentation: https://ai.google.dev/docs
"""

import logging
import time
from typing import Any, AsyncIterator

import google.generativeai as genai
from google.generativeai.types import GenerateContentResponse, GenerationConfig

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
# GEMINI PROVIDER
# ============================================================================


class GeminiProvider(BaseLLMProvider):
    """Google Gemini LLM provider implementation.

    This provider uses the official Google Generative AI SDK to interface
    with Gemini models.

    Supported Models:
    - gemini-2.0-flash-exp: Gemini 2.0 Flash (experimental, fastest)
    - gemini-1.5-pro: Gemini 1.5 Pro (most capable)
    - gemini-1.5-flash: Gemini 1.5 Flash (balanced)
    - gemini-1.0-pro: Gemini 1.0 Pro

    Example:
        ```python
        config = ProviderConfig(name="gemini", api_key="AIza...")
        provider = GeminiProvider(config)

        request = ChatCompletionRequest(
            model="gemini-1.5-pro",
            messages=[Message(role="user", content="Hello!")]
        )

        response = await provider.chat_completion(request)
        print(response.choices[0].message.content)
        ```
    """

    # Available models on Gemini
    AVAILABLE_MODELS = [
        "gemini-2.0-flash-exp",  # Gemini 2.0 Flash (experimental)
        "gemini-1.5-pro",  # Gemini 1.5 Pro
        "gemini-1.5-flash",  # Gemini 1.5 Flash
        "gemini-1.0-pro",  # Gemini 1.0 Pro
    ]

    def __init__(self, config: ProviderConfig):
        """Initialize Gemini provider.

        Args:
            config: Provider configuration with API key
        """
        super().__init__(config)

        # Configure Gemini SDK
        genai.configure(api_key=config.api_key)

        # Store config for later use
        self._config = config

        logger.info(f"Gemini provider initialized: {self.name}")

    def _convert_messages_to_gemini(
        self, messages: list[Message]
    ) -> tuple[str | None, list[dict[str, str]]]:
        """Convert unified messages to Gemini format.

        Gemini separates system instructions from conversation history.

        Args:
            messages: List of Message objects

        Returns:
            Tuple of (system_instruction, conversation_history)
        """
        system_instruction = None
        conversation = []

        for msg in messages:
            if msg.role == "system":
                # Gemini uses system_instruction separately
                system_instruction = msg.content
            elif msg.role == "user":
                conversation.append({"role": "user", "parts": [msg.content]})
            elif msg.role == "assistant":
                conversation.append({"role": "model", "parts": [msg.content]})

        return system_instruction, conversation

    def _estimate_token_count(self, text: str) -> int:
        """Estimate token count (rough approximation).

        Gemini uses a different tokenizer, this is just an estimate.

        Args:
            text: Text to count tokens for

        Returns:
            Estimated token count
        """
        # Rough estimate: ~4 characters per token
        return len(text) // 4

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
            # Convert messages to Gemini format
            system_instruction, conversation = self._convert_messages_to_gemini(
                request.messages
            )

            # Create model instance
            model = genai.GenerativeModel(
                model_name=request.model,
                system_instruction=system_instruction,
            )

            # Prepare generation config
            generation_config = GenerationConfig(
                temperature=request.temperature,
                max_output_tokens=request.max_tokens,
                top_p=request.top_p,
            )

            # Generate content (async)
            # Note: Gemini SDK doesn't have native async, so we use run_in_executor
            import asyncio

            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: model.generate_content(
                    conversation, generation_config=generation_config
                ),
            )

            # Extract content
            content = response.text if hasattr(response, "text") else ""

            # Estimate token usage (Gemini doesn't provide exact counts in free tier)
            prompt_text = " ".join([msg.content for msg in request.messages])
            prompt_tokens = self._estimate_token_count(prompt_text)
            completion_tokens = self._estimate_token_count(content)

            # Convert to unified format
            return ChatCompletionResponse(
                id=f"gemini-{int(time.time())}",
                object="chat.completion",
                created=int(time.time()),
                model=request.model,
                choices=[
                    Choice(
                        index=0,
                        message=Message(role="assistant", content=content),
                        finish_reason="stop",
                    )
                ],
                usage=Usage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                ),
                provider=self.name,
            )

        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise ProviderError(f"Gemini API error: {str(e)}") from e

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
            # Convert messages to Gemini format
            system_instruction, conversation = self._convert_messages_to_gemini(
                request.messages
            )

            # Create model instance
            model = genai.GenerativeModel(
                model_name=request.model,
                system_instruction=system_instruction,
            )

            # Prepare generation config
            generation_config = GenerationConfig(
                temperature=request.temperature,
                max_output_tokens=request.max_tokens,
                top_p=request.top_p,
            )

            # Generate content with streaming
            import asyncio

            loop = asyncio.get_event_loop()

            # Note: Gemini SDK doesn't have native async streaming
            # We'll run the sync iterator in a thread pool
            def _sync_stream():
                return model.generate_content(
                    conversation, generation_config=generation_config, stream=True
                )

            stream = await loop.run_in_executor(None, _sync_stream)

            # Stream chunks
            chunk_id = f"gemini-stream-{int(time.time())}"
            for chunk in stream:
                try:
                    content = chunk.text if hasattr(chunk, "text") else ""

                    yield {
                        "id": chunk_id,
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": request.model,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"content": content},
                                "finish_reason": None,
                            }
                        ],
                        "provider": self.name,
                    }
                except Exception as chunk_error:
                    logger.warning(f"Error processing chunk: {chunk_error}")
                    continue

            # Send final chunk with finish_reason
            yield {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": request.model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                "provider": self.name,
            }

        except Exception as e:
            logger.error(f"Gemini streaming error: {e}")
            raise ProviderError(f"Gemini streaming error: {str(e)}") from e

    def get_available_models(self) -> list[str]:
        """Get list of available models from Gemini.

        Returns:
            List of model IDs
        """
        return self.AVAILABLE_MODELS.copy()

    async def health_check(self) -> HealthCheckResponse:
        """Perform health check on Gemini provider.

        Tests the provider by making a minimal API call and measuring latency.

        Returns:
            HealthCheckResponse with status and metrics
        """
        try:
            start_time = time.time()

            # Create model instance
            model = genai.GenerativeModel(model_name="gemini-1.5-flash")

            # Make a minimal test request (sync)
            import asyncio

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: model.generate_content(
                    "ping", generation_config=GenerationConfig(max_output_tokens=1)
                ),
            )

            latency_ms = (time.time() - start_time) * 1000

            return HealthCheckResponse(
                status="healthy",
                provider=self.name,
                latency_ms=round(latency_ms, 2),
                available_models=len(self.AVAILABLE_MODELS),
            )

        except Exception as e:
            logger.error(f"Gemini health check failed: {e}")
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

# Register Gemini provider with global registry
registry.register("gemini", GeminiProvider)

logger.info("Gemini plugin loaded and registered")
