"""Groq LLM Service - FastAPI microservice for Groq API integration."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Any, Dict, List, Optional

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from groq import Groq
from pydantic import BaseModel, Field

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5688"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [GROQ-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Groq LLM Service",
    description="Groq API integration microservice",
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
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

# Initialize clients
groq_client = None
redis_client = None

# Available models
AVAILABLE_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
    "gemma2-9b-it",
]


# ============================================================================
# MODELS
# ============================================================================


class Message(BaseModel):
    """Chat message."""

    role: str = Field(..., description="Message role: system, user, or assistant")
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    """Chat completion request."""

    model: str = Field(default="llama-3.3-70b-versatile", description="Model to use")
    messages: List[Message] = Field(..., description="List of messages")
    temperature: float = Field(
        default=0.7, ge=0.0, le=2.0, description="Sampling temperature"
    )
    max_tokens: Optional[int] = Field(
        default=None, description="Max tokens to generate"
    )
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Nucleus sampling")
    stream: bool = Field(default=False, description="Stream response")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type for responses (ignored for Groq models)",
    )
    response_json_schema: Optional[Dict[str, Any]] = Field(
        default=None,
        description="JSON Schema for structured outputs (ignored for Groq models)",
    )


class ChatCompletionResponse(BaseModel):
    """Chat completion response."""

    id: str = Field(..., description="Completion ID")
    object: str = Field(default="chat.completion", description="Object type")
    created: int = Field(..., description="Creation timestamp")
    model: str = Field(..., description="Model used")
    choices: List[Dict[str, Any]] = Field(..., description="Completion choices")
    usage: Dict[str, int] = Field(..., description="Token usage")
    provider: str = Field(default="groq", description="Provider name")
    cached: bool = Field(default=False, description="Whether response was cached")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Service status")
    provider: str = Field(default="groq", description="Provider name")
    api_key_configured: bool = Field(..., description="Whether API key is configured")
    redis_connected: bool = Field(..., description="Whether Redis is connected")
    available_models: List[str] = Field(..., description="Available models")


# ============================================================================
# STARTUP
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup."""
    global groq_client, redis_client

    # Initialize Groq client
    if not GROQ_API_KEY:
        logger.error("❌ GROQ_API_KEY not configured!")
    else:
        try:
            groq_client = Groq(api_key=GROQ_API_KEY)
            logger.info("✅ Groq client initialized")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Groq client: {e}")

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
    return f"groq:chat:{cache_hash}"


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
        status="healthy" if GROQ_API_KEY and groq_client else "degraded",
        provider="groq",
        api_key_configured=bool(GROQ_API_KEY),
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
                "owned_by": "groq",
                "provider": "groq",
            }
            for model in AVAILABLE_MODELS
        ],
    }


@app.post("/chat/completions", response_model=ChatCompletionResponse)
@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completion(request: ChatCompletionRequest) -> ChatCompletionResponse:
    """Create chat completion."""

    # Validate
    if not groq_client:
        raise HTTPException(
            status_code=503,
            detail="Groq service not available (API key not configured)",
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

    # Call Groq API
    try:
        logger.info(
            f"🚀 Groq API call: model={request.model}, messages={len(request.messages)}"
        )

        # Convert messages to dict format
        messages_dict = [
            {"role": m.role, "content": m.content} for m in request.messages
        ]

        # Call Groq
        completion = groq_client.chat.completions.create(
            model=request.model,
            messages=messages_dict,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
        )

        # Format response
        response_dict = {
            "id": completion.id,
            "object": "chat.completion",
            "created": completion.created,
            "model": completion.model,
            "choices": [
                {
                    "index": choice.index,
                    "message": {
                        "role": choice.message.role,
                        "content": choice.message.content,
                    },
                    "finish_reason": choice.finish_reason,
                }
                for choice in completion.choices
            ],
            "usage": {
                "prompt_tokens": completion.usage.prompt_tokens,
                "completion_tokens": completion.usage.completion_tokens,
                "total_tokens": completion.usage.total_tokens,
            },
            "provider": "groq",
            "cached": False,
        }

        # Cache response
        set_cached_response(cache_key, response_dict)

        logger.info(
            f"✅ Groq API success: tokens={response_dict['usage']['total_tokens']}"
        )

        return ChatCompletionResponse(**response_dict)

    except Exception as e:
        logger.error(f"❌ Groq API error: {e}")
        raise HTTPException(status_code=500, detail=f"Groq API error: {str(e)}")


# ============================================================================
# ROOT
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Groq LLM Service",
        "version": "1.0.0",
        "provider": "groq",
        "status": "operational" if groq_client else "degraded",
    }
