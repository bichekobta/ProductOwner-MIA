"""DeepSeek LLM Service - FastAPI microservice for DeepSeek API integration."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Any, Dict, List, Optional

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5692"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [DEEPSEEK-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="DeepSeek LLM Service",
    description="DeepSeek API integration microservice",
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
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_TIMEOUT_SECONDS = float(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "180"))  # 3 minutes for large code generation
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/3")
ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

# Initialize clients
deepseek_client = None
redis_client = None

# Available models - DeepSeek V3 and specialized models
AVAILABLE_MODELS = [
    "deepseek-chat",  # DeepSeek V3 - Main conversational model
    "deepseek-coder",  # DeepSeek Coder V2 - Optimized for code generation
    "deepseek-reasoner",  # DeepSeek R1 - Advanced reasoning model
]

# Default model configurations
DEFAULT_MAX_TOKENS = 8192
DEFAULT_TEMPERATURE = 0.7


# ============================================================================
# MODELS
# ============================================================================


class Message(BaseModel):
    """Chat message."""

    role: str = Field(..., description="Message role: system, user, or assistant")
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    """Chat completion request."""

    model: str = Field(default="deepseek-chat", description="Model to use")
    messages: List[Message] = Field(..., description="List of messages")
    temperature: float = Field(
        default=0.7, ge=0.0, le=2.0, description="Sampling temperature"
    )
    max_completion_tokens: Optional[int] = Field(
        default=None, description="Max completion tokens to generate"
    )
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Nucleus sampling")
    stream: bool = Field(default=False, description="Stream response")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type for responses (application/json for JSON)",
    )
    response_json_schema: Optional[Dict[str, Any]] = Field(
        default=None,
        description="JSON Schema for structured outputs",
    )


class ChatCompletionResponse(BaseModel):
    """Chat completion response."""

    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int]


class ModelInfo(BaseModel):
    """Model information."""

    id: str
    object: str = "model"
    created: int = 0
    owned_by: str = "deepseek"
    description: str = ""


class ModelsResponse(BaseModel):
    """Models list response."""

    object: str = "list"
    data: List[ModelInfo]


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    version: str
    redis_connected: bool
    deepseek_configured: bool


# ============================================================================
# INITIALIZATION
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup."""
    global deepseek_client, redis_client

    logger.info("🚀 Starting DeepSeek LLM Service...")

    # Initialize DeepSeek client
    if not DEEPSEEK_API_KEY:
        logger.warning("⚠️  DEEPSEEK_API_KEY not set")
    else:
        try:
            deepseek_client = OpenAI(
                api_key=DEEPSEEK_API_KEY,
                base_url=DEEPSEEK_BASE_URL,
                timeout=DEEPSEEK_TIMEOUT_SECONDS,  # Timeout for API calls
            )
            logger.info(f"✅ DeepSeek client initialized (timeout={DEEPSEEK_TIMEOUT_SECONDS}s)")
        except Exception as e:
            logger.error(f"❌ Failed to initialize DeepSeek client: {e}")

    # Initialize Redis client for caching
    if ENABLE_CACHE:
        try:
            redis_client = redis.from_url(REDIS_URL, decode_responses=True)
            redis_client.ping()
            logger.info("✅ Redis client initialized")
        except Exception as e:
            logger.warning(f"⚠️  Redis not available: {e}")
            redis_client = None

    logger.info("✅ DeepSeek LLM Service started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global redis_client
    if redis_client:
        redis_client.close()
    logger.info("👋 DeepSeek LLM Service shutdown complete")


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def generate_cache_key(request: ChatCompletionRequest) -> str:
    """Generate cache key from request."""
    # Create a deterministic string from the request
    cache_data = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "temperature": request.temperature,
        "max_completion_tokens": request.max_completion_tokens,
        "top_p": request.top_p,
    }
    cache_str = json.dumps(cache_data, sort_keys=True)
    return f"deepseek:chat:{hashlib.sha256(cache_str.encode()).hexdigest()}"


def get_from_cache(cache_key: str) -> Optional[Dict[str, Any]]:
    """Get response from cache."""
    if not redis_client or not ENABLE_CACHE:
        return None

    try:
        cached = redis_client.get(cache_key)
        if cached:
            logger.info(f"✅ Cache HIT: {cache_key[:16]}...")
            return json.loads(cached)
    except Exception as e:
        logger.warning(f"⚠️  Cache read error: {e}")

    return None


