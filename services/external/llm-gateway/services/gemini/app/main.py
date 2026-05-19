"""Gemini LLM Service - FastAPI microservice for Google Gemini API integration."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

import google.generativeai as genai
import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Debug mode disabled - debugpy removed for performance

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Gemini LLM Service",
    description="Google Gemini API integration microservice",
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
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_ENDPOINT = os.getenv("GEMINI_API_ENDPOINT")
GEMINI_API_VERSION = os.getenv("GEMINI_API_VERSION")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/2")
ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

# Initialize clients
gemini_models = {}
redis_client = None

# Output token handling
# Updated for Gemini 2.5 models which support up to 65,536 output tokens
MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "65536"))
MIN_OUTPUT_TOKENS = int(os.getenv("GEMINI_MIN_OUTPUT_TOKENS", "2048"))
# Increased default to 32K to avoid MAX_TOKENS errors in structured outputs
DEFAULT_OUTPUT_TOKENS = int(os.getenv("GEMINI_DEFAULT_OUTPUT_TOKENS", "32768"))
MAX_TOKENS_RETRY_ATTEMPTS = int(os.getenv("GEMINI_MAX_TOKENS_RETRY_ATTEMPTS", "1"))

if MIN_OUTPUT_TOKENS > MAX_OUTPUT_TOKENS:
    MIN_OUTPUT_TOKENS = MAX_OUTPUT_TOKENS
if DEFAULT_OUTPUT_TOKENS < MIN_OUTPUT_TOKENS:
    DEFAULT_OUTPUT_TOKENS = MIN_OUTPUT_TOKENS
if DEFAULT_OUTPUT_TOKENS > MAX_OUTPUT_TOKENS:
    DEFAULT_OUTPUT_TOKENS = MAX_OUTPUT_TOKENS

# Available models - Updated with Gemini 2.5 series (June 2025)
AVAILABLE_MODELS = [
    # Gemini 2.5 Series - Most Advanced Models
    "gemini-2.5-pro",  # State-of-the-art thinking model, 1M input / 65K output
    "gemini-2.5-flash",  # Best price-performance, 1M input / 65K output
    "gemini-2.5-flash-preview-09-2025",  # Preview version with latest features
    "gemini-2.5-flash-image",  # Flash with image generation support
    "gemini-2.5-flash-image-preview",  # Preview image generation
    "gemini-2.5-flash-lite",  # Ultra fast, optimized for high throughput
    "gemini-2.5-flash-lite-preview-09-2025",  # Preview lite version
    # Gemini 2.5 Specialized Models
    "gemini-2.5-pro-preview-tts",  # Text-to-speech model
    "gemini-2.5-flash-preview-tts",  # Flash TTS model
    "gemini-2.5-flash-native-audio-preview-09-2025",  # Live audio model
    # Gemini 2.0 Series - Second Generation
    "gemini-2.0-flash",  # Second gen workhorse, 1M input / 8K output
    "gemini-2.0-flash-001",  # Stable version
    "gemini-2.0-flash-exp",  # Experimental version
    "gemini-2.0-flash-preview-image-generation",  # Image generation
    "gemini-2.0-flash-live-001",  # Live API model (deprecated Dec 2025)
    # Gemini 1.5 Series - Legacy (kept for compatibility)
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
]


# ============================================================================
# MODELS
# ============================================================================


class Message(BaseModel):
    """Chat message."""

    role: str = Field(
        ...,
        description="Message role: user or assistant (system merged into first user)",
    )
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    """Chat completion request."""

    model: str = Field(default="gemini-2.5-flash", description="Model to use")
    messages: List[Message] = Field(..., description="List of messages")
    temperature: float = Field(
        default=0.7, ge=0.0, le=2.0, description="Sampling temperature"
    )
    max_tokens: Optional[int] = Field(
        default=None, description="Max tokens to generate"
    )
    top_p: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="Nucleus sampling"
    )
    stream: bool = Field(default=False, description="Stream response")
    response_mime_type: Optional[str] = Field(
        default=None,
        description="Preferred MIME type for responses (e.g., application/json)",
    )
    response_json_schema: Optional[Dict[str, Any]] = Field(
        default=None,
        description="JSON Schema describing the desired structured output",
    )


class ChatCompletionResponse(BaseModel):
    """Chat completion response."""

    id: str = Field(..., description="Completion ID")
    object: str = Field(default="chat.completion", description="Object type")
    created: int = Field(..., description="Creation timestamp")
    model: str = Field(..., description="Model used")
    choices: List[Dict[str, Any]] = Field(..., description="Completion choices")
    usage: Dict[str, int] = Field(..., description="Token usage")
    provider: str = Field(default="gemini", description="Provider name")
    cached: bool = Field(default=False, description="Whether response was cached")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Service status")
    provider: str = Field(default="gemini", description="Provider name")
    api_key_configured: bool = Field(..., description="Whether API key is configured")
    redis_connected: bool = Field(..., description="Whether Redis is connected")
    available_models: List[str] = Field(..., description="Available models")


# ============================================================================
# STARTUP
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup."""
    global gemini_models, redis_client

    # Initialize Gemini
    if not GEMINI_API_KEY:
        logger.error("❌ GEMINI_API_KEY not configured!")
    else:
        try:
            configure_kwargs = {"api_key": GEMINI_API_KEY}
            if GEMINI_API_ENDPOINT:
                configure_kwargs["client_options"] = {
                    "api_endpoint": GEMINI_API_ENDPOINT
                }
            if GEMINI_API_VERSION:
                configure_kwargs["api_version"] = GEMINI_API_VERSION

            genai.configure(**configure_kwargs)
            logger.info("✅ Gemini client initialized")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Gemini client: {e}")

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


