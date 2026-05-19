"""Anthropic LLM Service - FastAPI microservice for Anthropic Claude API integration."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

import redis
from anthropic import Anthropic
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5689"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [ANTHROPIC-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Anthropic LLM Service",
    description="Anthropic Claude API integration microservice",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/3")
ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

# Initialize clients
anthropic_client = None
redis_client = None

# Available models - Claude 4.5 and other Claude models
AVAILABLE_MODELS = [
    "claude-sonnet-4-20250514",     # Claude Sonnet 4 (latest)
    "claude-3-5-sonnet-20241022",  # Claude 3.5 Sonnet (latest)
    "claude-3-5-sonnet-20240620",  # Claude 3.5 Sonnet (stable)
    "claude-3-opus-20240229",      # Claude 3 Opus
    "claude-3-sonnet-20240229",     # Claude 3 Sonnet
    "claude-3-haiku-20240307",      # Claude 3 Haiku
    "claude-2.1",                    # Claude 2.1
    "claude-2.0",                    # Claude 2.0
    "claude-instant-1.2",            # Claude Instant 1.2
]

# Default model for Claude 4.5 (using latest Sonnet 4 as it's the most advanced)
DEFAULT_MODEL = "claude-sonnet-4-20250514"


# ============================================================================
# MODELS
# ============================================================================


class Message(BaseModel):
    """Chat message."""

    role: str = Field(
        ...,
        description="Message role: system, user, or assistant",
    )
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    """Chat completion request."""

    model: str = Field(
        default=DEFAULT_MODEL, description="Model to use"
    )
    messages: List[Message] = Field(..., description="List of messages")
    temperature: float = Field(
        default=0.7, ge=0.0, le=1.0, description="Sampling temperature"
    )
    max_tokens: Optional[int] = Field(
        default=None, description="Max tokens to generate"
    )
    top_p: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Nucleus sampling"
    )
    stream: bool = Field(default=False, description="Stream response")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type for responses (ignored for Anthropic models)",
    )
    response_json_schema: Optional[Dict[str, Any]] = Field(
        default=None,
        description="JSON Schema for structured outputs (ignored for Anthropic models)",
    )


class ChatCompletionResponse(BaseModel):
    """Chat completion response."""

    id: str = Field(..., description="Completion ID")
    object: str = Field(default="chat.completion", description="Object type")
    created: int = Field(..., description="Creation timestamp")
    model: str = Field(..., description="Model used")
    choices: List[Dict[str, Any]] = Field(..., description="Completion choices")
    usage: Dict[str, int] = Field(..., description="Token usage")
    provider: str = Field(default="anthropic", description="Provider name")
    cached: bool = Field(default=False, description="Whether response was cached")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Service status")
    provider: str = Field(default="anthropic", description="Provider name")
    api_key_configured: bool = Field(..., description="Whether API key is configured")
    redis_connected: bool = Field(..., description="Whether Redis is connected")
    available_models: List[str] = Field(..., description="Available models")


# ============================================================================
# STARTUP
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup."""
    global anthropic_client, redis_client

    # Initialize Anthropic client
    if not ANTHROPIC_API_KEY:
        logger.error("❌ ANTHROPIC_API_KEY not configured!")
    else:
        try:
            anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)
            logger.info("✅ Anthropic client initialized")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Anthropic client: {e}")

    # Initialize Redis client
    if ENABLE_CACHE:
        try:
            redis_client = redis.from_url(REDIS_URL, decode_responses=True)
            redis_client.ping()
            logger.info("✅ Redis client connected")
        except Exception as e:
            logger.warning(f"⚠️ Redis connection failed (cache disabled): {e}")
            redis_client = None


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def generate_cache_key(request: ChatCompletionRequest) -> str:
    """Generate cache key from request."""
    # Create a deterministic hash from the request
    cache_data = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
        "top_p": request.top_p,
        "response_mime_type": request.response_mime_type,
        "response_json_schema": request.response_json_schema,
    }
    cache_str = json.dumps(cache_data, sort_keys=True)
    cache_hash = hashlib.sha256(cache_str.encode()).hexdigest()[:16]
    return f"anthropic:chat:{cache_hash}"


def get_cached_response(cache_key: str) -> Optional[Dict[str, Any]]:
    """Get cached response if available."""
    if not ENABLE_CACHE or not redis_client:
        return None

    try:
        cached = redis_client.get(cache_key)
        if cached:
            logger.info(f"✅ Cache HIT: {cache_key}")
            return json.loads(cached)
        logger.debug(f"Cache MISS: {cache_key}")
    except Exception as e:
        logger.warning(f"Cache read error: {e}")

    return None


