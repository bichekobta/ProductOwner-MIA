"""LLM Gateway - Main gateway that routes to provider services with fallback support."""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Debug mode disabled - debugpy removed for performance

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="LLM Gateway",
    description="Multi-provider LLM gateway with fallback and circuit breaker",
    version="1.0.0",
)

# CORS
cors_origins = (
    os.getenv("_CORS_ORIGINS", "*").split(",")
    if os.getenv("_CORS_ORIGINS") != "*"
    else ["*"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup Prometheus metrics exposure (Token tracking)
from fastapi.responses import Response

@app.get("/metrics")
async def metrics():
    """Expose Prometheus metrics (placeholder)."""
    return Response(
        "# Metrics registered via architect/developer/owner agents\n",
        media_type="text/plain; version=0.0.4"
    )

# Prometheus metrics endpoint registered at /metrics

# Launch background health refresh
@app.on_event("startup")
async def _startup_health_refresh():
    asyncio.create_task(refresh_provider_health())


# ============================================================================
# BACKGROUND TASKS
# ============================================================================


async def refresh_provider_health():
    """Refresh provider health in the background to keep /health lightweight."""
    while True:
        providers_status = {}

        for provider in ENABLED_PROVIDERS:
            url = PROVIDER_URLS.get(provider)
            if not url:
                providers_status[provider] = {
                    "status": "not_configured",
                    "url": None,
                    "circuit_breaker": "n/a",
                }
                continue

            try:
                async with httpx.AsyncClient(
                    timeout=HEALTH_PROBE_TIMEOUT_SECONDS
                ) as client:
                    response = await client.get(f"{url}/health")
                    health_data = {}
                    if response.status_code == 200:
                        try:
                            health_data = response.json()
                        except Exception:
                            # Some providers (e.g., vLLM) return plain text health responses.
                            health_data = {"message": response.text}

                    providers_status[provider] = {
                        "status": "healthy"
                        if response.status_code == 200
                        else "unhealthy",
                        "url": url,
                        "circuit_breaker": "open"
                        if is_circuit_open(provider)
                        else "closed",
                        "details": health_data,
                    }
            except Exception as e:
                providers_status[provider] = {
                    "status": "unreachable",
                    "url": url,
                    "circuit_breaker": "open"
                    if is_circuit_open(provider)
                    else "closed",
                    "error": str(e),
                }

        any_healthy = any(p["status"] == "healthy" for p in providers_status.values())
        overall_status = "healthy" if any_healthy else "degraded"

        async with provider_health_lock:
            provider_health_cache["timestamp"] = datetime.now().isoformat()
            provider_health_cache["providers"] = providers_status
            provider_health_cache["status"] = overall_status

        await asyncio.sleep(HEALTH_REFRESH_SECONDS)


# Configuration
GROQ_SERVICE_URL = os.getenv("GROQ_SERVICE_URL", "http://groq-service:8001")
GEMINI_SERVICE_URL = os.getenv("GEMINI_SERVICE_URL", "http://gemini-service:8003")
DEEPSEEK_SERVICE_URL = os.getenv("DEEPSEEK_SERVICE_URL", "http://deepseek-service:8003")
ANTHROPIC_SERVICE_URL = os.getenv("ANTHROPIC_SERVICE_URL", "http://anthropic-service:8004")
VLLM_SERVICE_URL = os.getenv("VLLM_SERVICE_URL", "http://vllm:8000")
# vLLM está comentado en docker-compose.yml por defecto, así que no lo incluimos en los valores por defecto
# Anthropic está disponible pero solo se usa cuando se especifica explícitamente el modelo Claude
# DeepSeek optimizado para generación de código con deepseek-coder
# El orden por defecto prioriza DeepSeek para código: deepseek,groq,gemini
ENABLED_PROVIDERS = os.getenv("_ENABLED_PROVIDERS", "anthropic,deepseek,groq,gemini").split(",")
FALLBACK_ORDER = os.getenv("_FALLBACK_ORDER", "deepseek,groq,gemini").split(",")

# Concurrency and throttling (tuned for Gemini free tier defaults)
GEMINI_MAX_CONCURRENCY = int(os.getenv("GEMINI_MAX_CONCURRENCY", "5"))
GEMINI_DEGRADED_CONCURRENCY = int(os.getenv("GEMINI_DEGRADED_CONCURRENCY", "2"))
GEMINI_QUEUE_MAXSIZE = int(
    os.getenv("GEMINI_QUEUE_MAXSIZE", "100")
)  # Increased for no-fail policy
GEMINI_QUEUE_TIMEOUT_SECONDS = float(
    os.getenv("GEMINI_QUEUE_TIMEOUT_SECONDS", "120")
)  # Increased to wait longer
GEMINI_QUEUE_BACKOFF_BASE_SECONDS = float(
    os.getenv("GEMINI_QUEUE_BACKOFF_BASE_SECONDS", "1.0")
)
GEMINI_TOKEN_BUCKET_RATE_PER_SEC = float(
    os.getenv("GEMINI_TOKEN_BUCKET_RATE_PER_SEC", str(1 / 10))
)
GEMINI_TOKEN_BUCKET_BURST = int(os.getenv("GEMINI_TOKEN_BUCKET_BURST", "3"))
GEMINI_DEGRADED_MIN_WAIT_SECONDS = float(
    os.getenv("GEMINI_DEGRADED_MIN_WAIT_SECONDS", "3.0")
)
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))
# Spillover configuration: when Gemini queue is saturated, redirect to vLLM
GEMINI_SPILLOVER_THRESHOLD = float(
    os.getenv("GEMINI_SPILLOVER_THRESHOLD", "0.7")
)  # 70% queue capacity