def get_gemini_model(model_name: str):
    """Get or create Gemini model instance with structured-output support."""
    key = model_name
    if key not in gemini_models:
        model_id = (
            model_name if model_name.startswith("models/") else f"models/{model_name}"
        )
        gemini_models[key] = genai.GenerativeModel(
            model_id,
            system_instruction=(
                "Responde únicamente con JSON válido cuando se proporcione un schema."
            ),
        )
    return gemini_models[key]


def convert_messages_to_gemini(
    messages: List[Message],
) -> tuple[Optional[str], List[Dict[str, str]], str]:
    """Convert OpenAI-style messages to Gemini format.

    Gemini expects:
    - System instructions separate (optional)
    - History as list of {"role": "user"|"model", "parts": [text]}
    """
    system_instruction = None
    history = []

    for msg in messages[:-1]:  # All except last
        if msg.role == "system":
            # Gemini doesn't have system role, prepend to first user message
            system_instruction = msg.content
        elif msg.role == "user":
            history.append({"role": "user", "parts": [msg.content]})
        elif msg.role == "assistant":
            history.append({"role": "model", "parts": [msg.content]})

    # Last message should be user message for Gemini
    last_msg = messages[-1]
    if last_msg.role == "system":
        # If last is system, treat as user message
        last_content = last_msg.content
    elif last_msg.role == "user":
        last_content = last_msg.content
    else:
        # If last is assistant, we need to add a dummy user message
        history.append({"role": "model", "parts": [last_msg.content]})
        last_content = "Continue"

    return system_instruction, history, last_content


def generate_cache_key(request: ChatCompletionRequest) -> str:
    """Generate cache key from request."""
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
    return f"gemini:chat:{cache_hash}"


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


def _resolve_max_output_tokens(requested: Optional[int]) -> int:
    """Resolve the max tokens to request from Gemini."""
    if requested and requested > 0:
        value = max(requested, MIN_OUTPUT_TOKENS)
    else:
        value = DEFAULT_OUTPUT_TOKENS
    return min(value, MAX_OUTPUT_TOKENS)