def set_cached_response(cache_key: str, response: Dict[str, Any]) -> None:
    """Cache response."""
    if not ENABLE_CACHE or not redis_client:
        return

    try:
        redis_client.setex(cache_key, CACHE_TTL_SECONDS, json.dumps(response))
        logger.debug(f"✅ Cached response: {cache_key}")
    except Exception as e:
        logger.warning(f"Cache write error: {e}")


def convert_messages_for_anthropic(messages: List[Message]) -> List[Dict[str, Any]]:
    """Convert OpenAI-style messages to Anthropic format."""
    anthropic_messages = []
    system_message = None

    for msg in messages:
        if msg.role == "system":
            system_message = msg.content
        elif msg.role in ["user", "assistant"]:
            anthropic_messages.append({
                "role": msg.role,
                "content": msg.content
            })
        else:
            # Convert other roles to user
            anthropic_messages.append({
                "role": "user",
                "content": msg.content
            })

    return anthropic_messages, system_message


# ============================================================================
# ENDPOINTS
# ============================================================================


@app.get("/health", response_model=HealthResponse)
@app.get("/health/", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    redis_ok = False
    if ENABLE_CACHE and redis_client:
        try:
            redis_client.ping()
            redis_ok = True
        except:
            pass

    return HealthResponse(
        status="healthy" if ANTHROPIC_API_KEY and anthropic_client else "degraded",
        provider="anthropic",
        api_key_configured=bool(ANTHROPIC_API_KEY),
        redis_connected=redis_ok,
        available_models=AVAILABLE_MODELS,
    )


@app.get("/models")
async def list_models() -> Dict[str, Any]:
    """List available models."""
    return {
        "object": "list",
        "data": [
            {
                "id": model,
                "object": "model",
                "created": 0,
                "owned_by": "anthropic",
                "provider": "anthropic",
            }
            for model in AVAILABLE_MODELS
        ],
    }


@app.post("/chat/completions", response_model=ChatCompletionResponse)
@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completion(request: ChatCompletionRequest) -> ChatCompletionResponse:
    """Create chat completion."""

    # Validate
    if not anthropic_client:
        raise HTTPException(
            status_code=503,
            detail="Anthropic service not available (API key not configured)",
        )

    if request.model not in AVAILABLE_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Model {request.model} not available. Choose from: {AVAILABLE_MODELS}",
        )

    if request.stream:
        raise HTTPException(status_code=400, detail="Streaming not supported yet")

    # Check cache
    cache_key = generate_cache_key(request)
    cached_response = get_cached_response(cache_key)
    if cached_response:
        cached_response["cached"] = True
        return ChatCompletionResponse(**cached_response)

    # Call Anthropic API
    try:
        logger.info(
            f"🚀 Anthropic API call: model={request.model}, messages={len(request.messages)}"
        )

        # Convert messages to Anthropic format
        anthropic_messages, system_message = convert_messages_for_anthropic(request.messages)

        # Prepare API call parameters
        api_params = {
            "model": request.model,
            "messages": anthropic_messages,
            "temperature": request.temperature,
            "top_p": request.top_p,
        }

        # Add system message if present
        if system_message:
            api_params["system"] = system_message

        # Add max_tokens if specified (required by Anthropic API)
        if request.max_tokens:
            api_params["max_tokens"] = request.max_tokens
        else:
            # Default to 4096 tokens if not specified
            api_params["max_tokens"] = 4096

        # Call Anthropic API
        completion = anthropic_client.messages.create(**api_params)

        # Format response to OpenAI-compatible format
        response_dict = {
            "id": completion.id,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": completion.model,
            "choices": [
                {
                    "index": idx,
                    "message": {
                        "role": "assistant",
                        "content": block.text if hasattr(block, "text") else str(block),
                    },
                    "finish_reason": block.type if hasattr(block, "type") else "stop",
                }
                for idx, block in enumerate(completion.content)
            ],
            "usage": {
                "prompt_tokens": completion.usage.input_tokens,
                "completion_tokens": completion.usage.output_tokens,
                "total_tokens": completion.usage.input_tokens + completion.usage.output_tokens,
            },
            "provider": "anthropic",
            "cached": False,
        }

        # Cache response
        set_cached_response(cache_key, response_dict)

        logger.info(
            f"✅ Anthropic API success: tokens={response_dict['usage']['total_tokens']}"
        )

        return ChatCompletionResponse(**response_dict)

    except Exception as e:
        logger.error(f"❌ Anthropic API error: {e}")
        raise HTTPException(status_code=500, detail=f"Anthropic API error: {str(e)}")


# ============================================================================
# ROOT
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Anthropic LLM Service",
        "version": "1.0.0",
        "provider": "anthropic",
        "status": "operational" if anthropic_client else "degraded",
    }