# Timeouts
PROVIDER_TIMEOUT_SECONDS = float(os.getenv("PROVIDER_TIMEOUT_SECONDS", "35"))
CLIENT_TIMEOUT_SECONDS = float(os.getenv("CLIENT_TIMEOUT_SECONDS", "90"))
HEALTH_REFRESH_SECONDS = float(os.getenv("PROVIDER_HEALTH_REFRESH_SECONDS", "15"))
HEALTH_PROBE_TIMEOUT_SECONDS = float(os.getenv("PROVIDER_HEALTH_PROBE_TIMEOUT", "3"))
VLLM_MAX_CONCURRENCY = int(
    os.getenv("VLLM_MAX_CONCURRENCY", "5")
)  # Increased to handle spillover
VLLM_QUEUE_MAXSIZE = int(os.getenv("VLLM_QUEUE_MAXSIZE", "50"))  # Queue for waiting
VLLM_QUEUE_TIMEOUT_SECONDS = float(
    os.getenv("VLLM_QUEUE_TIMEOUT_SECONDS", "120")
)  # Wait longer, no fail
ONPREM_FALLBACK_MODEL = os.getenv(
    "ONPREM_FALLBACK_MODEL", "unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit"
)
ONPREM_PROVIDER = os.getenv("ONPREM_PROVIDER", "vllm")
GEMINI_DEFAULT_MODEL = os.getenv("GEMINI_DEFAULT_MODEL", "gemini-2.5-flash")

# Circuit breaker state
circuit_breaker_state = {
    "groq": {"failures": 0, "last_failure": None, "is_open": False},
    "deepseek": {"failures": 0, "last_failure": None, "is_open": False},
    "gemini": {"failures": 0, "last_failure": None, "is_open": False},
    "vllm": {"failures": 0, "last_failure": None, "is_open": False},
}
CIRCUIT_BREAKER_THRESHOLD = 3
CIRCUIT_BREAKER_TIMEOUT = 60  # seconds


# ============================================================================
# MODELS
# ============================================================================


