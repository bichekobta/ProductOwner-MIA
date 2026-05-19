"""LLM client services for communicating with LLM Gateway."""

import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from ..config import DEFAULT_LLM_PROVIDER, LLM_GATEWAY_URL

logger = logging.getLogger(__name__)

# Import token logger
try:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent / "shared"))
    from llm_usage_logger import log_llm_usage as log_tokens_db
except ImportError:
    def log_tokens_db(**kwargs):
        logger.warning("Token logging not available")
        return {}

# Wrapper function that logs to both DB and Prometheus
def log_tokens(**kwargs):
    """Log tokens to DB and expose Prometheus metrics."""
    try:
        log_tokens_db(**kwargs)
    except Exception as e:
        logger.warning(f"Failed to log tokens to DB: {e}")
    
    # Expose metrics to Prometheus
    try:
        from ..main import llm_tokens_total, llm_cost_total, llm_requests_total
        
        model = kwargs.get("model_name", "unknown")
        provider = kwargs.get("provider", "unknown")
        prompt_tokens = kwargs.get("prompt_tokens", 0)
        completion_tokens = kwargs.get("completion_tokens", 0)
        
        # Record prompt tokens
        llm_tokens_total.labels(
            model=model,
            agent="owner",
            provider=provider,
            token_type="prompt"
        ).inc(prompt_tokens)
        
        # Record completion tokens
        llm_tokens_total.labels(
            model=model,
            agent="owner",
            provider=provider,
            token_type="completion"
        ).inc(completion_tokens)
        
        # Record request
        llm_requests_total.labels(
            model=model,
            agent="owner",
            provider=provider,
            status="success"
        ).inc()
        
        # Estimate cost
        cost = 0.0
        if "claude" in model.lower():
            cost = (prompt_tokens * 0.003 + completion_tokens * 0.015) / 1000
        elif "deepseek" in model.lower():
            cost = (prompt_tokens * 0.0014 + completion_tokens * 0.0042) / 1000
        elif "gemini" in model.lower():
            cost = (prompt_tokens * 0.0005 + completion_tokens * 0.0015) / 1000
        
        if cost > 0:
            llm_cost_total.labels(
                model=model,
                agent="owner",
                provider=provider
            ).inc(cost)
    except Exception as e:
        logger.warning(f"Failed to update Prometheus metrics: {e}")


async def call_llm_chat(
    messages: List[Dict[str, str]],
    *,
    model: str,
    temperature: float,
    max_tokens: int,
    response_format: Optional[Dict[str, Any]] = None,
    response_mime_type: Optional[str] = None,
    response_json_schema: Optional[Dict[str, Any]] = None,
    provider: Optional[str] = None,
) -> str:
    """Call LLM Gateway for chat (messages, model, temperature, max_tokens, response_format optional)."""
    try:
        llm_provider = provider or DEFAULT_LLM_PROVIDER
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if llm_provider:
            payload["provider"] = llm_provider

        # Add response_format if specified (for structured outputs)
        if response_format:
            payload["response_format"] = response_format
        if response_mime_type:
            payload["response_mime_type"] = response_mime_type
        if response_json_schema:
            payload["response_json_schema"] = response_json_schema

        async with httpx.AsyncClient(timeout=300.0) as client:
            start_time = time.time()
            response = await client.post(
                f"{LLM_GATEWAY_URL}/api/v1/chat/completions",
                json=payload,
            )
            response.raise_for_status()
            response_time_ms = int((time.time() - start_time) * 1000)
            data = response.json()
            
            # Log token usage
            try:
                usage = data.get("usage", {})
                log_tokens(
                    agent_name="owner",
                    model_name=data.get("model", model),
                    provider=data.get("provider", llm_provider or "unknown"),
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    response_time_ms=response_time_ms,
                    temperature=temperature,
                    max_tokens_requested=max_tokens
                )
            except Exception as e:
                logger.warning(f"Failed to log token usage: {e}")
            
            choices = data.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
            return ""
    except Exception as exc:
        logger.error("LLM chat call failed: %s", exc, exc_info=True)
        raise
