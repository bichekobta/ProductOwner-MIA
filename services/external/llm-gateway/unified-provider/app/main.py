"""Unified LLM Provider - FastAPI Application.

This is the main FastAPI application that provides a unified interface to
multiple LLM providers through a plugin architecture.
"""

import logging
import time
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    Info,
    generate_latest,
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
)

from .cache import cache_manager
from .config import settings
from .core import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ProviderError,
    ProviderFactory,
    ProviderNotFoundError,
    registry,
)

# Configure logging
logger = logging.getLogger(__name__)

# ============================================================================
# PROMETHEUS METRICS
# ============================================================================

# Create custom registry for this application
prom_registry = CollectorRegistry()

# Application info
app_info = Info(
    "llm_unified_provider",
    "LLM Unified Provider application information",
    registry=prom_registry
)
app_info.info({
    "version": "1.0.0",
    "environment": settings.environment,
})

# Request counters
requests_total = Counter(
    "llm_requests_total",
    "Total number of LLM requests",
    ["provider", "model", "status"],
    registry=prom_registry
)

# Request latency histogram
request_duration_seconds = Histogram(
    "llm_request_duration_seconds",
    "LLM request duration in seconds",
    ["provider", "model"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0, 180.0],
    registry=prom_registry
)

# Cache metrics
cache_hits_total = Counter(
    "llm_cache_hits_total",
    "Total number of cache hits",
    ["provider"],
    registry=prom_registry
)

cache_misses_total = Counter(
    "llm_cache_misses_total",
    "Total number of cache misses",
    ["provider"],
    registry=prom_registry
)

# Token usage
tokens_consumed_total = Counter(
    "llm_tokens_consumed_total",
    "Total number of tokens consumed",
    ["provider", "model", "type"],  # type: prompt, completion, total
    registry=prom_registry
)

# Provider health
provider_health = Gauge(
    "llm_provider_health",
    "Provider health status (1=healthy, 0=unhealthy)",
    ["provider"],
    registry=prom_registry
)

# Active requests
active_requests = Gauge(
    "llm_active_requests",
    "Number of currently active requests",
    ["provider"],
    registry=prom_registry
)

# Errors counter
errors_total = Counter(
    "llm_errors_total",
    "Total number of errors",
    ["provider", "error_type"],
    registry=prom_registry
)

# ============================================================================
# FASTAPI APPLICATION
# ============================================================================

app = FastAPI(
    title="LLM Unified Provider",
    description="Unified LLM provider with plugin architecture supporting multiple providers",
    version="1.0.0",
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
)

# ============================================================================
# CORS MIDDLEWARE
# ============================================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"] if settings.cors_allow_methods == "*" else settings.cors_allow_methods.split(","),
    allow_headers=["*"] if settings.cors_allow_headers == "*" else settings.cors_allow_headers.split(","),
)

# ============================================================================
# GLOBAL STATE
# ============================================================================

# Dictionary of initialized provider instances
providers: dict[str, Any] = {}