class Message(BaseModel):
    """Chat message."""

    role: str = Field(..., description="Message role")
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    """Chat completion request."""

    model: str = Field(
        default="auto", description="Model to use or 'auto' for automatic selection"
    )
    messages: List[Message] = Field(..., description="List of messages")
    temperature: float = Field(
        default=0.7, ge=0.0, le=2.0, description="Sampling temperature"
    )
    max_completion_tokens: Optional[int] = Field(
        default=None, description="Max completion tokens to generate (DeepSeek)"
    )
    top_p: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="Nucleus sampling"
    )
    stream: bool = Field(default=False, description="Stream response")
    provider: Optional[str] = Field(default=None, description="Force specific provider")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type for responses (e.g., application/json)",
    )
    response_json_schema: Optional[Dict[str, Any]] = Field(
        default=None,
        description="JSON Schema for structured output (Gemini structured outputs)",
    )


class ChatCompletionResponse(BaseModel):
    """Chat completion response."""

    id: str
    object: str
    created: int
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int]
    provider: str
    cached: bool = False


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    timestamp: str
    providers: Dict[str, Dict[str, Any]]


# ============================================================================
# CIRCUIT BREAKER
# ============================================================================


def is_circuit_open(provider: str) -> bool:
    """Check if circuit breaker is open for a provider."""
    state = circuit_breaker_state.get(provider)
    if not state or not state["is_open"]:
        return False

    # Check if timeout has passed
    if state["last_failure"]:
        elapsed = (datetime.now() - state["last_failure"]).total_seconds()
        if elapsed > CIRCUIT_BREAKER_TIMEOUT:
            # Reset circuit
            state["failures"] = 0
            state["is_open"] = False
            state["last_failure"] = None
            logger.info(f"✅ Circuit breaker closed for {provider}")
            return False

    return True


def record_failure(provider: str):
    """Record a failure for circuit breaker."""
    state = circuit_breaker_state.get(provider)
    if not state:
        return

    state["failures"] += 1
    state["last_failure"] = datetime.now()

    if state["failures"] >= CIRCUIT_BREAKER_THRESHOLD:
        state["is_open"] = True
        logger.warning(
            f"⚠️ Circuit breaker opened for {provider} after {state['failures']} failures"
        )


def record_success(provider: str):
    """Record a success for circuit breaker."""
    state = circuit_breaker_state.get(provider)
    if not state:
        return

    # Reset on success
    state["failures"] = 0
    state["last_failure"] = None
    state["is_open"] = False


# ============================================================================
# PROVIDER ROUTING
# ============================================================================

PROVIDER_URLS = {
    "groq": GROQ_SERVICE_URL,
    "deepseek": DEEPSEEK_SERVICE_URL,
    "gemini": GEMINI_SERVICE_URL,
    "anthropic": ANTHROPIC_SERVICE_URL,
    "vllm": VLLM_SERVICE_URL,
}

# Explicit model-to-provider routing (ensures models hosted in vLLM go there)
MODEL_PROVIDER_MAP = {
    "unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit": ["vllm"],
    "gemini-2.5-flash": ["gemini"],
    "gemini-3-pro-preview": ["gemini"],
    "claude-sonnet-4-20250514": ["anthropic"],  # Claude Sonnet 4 (latest)
    "deepseek-chat": ["deepseek"],  # DeepSeek V3 conversational model
    "deepseek-coder": ["deepseek"],  # DeepSeek Coder V2 - optimized for code
    "deepseek-reasoner": ["deepseek"],  # DeepSeek R1 - advanced reasoning
    "claude-3-5-sonnet-20241022": ["anthropic"],
    "claude-3-5-sonnet-20240620": ["anthropic"],
    "claude-3-opus-20240229": ["anthropic"],
    "claude-3-sonnet-20240229": ["anthropic"],
    "claude-3-haiku-20240307": ["anthropic"],
    "claude-2.1": ["anthropic"],
    "claude-2.0": ["anthropic"],
    "claude-instant-1.2": ["anthropic"],
}

# Optional allowlist per provider (if empty/absent -> accepts any model id)
PROVIDER_MODEL_ALLOWLIST: Dict[str, set[str]] = {
    "vllm": {
        "unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit",
        ONPREM_FALLBACK_MODEL,
    },
    # groq/gemini accept their own catalog; gateway won't filter them unless specified
}