def save_to_cache(cache_key: str, response: Dict[str, Any]):
    """Save response to cache."""
    if not redis_client or not ENABLE_CACHE:
        return

    try:
        redis_client.setex(
            cache_key, CACHE_TTL_SECONDS, json.dumps(response)
        )
        logger.info(f"✅ Cache SAVED: {cache_key[:16]}...")
    except Exception as e:
        logger.warning(f"⚠️  Cache write error: {e}")


# ============================================================================
# API ENDPOINTS
# ============================================================================


@app.get("/", response_model=HealthResponse)
async def root():
    """Root endpoint - service info."""
    return HealthResponse(
        status="healthy",
        service="deepseek-llm-service",
        version="1.0.0",
        redis_connected=redis_client is not None,
        deepseek_configured=deepseek_client is not None,
    )


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    redis_ok = False
    if redis_client:
        try:
            redis_client.ping()
            redis_ok = True
        except Exception:
            pass

    return HealthResponse(
        status="healthy",
        service="deepseek-llm-service",
        version="1.0.0",
        redis_connected=redis_ok,
        deepseek_configured=deepseek_client is not None,
    )


@app.get("/v1/models", response_model=ModelsResponse)
async def list_models():
    """List available models."""
    models = [
        ModelInfo(
            id="deepseek-chat",
            description="DeepSeek V3 - Advanced conversational AI model",
        ),
        ModelInfo(
            id="deepseek-coder",
            description="DeepSeek Coder V2 - Specialized code generation model",
        ),
        ModelInfo(
            id="deepseek-reasoner",
            description="DeepSeek R1 - Advanced reasoning and problem-solving model",
        ),
    ]

    return ModelsResponse(object="list", data=models)


@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(request: ChatCompletionRequest):
    """
    Generate chat completions using DeepSeek API.
    
    Supports:
    - All DeepSeek models (chat, coder, reasoner)
    - JSON structured outputs via response_json_schema
    - Streaming responses
    - Redis caching for non-streaming requests
    """
    if not deepseek_client:
        raise HTTPException(
            status_code=503,
            detail="DeepSeek API key not configured",
        )

    # Validate model
    if request.model not in AVAILABLE_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Model {request.model} not available. Available models: {AVAILABLE_MODELS}",
        )

    # Check cache for non-streaming requests
    if not request.stream:
        cache_key = generate_cache_key(request)
        cached_response = get_from_cache(cache_key)
        if cached_response:
            return ChatCompletionResponse(**cached_response)

    try:
        # Convert messages to OpenAI format
        messages = [{"role": m.role, "content": m.content} for m in request.messages]

        # Prepare API call parameters
        api_params = {
            "model": request.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_completion_tokens": request.max_completion_tokens or DEFAULT_MAX_TOKENS,
            "top_p": request.top_p,
            "stream": request.stream,
        }

        # Add JSON schema if provided (DeepSeek supports structured outputs)
        if request.response_json_schema:
            api_params["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "strict": True,
                    "schema": request.response_json_schema,
                },
            }
        elif request.response_mime_type == "application/json":
            api_params["response_format"] = {"type": "json_object"}

        # Log API call parameters for debugging
        logger.warning(
            f"🚀 [DeepSeek] API call | model={api_params['model']} | "
            f"max_completion_tokens={api_params['max_completion_tokens']} | temperature={api_params['temperature']} | "
            f"messages_count={len(api_params['messages'])} | stream={api_params['stream']}"
        )
        print("\n🔍 Payload final DeepSeek:", api_params)

        # Call DeepSeek API
        response = deepseek_client.chat.completions.create(**api_params)

        # Convert response to dict
        response_dict = {
            "id": response.id,
            "object": response.object,
            "created": response.created,
            "model": response.model,
            "choices": [
                {
                    "index": choice.index,
                    "message": {
                        "role": choice.message.role,
                        "content": choice.message.content,
                    },
                    "finish_reason": choice.finish_reason,
                }
                for choice in response.choices
            ],
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        }

        # Cache non-streaming responses
        if not request.stream:
            save_to_cache(cache_key, response_dict)

        return ChatCompletionResponse(**response_dict)

    except Exception as e:
        logger.error(f"❌ DeepSeek API error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"DeepSeek API error: {str(e)}",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