# ============================================================================
# STARTUP EVENT
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize providers on application startup.

    This function:
    1. Imports all plugin modules (which auto-register providers)
    2. Creates instances of all enabled providers
    3. Stores instances in global providers dict
    """
    global providers

    logger.info("=" * 60)
    logger.info("Starting Unified LLM Provider")
    logger.info("=" * 60)

    # Import all plugins (this triggers auto-registration)
    try:
        logger.info("Importing plugins...")

        # Import all plugins - each plugin auto-registers itself
        from .plugins import anthropic, deepseek, gemini, groq

        logger.info(f"Registered providers: {registry.list_providers()}")

    except Exception as e:
        logger.error(f"Failed to import plugins: {e}")
        # Continue anyway - providers can be registered manually

    # Create provider instances
    try:
        logger.info("Creating provider instances...")
        providers = ProviderFactory.create_all_providers(
            enabled_providers=settings.enabled_providers_list
        )

        if providers:
            logger.info(
                f"Successfully initialized {len(providers)} provider(s): "
                f"{list(providers.keys())}"
            )
        else:
            logger.warning(
                "No providers were initialized. "
                "Check your ENABLED_PROVIDERS and API key configuration."
            )

    except Exception as e:
        logger.error(f"Failed to create providers: {e}")
        # Continue anyway - app can still serve health/docs endpoints

    # Check cache
    cache_health = cache_manager.healthcheck()
    if cache_health["status"] == "healthy":
        logger.info("Cache is healthy")
    elif cache_health["status"] == "disabled":
        logger.info("Cache is disabled")
    else:
        logger.warning("Cache is unhealthy")

    logger.info("=" * 60)
    logger.info("Unified LLM Provider ready!")
    logger.info("=" * 60)


# ============================================================================
# HEALTH ENDPOINTS
# ============================================================================


@app.get("/health")
async def health_check():
    """Health check endpoint.

    Returns the overall health status and health of each provider.

    Returns:
        {
            "status": "healthy|degraded|unhealthy",
            "providers": {
                "groq": {"status": "healthy", ...},
                "deepseek": {"status": "healthy", ...}
            },
            "cache": {"status": "healthy", ...},
            "total_providers": 4,
            "healthy_providers": 3
        }
    """
    provider_health_status = {}

    # Check each provider
    for name, provider in providers.items():
        try:
            health = await provider.health_check()
            provider_health_status[name] = health.dict()

            # Metrics: update provider health gauge
            if health.status == "healthy":
                provider_health.labels(provider=name).set(1)
            else:
                provider_health.labels(provider=name).set(0)

        except Exception as e:
            logger.error(f"Health check failed for {name}: {e}")
            provider_health_status[name] = {
                "status": "error",
                "error": str(e)
            }
            # Metrics: provider unhealthy
            provider_health.labels(provider=name).set(0)

    # Count healthy providers
    healthy_count = sum(
        1 for p in provider_health_status.values()
        if p.get("status") == "healthy"
    )

    # Overall status
    if healthy_count == len(providers) and len(providers) > 0:
        overall_status = "healthy"
    elif healthy_count > 0:
        overall_status = "degraded"
    else:
        overall_status = "unhealthy"

    # Cache health
    cache_health = cache_manager.healthcheck()

    return {
        "status": overall_status,
        "providers": provider_health_status,
        "cache": cache_health,
        "total_providers": len(providers),
        "healthy_providers": healthy_count
    }


@app.get("/health/")
async def health_check_trailing_slash():
    """Health check with trailing slash (redirect to /health)."""
    return await health_check()


# ============================================================================
# PROVIDER ENDPOINTS
# ============================================================================


@app.get("/providers")
async def list_providers():
    """List all available providers.

    Returns:
        {
            "providers": [
                {
                    "name": "groq",
                    "status": "healthy",
                    "models_count": 5
                },
                ...
            ]
        }
    """
    provider_list = []

    for name, provider in providers.items():
        try:
            models = provider.get_available_models()
            health = await provider.health_check()

            provider_list.append({
                "name": name,
                "status": health.status,
                "models_count": len(models)
            })
        except Exception as e:
            logger.error(f"Failed to get info for provider {name}: {e}")
            provider_list.append({
                "name": name,
                "status": "error",
                "error": str(e)
            })

    return {"providers": provider_list}


@app.get("/models")
async def list_models():
    """List all available models from all providers.

    Returns:
        {
            "object": "list",
            "data": [
                {
                    "id": "llama-3.3-70b-versatile",
                    "object": "model",
                    "created": 0,
                    "owned_by": "groq",
                    "provider": "groq"
                },
                ...
            ]
        }
    """
    all_models = []

    for name, provider in providers.items():
        try:
            models = provider.get_available_models()
            for model_id in models:
                all_models.append({
                    "id": model_id,
                    "object": "model",
                    "created": 0,
                    "owned_by": name,
                    "provider": name
                })
        except Exception as e:
            logger.error(f"Failed to get models from provider {name}: {e}")

    return {
        "object": "list",
        "data": all_models
    }


# ============================================================================
# CHAT COMPLETION ENDPOINTS
# ============================================================================


@app.post("/chat/completions", response_model=ChatCompletionResponse)
@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completion(request: dict[str, Any]) -> ChatCompletionResponse:
    """Create a chat completion.

    This is the main endpoint for generating chat completions using any
    available provider.

    Request body:
        {
            "provider": "groq",  // Optional, defaults to first available
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "user", "content": "Hello!"}
            ],
            "temperature": 0.7,
            "max_tokens": 100
        }

    Returns:
        ChatCompletionResponse with the generated completion

    Raises:
        HTTPException 400: Invalid request or provider not available
        HTTPException 500: Provider error during completion
    """
    # Extract provider name
    provider_name = request.get("provider")

    # If no provider specified, use first available
    if not provider_name:
        if not providers:
            raise HTTPException(
                status_code=503,
                detail="No providers available"
            )
        provider_name = list(providers.keys())[0]
        logger.info(f"No provider specified, using default: {provider_name}")

    # Validate provider exists
    if provider_name not in providers:
        raise HTTPException(
            status_code=400,
            detail=f"Provider '{provider_name}' not available. "
                   f"Available providers: {list(providers.keys())}"
        )

    provider = providers[provider_name]

    # Parse request
    try:
        chat_request = ChatCompletionRequest(**request)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid request: {str(e)}"
        )

    # Generate cache key
    cache_key = cache_manager.generate_key(
        provider_name,
        {
            "model": chat_request.model,
            "messages": [{"role": m.role, "content": m.content} for m in chat_request.messages],
            "temperature": chat_request.temperature,
            "max_tokens": chat_request.max_tokens,
            "top_p": chat_request.top_p,
        }
    )

    # Check cache
    cached_response = cache_manager.get(cache_key)
    if cached_response:
        # Metrics: cache hit
        cache_hits_total.labels(provider=provider_name).inc()

        cached_response["cached"] = True
        return ChatCompletionResponse(**cached_response)

    # Metrics: cache miss
    cache_misses_total.labels(provider=provider_name).inc()

    # Metrics: track active request
    active_requests.labels(provider=provider_name).inc()

    # Call provider with timing
    start_time = time.time()
    try:
        logger.info(
            f"Chat completion request: "
            f"provider={provider_name}, "
            f"model={chat_request.model}, "
            f"messages={len(chat_request.messages)}"
        )

        response = await provider.chat_completion(chat_request)

        # Metrics: record duration
        duration = time.time() - start_time
        request_duration_seconds.labels(
            provider=provider_name,
            model=chat_request.model
        ).observe(duration)

        # Metrics: successful request
        requests_total.labels(
            provider=provider_name,
            model=chat_request.model,
            status="success"
        ).inc()

        # Metrics: token usage
        if response.usage:
            tokens_consumed_total.labels(
                provider=provider_name,
                model=chat_request.model,
                type="prompt"
            ).inc(response.usage.prompt_tokens)

            tokens_consumed_total.labels(
                provider=provider_name,
                model=chat_request.model,
                type="completion"
            ).inc(response.usage.completion_tokens)

            tokens_consumed_total.labels(
                provider=provider_name,
                model=chat_request.model,
                type="total"
            ).inc(response.usage.total_tokens)

        # Cache the response
        cache_manager.set(cache_key, response.dict())

        logger.info(
            f"Chat completion success: "
            f"provider={provider_name}, "
            f"tokens={response.usage.total_tokens}, "
            f"duration={duration:.2f}s"
        )

        return response

    except ProviderError as e:
        # Metrics: error tracking
        errors_total.labels(
            provider=provider_name,
            error_type="provider_error"
        ).inc()

        requests_total.labels(
            provider=provider_name,
            model=chat_request.model,
            status="error"
        ).inc()

        logger.error(f"Provider error ({provider_name}): {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Provider error: {str(e)}"
        )
    except Exception as e:
        # Metrics: unexpected error
        errors_total.labels(
            provider=provider_name,
            error_type="internal_error"
        ).inc()

        requests_total.labels(
            provider=provider_name,
            model=chat_request.model,
            status="error"
        ).inc()

        logger.error(f"Unexpected error ({provider_name}): {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {str(e)}"
        )
    finally:
        # Metrics: decrement active requests
        active_requests.labels(provider=provider_name).dec()


# ============================================================================
# CACHE MANAGEMENT ENDPOINTS
# ============================================================================


@app.get("/cache/stats")
async def cache_stats():
    """Get cache statistics.

    Returns cache stats including number of keys, memory usage, etc.
    """
    return cache_manager.get_stats()


@app.delete("/cache/clear")
async def clear_cache(pattern: str = "llm:unified:*"):
    """Clear cache keys matching a pattern.

    Query params:
        pattern: Redis pattern (default: "llm:unified:*")

    Returns:
        Number of keys deleted
    """
    count = cache_manager.clear_pattern(pattern)
    return {"deleted": count, "pattern": pattern}


# ============================================================================
# METRICS ENDPOINT
# ============================================================================


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint.

    Returns metrics in Prometheus text format for scraping.
    """
    metrics_output = generate_latest(prom_registry)
    return Response(
        content=metrics_output,
        media_type=CONTENT_TYPE_LATEST
    )


# ============================================================================
# ROOT ENDPOINT
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "LLM Unified Provider",
        "version": "1.0.0",
        "architecture": "plugin-based",
        "environment": settings.environment,
        "providers": list(providers.keys()),
        "total_providers": len(providers),
        "cache_enabled": settings.enable_cache,
        "docs_url": "/docs" if settings.is_development else None
    }


# ============================================================================
# ERROR HANDLERS
# ============================================================================


@app.exception_handler(ProviderNotFoundError)
async def provider_not_found_handler(request, exc: ProviderNotFoundError):
    """Handle ProviderNotFoundError."""
    return JSONResponse(
        status_code=404,
        content={
            "error": "provider_not_found",
            "message": str(exc),
            "provider": exc.provider_name,
            "available_providers": exc.available_providers
        }
    )


@app.exception_handler(ProviderError)
async def provider_error_handler(request, exc: ProviderError):
    """Handle generic ProviderError."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "provider_error",
            "message": str(exc)
        }
    )