# Very small round-robin state for load spreading among eligible providers
rr_index = 0
rr_lock = threading.Lock()


def provider_supports_model(provider: str, model: str) -> bool:
    """Check if a provider is allowed to serve a model."""
    allow = PROVIDER_MODEL_ALLOWLIST.get(provider)
    if allow and model not in allow:
        return False
    return True


def provider_endpoint(provider: str, route: str) -> str:
    """Build provider-specific endpoint path (vLLM and DeepSeek use /v1/* OpenAI routes)."""
    if provider in ["vllm", "deepseek"]:
        return f"/v1{route}"
    return route


# Provider health cache (keeps /health light)
provider_health_cache: Dict[str, Any] = {
    "timestamp": None,
    "providers": {},
    "status": "unknown",
}
provider_health_lock = asyncio.Lock()

# ============================================================================
# THROTTLING / QUEUEING HELPERS (Gemini)
# ============================================================================


class TokenBucket:
    """Simple token bucket rate limiter."""

    def __init__(self, rate_per_sec: float, capacity: int):
        self.rate = max(rate_per_sec, 0.0001)
        self.capacity = max(capacity, 1)
        self.tokens = self.capacity
        self.last_refill = time.monotonic()
        self.lock = asyncio.Lock()

    async def wait_for_token(self) -> float:
        """Consume one token; returns seconds to wait if not immediately available."""
        async with self.lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_refill = now

            if self.tokens >= 1:
                self.tokens -= 1
                return 0.0

            missing = 1 - self.tokens
            wait_time = missing / self.rate
            return max(wait_time, 0.0)


class GeminiLimiter:
    """Concurrency + queue controller tuned for Gemini."""

    def __init__(
        self,
        normal_limit: int,
        degraded_limit: int,
        max_queue: int,
    ):
        self.normal_limit = max(normal_limit, 1)
        self.degraded_limit = max(degraded_limit, 1)
        self.max_queue = max_queue
        self.active = 0
        self.wait_queue: deque[asyncio.Future] = deque()
        self.lock = asyncio.Lock()

    def _current_limit(self, degraded: bool) -> int:
        return self.degraded_limit if degraded else self.normal_limit

    async def acquire(self, degraded: bool, queue_timeout: float) -> bool:
        """Attempt to acquire a slot; returns False on queue overflow/timeout."""
        async with self.lock:
            limit = self._current_limit(degraded)

            if self.active < limit:
                self.active += 1
                return True

            if len(self.wait_queue) >= self.max_queue:
                return False

            waiter: asyncio.Future = asyncio.get_event_loop().create_future()
            self.wait_queue.append(waiter)

        try:
            await asyncio.wait_for(waiter, timeout=queue_timeout)
        except asyncio.TimeoutError:
            async with self.lock:
                try:
                    self.wait_queue.remove(waiter)
                except ValueError:
                    pass
            return False

        return not waiter.cancelled()

    async def release(self):
        async with self.lock:
            if self.active > 0:
                self.active -= 1

            while self.wait_queue:
                waiter = self.wait_queue.popleft()
                if not waiter.done():
                    self.active += 1
                    waiter.set_result(True)
                    break


gemini_token_bucket = TokenBucket(
    rate_per_sec=GEMINI_TOKEN_BUCKET_RATE_PER_SEC,
    capacity=GEMINI_TOKEN_BUCKET_BURST,
)
gemini_limiter = GeminiLimiter(
    GEMINI_MAX_CONCURRENCY,
    GEMINI_DEGRADED_CONCURRENCY,
    GEMINI_QUEUE_MAXSIZE,
)
# vLLM uses same limiter architecture for consistent behavior
vllm_limiter = GeminiLimiter(
    normal_limit=VLLM_MAX_CONCURRENCY,
    degraded_limit=2,  # Reduce when degraded
    max_queue=VLLM_QUEUE_MAXSIZE,
)