def _sanitize_json_schema_for_gemini(schema: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Sanitize JSON Schema to be compatible with Gemini's protos.Schema format.

    The Google AI Python SDK's protos.Schema doesn't support all JSON Schema fields
    and requires type values to be uppercase. This function:
    1. Removes unsupported fields like 'additionalProperties'
    2. Converts type values to uppercase (e.g., 'object' -> 'OBJECT')
    """
    if not schema:
        return None

    def sanitize_object(obj: Any) -> Any:
        if not isinstance(obj, dict):
            return obj

        # Fields that Gemini's protos.Schema doesn't support
        unsupported_fields = {
            'additionalProperties',  # Not supported despite REST API docs
            '$schema',
            '$id',
            '$ref',
            'definitions',
            'allOf',
            'anyOf',
            'oneOf',
            'not',
            'if',
            'then',
            'else',
            'const',
            'contains',
            'patternProperties',
            'dependencies',
            'propertyNames',
            'minProperties',
            'maxProperties',
        }

        # Type mapping from JSON Schema to Gemini protos
        type_mapping = {
            'object': 'OBJECT',
            'array': 'ARRAY',
            'string': 'STRING',
            'number': 'NUMBER',
            'integer': 'INTEGER',
            'boolean': 'BOOLEAN',
            'null': 'NULL',
        }

        # Create a new dict without unsupported fields
        result = {}
        for key, value in obj.items():
            if key in unsupported_fields:
                continue

            # Convert type to uppercase
            if key == 'type' and isinstance(value, str):
                result[key] = type_mapping.get(value.lower(), value.upper())
            # Recursively sanitize nested objects
            elif isinstance(value, dict):
                result[key] = sanitize_object(value)
            elif isinstance(value, list):
                result[key] = [sanitize_object(item) for item in value]
            else:
                result[key] = value

        return result

    return sanitize_object(schema)


def _extract_text_and_finish(response) -> tuple[str, Optional[Any]]:
    """Extract text content and finish reason from Gemini response."""
    text_segments: List[str] = []
    finish_reason = None

    candidates = getattr(response, "candidates", None) or []
    if candidates:
        candidate = candidates[0]
        finish_reason = getattr(candidate, "finish_reason", None)
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) if content else None

        if parts:
            for part in parts:
                part_text = getattr(part, "text", None)
                if not part_text and isinstance(part, dict):
                    part_text = part.get("text")
                if part_text:
                    text_segments.append(str(part_text))
        else:
            candidate_text = getattr(candidate, "text", None)
            if candidate_text:
                text_segments.append(str(candidate_text))

    text = "\n".join(segment.strip() for segment in text_segments if segment).strip()

    if not text:
        # Attempt to use the convenience accessor if it works
        try:
            text = response.text.strip()
        except Exception:
            pass

    return text, finish_reason


def _generate_gemini_response(
    model,
    history: List[Dict[str, Any]],
    last_content: str,
    generation_config: Dict[str, Any],
    response_mime_type: Optional[str],
    response_schema: Optional[Dict[str, Any]],
):
    """Call Gemini using generate_content to support structured outputs."""
    contents = list(history or [])
    contents.append({"role": "user", "parts": [last_content]})

    # Build the config dict for structured outputs
    config_dict: Dict[str, Any] = {}

    # Add generation config parameters
    if generation_config:
        config_dict.update(generation_config)

    # Add structured output parameters
    if response_mime_type:
        config_dict["response_mime_type"] = response_mime_type
    if response_schema:
        # Sanitize the schema to be compatible with protos.Schema
        sanitized_schema = _sanitize_json_schema_for_gemini(response_schema)
        if sanitized_schema:
            config_dict["response_schema"] = sanitized_schema

    kwargs: Dict[str, Any] = {
        "contents": contents,
    }

    # Pass config if we have structured output parameters
    if response_mime_type or response_schema:
        kwargs["generation_config"] = config_dict
    else:
        kwargs["generation_config"] = generation_config

    return model.generate_content(**kwargs)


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
        status="healthy" if GEMINI_API_KEY else "degraded",
        provider="gemini",
        api_key_configured=bool(GEMINI_API_KEY),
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
                "owned_by": "google",
                "provider": "gemini",
            }
            for model in AVAILABLE_MODELS
        ],
    }


@app.post("/chat/completions", response_model=ChatCompletionResponse)
@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completion(request: ChatCompletionRequest) -> ChatCompletionResponse:
    """Create chat completion."""

    # Validate
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Gemini service not available (API key not configured)",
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

    # Call Gemini API
    try:
        logger.info(
            f"🚀 Gemini API call: model={request.model}, messages={len(request.messages)}"
        )

        # Get model
        model = get_gemini_model(request.model)

        # Convert messages
        system_instruction, history, last_content = convert_messages_to_gemini(
            request.messages
        )

        # Configure generation
        generation_config = {
            "temperature": request.temperature,
        }
        resolved_max_tokens = _resolve_max_output_tokens(request.max_tokens)
        generation_config["max_output_tokens"] = resolved_max_tokens
        if request.top_p:
            generation_config["top_p"] = request.top_p

        # Generate response with retry protection for MAX_TOKENS edge cases
        _response = _generate_gemini_response(
            model,
            history,
            last_content,
            generation_config,
            request.response_mime_type,
            request.response_json_schema,
        )
        completion_text, finish_reason = _extract_text_and_finish(_response)

        if not completion_text:
            finish_name = (
                getattr(finish_reason, "name", "UNKNOWN")
                if finish_reason
                else "UNKNOWN"
            )
            raise HTTPException(
                status_code=502,
                detail=(
                    f"Gemini returned no content (finish_reason={finish_name}). "
                    "Try increasing max_tokens or simplifying the request."
                ),
            )

        # Estimate tokens (Gemini doesn't provide exact counts like OpenAI)
        prompt_tokens = sum(len(m.content.split()) for m in request.messages)
        completion_tokens = len(completion_text.split())

        finish_reason_name = (
            getattr(finish_reason, "name", "").lower() if finish_reason else "stop"
        )
        if finish_reason_name == "max_tokens":
            finish_reason_value = "length"
        elif finish_reason_name == "stop":
            finish_reason_value = "stop"
        else:
            finish_reason_value = finish_reason_name or "stop"

        # Format response
        response_dict = {
            "id": f"gemini-{int(time.time())}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": request.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": completion_text,
                    },
                    "finish_reason": finish_reason_value,
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
            "provider": "gemini",
            "cached": False,
        }

        # Cache response
        set_cached_response(cache_key, response_dict)

        logger.info(
            f"✅ Gemini API success: tokens~{response_dict['usage']['total_tokens']}"
        )

        return ChatCompletionResponse(**response_dict)

    except Exception as e:
        logger.error(f"❌ Gemini API error: {e}")
        raise HTTPException(status_code=500, detail=f"Gemini API error: {str(e)}")


# ============================================================================
# ROOT
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Gemini LLM Service",
        "version": "1.0.0",
        "provider": "gemini",
        "status": "operational" if GEMINI_API_KEY else "degraded",
    }
