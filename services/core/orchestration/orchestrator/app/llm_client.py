"""LLM Gateway Client for Orchestrator."""

import logging
from typing import Any, Dict, List, Optional

import httpx

# Import retry logic and circuit breaker from shared libraries
try:
    from libs.common.circuit_breaker import http_circuit_breaker
    from libs.common.retry import retry_http_calls
except ImportError:
    # Fallback for when libs.common is not available
    def retry_http_calls(max_attempts=3, backoff_factor=2.0):
        def decorator(func):
            return func

        return decorator

    def http_circuit_breaker(failure_threshold=5, timeout=60.0, name=None):
        def decorator(func):
            return func

        return decorator


class LLMClient:
    """Client for communicating with LLM Gateway."""

    def __init__(self, llm_gateway_url: str):
        """Initialize LLM client with gateway URL."""
        self.llm_gateway_url = llm_gateway_url.rstrip("/")
        self.logger = logging.getLogger(__name__)

    @http_circuit_breaker(
        failure_threshold=5, timeout=120.0, name="llm_chat_completion"
    )
    @retry_http_calls(max_attempts=3, backoff_factor=2.0)
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        provider: Optional[str] = None,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """
        Send chat completion request to LLM Gateway.

        Args:
            messages: List of message objects with 'role' and 'content'
            model: Model name (optional, uses provider default)
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens to generate
            provider: LLM provider (groq, deepseek, gemini)
            timeout: Request timeout in seconds

        Returns:
            Dictionary with completion response

        Raises:
            httpx.HTTPError: If request fails
            ValueError: If response is invalid
        """
        try:
            # Prepare request payload
            payload = {"messages": messages}

            # Add optional parameters
            if model:
                payload["model"] = model
            if temperature is not None:
                payload["temperature"] = temperature
            if max_tokens:
                payload["max_tokens"] = max_tokens
            if provider:
                payload["provider"] = provider

            self.logger.debug(
                f"Sending LLM request: {len(messages)} messages, model={model}, provider={provider}"
            )

            # Send request to LLM Gateway
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.llm_gateway_url}/chat/completions",
                    json=payload,
                    timeout=timeout,
                )

                if response.status_code == 200:
                    result = response.json()
                    self.logger.debug("LLM request completed successfully")
                    return result
                else:
                    error_msg = (
                        f"LLM Gateway returned {response.status_code}: {response.text}"
                    )
                    self.logger.error(error_msg)
                    raise httpx.HTTPError(error_msg)

        except httpx.TimeoutException as e:
            error_msg = f"LLM Gateway timeout after {timeout}s"
            self.logger.error(error_msg)
            raise httpx.HTTPError(error_msg) from e
        except Exception as e:
            error_msg = f"LLM Gateway error: {str(e)}"
            self.logger.error(error_msg)
            raise

    @http_circuit_breaker(failure_threshold=3, timeout=60.0, name="llm_models")
    @retry_http_calls(max_attempts=2, backoff_factor=1.5)
    async def get_available_models(self, timeout: float = 10.0) -> Dict[str, Any]:
        """
        Get list of available models from LLM Gateway.

        Args:
            timeout: Request timeout in seconds

        Returns:
            Dictionary with available models per provider

        Raises:
            httpx.HTTPError: If request fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.llm_gateway_url}/models", timeout=timeout
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    error_msg = (
                        f"LLM Gateway returned {response.status_code}: {response.text}"
                    )
                    self.logger.error(error_msg)
                    raise httpx.HTTPError(error_msg)

        except httpx.TimeoutException as e:
            error_msg = f"LLM Gateway timeout after {timeout}s"
            self.logger.error(error_msg)
            raise httpx.HTTPError(error_msg) from e
        except Exception as e:
            error_msg = f"LLM Gateway error: {str(e)}"
            self.logger.error(error_msg)
            raise

    @http_circuit_breaker(failure_threshold=3, timeout=30.0, name="llm_health_check")
    @retry_http_calls(max_attempts=2, backoff_factor=1.0)
    async def health_check(self, timeout: float = 5.0) -> Dict[str, Any]:
        """
        Check LLM Gateway health status.

        Args:
            timeout: Request timeout in seconds

        Returns:
            Dictionary with health status

        Raises:
            httpx.HTTPError: If request fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.llm_gateway_url}/health", timeout=timeout
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    error_msg = (
                        f"LLM Gateway returned {response.status_code}: {response.text}"
                    )
                    self.logger.error(error_msg)
                    raise httpx.HTTPError(error_msg)

        except httpx.TimeoutException as e:
            error_msg = f"LLM Gateway timeout after {timeout}s"
            self.logger.error(error_msg)
            raise httpx.HTTPError(error_msg) from e
        except Exception as e:
            error_msg = f"LLM Gateway error: {str(e)}"
            self.logger.error(error_msg)
            raise

    def format_messages_for_agent(
        self, agent_type: str, prompt: str, context: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """
        Format messages for specific agent type.

        Args:
            agent_type: Type of agent (owner, architect, developer)
            prompt: User prompt/request
            context: Task context from context aggregator

        Returns:
            List of formatted messages for LLM
        """
        messages = []

        # System message based on agent type
        system_prompts = {
            "owner": """You are an AI Product Owner assistant. Your role is to:
- Analyze business requirements and user stories
- Create clear, actionable specifications
- Prioritize features based on business value
- Communicate with stakeholders effectively
- Ensure requirements are complete and testable

Respond with clear, structured analysis and recommendations.""",
            "architect": """You are an AI Software Architect assistant. Your role is to:
- Design system architecture and technical solutions
- Make technology stack decisions
- Define system interfaces and data flows
- Ensure scalability, security, and maintainability
- Create technical specifications and diagrams

Respond with detailed technical analysis and architectural recommendations.""",
            "developer": """You are an AI Software Developer assistant. Your role is to:
- Write clean, efficient, and maintainable code
- Implement features according to specifications
- Debug and troubleshoot issues
- Follow best practices and coding standards
- Create unit tests and documentation

Respond with practical code solutions and implementation guidance.""",
        }

        system_message = system_prompts.get(
            agent_type,
            "You are an AI assistant. Provide helpful and accurate responses.",
        )
        messages.append({"role": "system", "content": system_message})

        # Add context if available
        if context and context.get("interactions"):
            # Add recent interactions as conversation history
            interactions = context.get("interactions", {})
            for session_id, session_data in interactions.items():
                if isinstance(session_data, dict) and "messages" in session_data:
                    for msg in session_data["messages"][-3:]:  # Last 3 messages
                        if msg.get("role") in ["user", "assistant"]:
                            messages.append(
                                {
                                    "role": msg["role"],
                                    "content": msg.get("content", ""),
                                }
                            )

        # Add vector context if available
        if context and context.get("vector_snippets"):
            vector_context = "\n".join(
                [
                    snippet.get("content", "")
                    for snippet in context.get("vector_snippets", [])[:3]
                ]
            )
            if vector_context.strip():
                messages.append(
                    {
                        "role": "system",
                        "content": f"Relevant context from knowledge base:\n{vector_context}",
                    }
                )

        # Add user prompt
        messages.append({"role": "user", "content": prompt})

        return messages

    @http_circuit_breaker(failure_threshold=3, timeout=60.0, name="llm_embeddings")
    @retry_http_calls(max_attempts=2, backoff_factor=1.5)
    async def create_embeddings(
        self,
        input_text: str,
        model: str = "text-embedding-3-small",
        provider: str = "openai",
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """
        Generate embeddings using LLM Gateway.

        Args:
            input_text: Text to generate embeddings for
            model: Embedding model to use
            provider: LLM provider (defaults to openai)
            timeout: Request timeout in seconds

        Returns:
            Dictionary with embeddings data

        Raises:
            httpx.HTTPError: If request fails
        """
        try:
            payload = {
                "input": input_text,
                "model": model,
                "provider": provider
            }

            self.logger.debug(
                f"Sending embeddings request: model={model}, provider={provider}, text_length={len(input_text)}"
            )

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.llm_gateway_url}/embeddings",
                    json=payload,
                    timeout=timeout,
                )

                if response.status_code == 200:
                    result = response.json()
                    self.logger.debug("Embeddings request completed successfully")
                    return result
                else:
                    error_msg = (
                        f"LLM Gateway returned {response.status_code}: {response.text}"
                    )
                    self.logger.error(error_msg)
                    raise httpx.HTTPError(error_msg)

        except httpx.TimeoutException as e:
            error_msg = f"LLM Gateway embeddings timeout after {timeout}s"
            self.logger.error(error_msg)
            raise httpx.HTTPError(error_msg) from e
        except Exception as e:
            error_msg = f"LLM Gateway embeddings error: {str(e)}"
            self.logger.error(error_msg)
            raise