def is_gemini_saturated() -> bool:
    """Check if Gemini is saturated and should spillover to vLLM."""
    queue_length = len(gemini_limiter.wait_queue)
    active_count = gemini_limiter.active
    limit = gemini_limiter.normal_limit

    # Calculate saturation level
    total_load = active_count + queue_length
    max_capacity = limit + gemini_limiter.max_queue
    saturation = total_load / max_capacity if max_capacity > 0 else 0

    # Spillover if saturation exceeds threshold
    return saturation >= GEMINI_SPILLOVER_THRESHOLD


def select_provider(request: ChatCompletionRequest) -> tuple[str, str]:
    """Select provider based on request and availability with intelligent spillover."""

    def _next_rr(candidates: List[str]) -> str:
        """Simple round-robin among candidate providers."""
        global rr_index
        with rr_lock:
            if not candidates:
                raise HTTPException(
                    status_code=503, detail="No LLM providers available"
                )
            provider = candidates[rr_index % len(candidates)]
            rr_index += 1
            return provider

    # If provider is explicitly forced, respect it
    if request.provider and request.provider in ENABLED_PROVIDERS:
        if is_circuit_open(request.provider) and len(ENABLED_PROVIDERS) > 1:
            raise HTTPException(
                status_code=503,
                detail=f"Provider {request.provider} temporarily unavailable (circuit breaker open)",
            )
        return request.provider, PROVIDER_URLS[request.provider]

    # Candidate providers for this model (if mapped)
    mapped_providers = MODEL_PROVIDER_MAP.get(request.model)

    # INTELLIGENT SPILLOVER LOGIC
    # If model is not explicitly mapped, check if we should use spillover
    if not mapped_providers:
        # Check if Gemini is saturated
        gemini_saturated = is_gemini_saturated()
        vllm_available = (
            "vllm" in ENABLED_PROVIDERS
            and not is_circuit_open("vllm")
            and PROVIDER_URLS.get("vllm")
        )

        if gemini_saturated and vllm_available:
            # Spillover to vLLM: translate request to use on-prem model
            logger.info(
                f"🔄 Gemini saturated (spillover triggered), redirecting to vLLM with model {ONPREM_FALLBACK_MODEL}"
            )
            return "vllm", PROVIDER_URLS["vllm"]

    candidates: List[str] = []

    if mapped_providers:
        candidates = [
            p
            for p in mapped_providers
            if p in ENABLED_PROVIDERS
            and not is_circuit_open(p)
            and PROVIDER_URLS.get(p)
            and provider_supports_model(p, request.model)
        ]
    else:
        # If no explicit mapping, use enabled providers respecting circuit breaker
        candidates = [
            p
            for p in FALLBACK_ORDER
            if p in ENABLED_PROVIDERS
            and not is_circuit_open(p)
            and PROVIDER_URLS.get(p)
            and provider_supports_model(p, request.model)
        ]

    if candidates:
        chosen = _next_rr(candidates)
        return chosen, PROVIDER_URLS[chosen]

    raise HTTPException(status_code=503, detail="No LLM providers available")


async def call_provider(
    provider: str,
    url: str,
    request: ChatCompletionRequest,
    timeout: float = PROVIDER_TIMEOUT_SECONDS,
) -> ChatCompletionResponse:
    """Call a provider service with intelligent queueing."""

    # For vLLM, use limiter with queue (similar to Gemini)
    acquired_vllm = False
    if provider == "vllm":
        degraded = is_circuit_open("vllm")
        acquired = await vllm_limiter.acquire(
            degraded=degraded, queue_timeout=VLLM_QUEUE_TIMEOUT_SECONDS
        )
        if not acquired:
            logger.warning(
                "⚠️ vLLM queue saturated (timeout after %.1fs)",
                VLLM_QUEUE_TIMEOUT_SECONDS,
            )
            record_failure(provider)
            raise HTTPException(
                status_code=503,
                detail=f"vLLM busy (queue timeout after {VLLM_QUEUE_TIMEOUT_SECONDS}s)",
            )
        acquired_vllm = True

    try:
        logger.info(f"🚀 Calling provider: {provider} at {url}")

        # Prepare payload
        payload = request.model_dump(exclude={"provider"}, exclude_none=True)

        # Log payload for debugging (especially max_completion_tokens)
        logger.warning(
            f"🔍 [LLM-Gateway] Forwarding to {provider} | model={payload.get('model')} | "
            f"max_completion_tokens={payload.get('max_completion_tokens')} | temperature={payload.get('temperature')} | "
            f"messages_count={len(payload.get('messages', []))}"
        )

        # ⭐ SAFETY: Strip structured output params for vLLM (defense in depth)
        if provider == "vllm":
            if payload.pop("response_mime_type", None) or payload.pop(
                "response_json_schema", None
            ):
                logger.warning(
                    "🔧 Removed structured output parameters for vLLM compatibility (should not reach here)"
                )

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{url}{provider_endpoint(provider, '/chat/completions')}",
                json=payload,
            )

            if response.status_code != 200:
                logger.error(
                    f"❌ Provider {provider} returned status {response.status_code}: {response.text}"
                )
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Provider error: {response.text}",
                )

            data = response.json()
            # Normalize response payload
            data["provider"] = provider
            if isinstance(data.get("usage"), dict):
                usage = {}
                for k, v in data["usage"].items():
                    if isinstance(v, (int, float)):
                        usage[k] = int(v)
                data["usage"] = usage
            record_success(provider)
            logger.info(f"✅ Provider {provider} success")

            return ChatCompletionResponse(**data)

    except httpx.TimeoutException:
        logger.error(f"❌ Provider {provider} timeout")
        record_failure(provider)
        raise HTTPException(status_code=504, detail=f"Provider {provider} timeout")

    except httpx.ConnectError:
        logger.error(f"❌ Cannot connect to provider {provider}")
        record_failure(provider)
        raise HTTPException(
            status_code=503, detail=f"Cannot connect to provider {provider}"
        )

    except Exception as e:
        logger.error(f"❌ Provider {provider} error: {e}")
        record_failure(provider)
        raise HTTPException(status_code=500, detail=f"Provider error: {str(e)}")
    finally:
        if provider == "vllm" and acquired_vllm:
            await vllm_limiter.release()


async def call_gemini_managed(
    url: str, request: ChatCompletionRequest
) -> ChatCompletionResponse:
    """Call Gemini with concurrency, queueing and rate limits."""

    start = time.monotonic()
    deadline = start + CLIENT_TIMEOUT_SECONDS
    attempts = 0

    while time.monotonic() < deadline:
        degraded = is_circuit_open("gemini")

        # Token bucket to avoid hammering rate limits
        wait_time = await gemini_token_bucket.wait_for_token()
        if degraded:
            wait_time = max(wait_time, GEMINI_DEGRADED_MIN_WAIT_SECONDS)
        if wait_time > 0:
            capped_wait = min(wait_time, GEMINI_QUEUE_TIMEOUT_SECONDS)
            logger.debug("⏳ Gemini token bucket wait: %.2fs", capped_wait)
            await asyncio.sleep(capped_wait)
            continue

        # Concurrency/queue control
        acquired = await gemini_limiter.acquire(
            degraded=degraded, queue_timeout=GEMINI_QUEUE_TIMEOUT_SECONDS
        )
        if not acquired:
            backoff = GEMINI_QUEUE_BACKOFF_BASE_SECONDS * (3 if degraded else 1)
            logger.warning(
                "⚠️ Gemini queue saturated (degraded=%s). Backing off %.1fs",
                degraded,
                backoff,
            )
            await asyncio.sleep(backoff)
            continue

        try:
            attempts += 1
            return await call_provider(
                "gemini",
                url,
                request,
                timeout=PROVIDER_TIMEOUT_SECONDS,
            )
        except HTTPException as exc:
            # Retry while within client timeout budget, with gentle backoff
            backoff_multiplier = 3 if degraded else 1
            # Cap retries to avoid hammering; after max retries we backoff harder
            if attempts >= GEMINI_MAX_RETRIES:
                backoff_multiplier *= 3

            backoff = GEMINI_QUEUE_BACKOFF_BASE_SECONDS * backoff_multiplier
            logger.warning(
                "⚠️ Gemini request failed (%s). Retrying after %.1fs",
                exc.status_code,
                backoff,
            )
            await asyncio.sleep(backoff)
            continue
        finally:
            await gemini_limiter.release()

    raise HTTPException(
        status_code=504,
        detail="Timed out waiting for Gemini capacity (client timeout budget exceeded)",
    )


# ============================================================================
# ENDPOINTS
# ============================================================================


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint with queue metrics."""
    async with provider_health_lock:
        cached = provider_health_cache.copy()

    providers_status = cached.get("providers", {})
    overall_status = cached.get("status", "unknown")
    timestamp = cached.get("timestamp", datetime.now().isoformat())

    # Add queue metrics to providers
    if "gemini" in providers_status:
        providers_status["gemini"]["queue_length"] = len(gemini_limiter.wait_queue)
        providers_status["gemini"]["active_requests"] = gemini_limiter.active
        providers_status["gemini"]["max_concurrency"] = gemini_limiter.normal_limit
        saturation = (gemini_limiter.active + len(gemini_limiter.wait_queue)) / (
            gemini_limiter.normal_limit + gemini_limiter.max_queue
        )
        providers_status["gemini"]["saturation"] = f"{saturation:.2%}"

    if "vllm" in providers_status:
        providers_status["vllm"]["queue_length"] = len(vllm_limiter.wait_queue)
        providers_status["vllm"]["active_requests"] = vllm_limiter.active
        providers_status["vllm"]["max_concurrency"] = vllm_limiter.normal_limit

    return HealthResponse(
        status=overall_status,
        timestamp=timestamp,
        providers=providers_status,
    )


@app.get("/models")
async def list_models() -> Dict[str, Any]:
    """List available models from all providers."""

    all_models = []

    for provider in ENABLED_PROVIDERS:
        url = PROVIDER_URLS.get(provider)
        if not url or is_circuit_open(provider):
            continue

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{url}{provider_endpoint(provider, '/models')}"
                )
                if response.status_code == 200:
                    data = response.json()
                    all_models.extend(data.get("data", []))
        except:
            pass

    return {"object": "list", "data": all_models}


@app.post("/chat/completions", response_model=ChatCompletionResponse)
@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
@app.post("/api/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completion(request: ChatCompletionRequest) -> ChatCompletionResponse:
    """Create chat completion with automatic provider selection, spillover, and fallback."""

    # Store original model for fallback purposes
    original_model = request.model

    # Select provider (may trigger spillover)
    provider, url = select_provider(request)

    # If spillover to vLLM was triggered, translate the model
    if provider == "vllm" and request.model not in MODEL_PROVIDER_MAP:
        logger.info(
            f"🔄 Translating model from {request.model} to {ONPREM_FALLBACK_MODEL} for vLLM spillover"
        )
        request = request.model_copy()
        request.model = ONPREM_FALLBACK_MODEL

    # Try primary provider
    try:
        if provider == "gemini":
            response = await call_gemini_managed(url, request)
        else:
            response = await call_provider(provider, url, request)
        
        # Log token usage to database
        try:
            usage = response.usage if hasattr(response, 'usage') and response.usage else {}
            
            prompt_tokens = usage.prompt_tokens if hasattr(usage, 'prompt_tokens') else (usage.get("prompt_tokens", 0) if isinstance(usage, dict) else 0)
            completion_tokens = usage.completion_tokens if hasattr(usage, 'completion_tokens') else (usage.get("completion_tokens", 0) if isinstance(usage, dict) else 0)
            
            model_name = response.model if hasattr(response, 'model') else request.model
            
            # Log to database only (not Prometheus)
            logger.info(f"📊 Token usage: model={model_name} | provider={provider} | prompt={prompt_tokens} | completion={completion_tokens}")
        except Exception as e:
            logger.warning(f"Failed to log token usage: {e}")
        
        return response
    except HTTPException as primary_error:
        logger.warning(
            f"⚠️ Primary provider {provider} failed: {primary_error.detail}, trying fallback..."
        )

        # COMPREHENSIVE FALLBACK STRATEGY
        # Try all available providers with appropriate model translations
        # Priority: Don't fail - always try every option

        # ⭐ Check if request requires structured outputs
        has_structured_output = bool(
            request.response_mime_type or request.response_json_schema
        )

        fallback_plan = []
        mapped = MODEL_PROVIDER_MAP.get(original_model)

        # Build comprehensive fallback plan
        if mapped:
            # Model has explicit mapping (e.g., vLLM on-prem model)
            for fp in mapped:
                if fp == provider:
                    continue  # Already failed
                # ⭐ Skip vLLM if structured outputs required
                if fp == "vllm" and has_structured_output:
                    logger.debug(
                        f"⏭️ Skipping {fp} fallback (structured outputs not supported)"
                    )
                    continue
                fallback_plan.append((fp, original_model, request))

            # If all mapped providers fail, try Gemini with default model
            if "gemini" in ENABLED_PROVIDERS and "gemini" not in mapped:
                gem_req = request.model_copy()
                gem_req.model = GEMINI_DEFAULT_MODEL
                fallback_plan.append(("gemini", GEMINI_DEFAULT_MODEL, gem_req))
        else:
            # Cloud model (Gemini request) - fallback to other providers
            for fp in FALLBACK_ORDER:
                if fp == provider:
                    continue  # Already failed

                if fp == "vllm":
                    # ⭐ NEVER fallback to vLLM for structured outputs
                    if has_structured_output:
                        logger.debug(
                            "⏭️ Skipping vLLM fallback (structured outputs require Gemini)"
                        )
                        continue
                    # Translate to on-prem model
                    vllm_req = request.model_copy()
                    vllm_req.model = ONPREM_FALLBACK_MODEL
                    fallback_plan.append((fp, ONPREM_FALLBACK_MODEL, vllm_req))
                elif fp == "gemini":
                    # Try with Gemini (keep original or use default)
                    fallback_plan.append((fp, original_model, request))
                else:
                    # Other providers (groq, etc.)
                    # ⭐ Skip non-Gemini providers if structured outputs required
                    if has_structured_output:
                        logger.debug(
                            f"⏭️ Skipping {fp} fallback (structured outputs require Gemini)"
                        )
                        continue
                    fallback_plan.append((fp, original_model, request))

        # Execute fallback plan - try every option
        for fp, model_id, req_obj in fallback_plan:
            if fp not in ENABLED_PROVIDERS:
                logger.debug(f"⏭️ Skipping {fp} (not enabled)")
                continue

            if is_circuit_open(fp):
                logger.debug(f"⏭️ Skipping {fp} (circuit breaker open)")
                continue

            if not provider_supports_model(fp, model_id):
                logger.debug(f"⏭️ Skipping {fp} (model {model_id} not supported)")
                continue

            fallback_url = PROVIDER_URLS.get(fp)
            if not fallback_url:
                logger.debug(f"⏭️ Skipping {fp} (no URL configured)")
                continue

            try:
                logger.info(f"🔄 Trying fallback provider: {fp} (model={model_id})")
                if fp == "gemini":
                    result = await call_gemini_managed(fallback_url, req_obj)
                else:
                    result = await call_provider(fp, fallback_url, req_obj)
                logger.info(f"✅ Fallback successful: {fp}")
                return result
            except Exception as fallback_error:
                logger.warning(f"⚠️ Fallback {fp} failed: {fallback_error}")
                continue

        # All providers exhausted
        logger.error("❌ All providers failed (primary + all fallbacks)")
        raise HTTPException(
            status_code=503,
            detail="All LLM providers failed. Please try again later.",
        )


# ============================================================================
# ROOT
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "LLM Gateway",
        "version": "1.0.0",
        "status": "operational",
        "enabled_providers": ENABLED_PROVIDERS,
        "fallback_order": FALLBACK_ORDER,
    }
