"""Configuration settings for Owner Agent microservice."""

import os

# ============================================================================
# External Service URLs
# ============================================================================

# RAG Pipeline Services
EMBEDDINGS_SERVICE_URL = os.getenv(
    "EMBEDDINGS_SERVICE_URL", "http://embeddings-service:8210"
)
VECTOR_SERVICE_URL = os.getenv("VECTOR_SERVICE_URL", "http://vector-service:8205")
STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")

# LLM Gateway
LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")

# Integration Services
MCP_HUB_URL = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8100")

# ============================================================================
# Document Processing Configuration
# ============================================================================

CHUNK_SIZE = 500  # Characters per chunk
CHUNK_OVERLAP = 50  # Overlap between chunks

# ============================================================================
# LLM Model Configuration
# ============================================================================

# Conversation Model Settings
DEFAULT_CONVERSATION_MODEL = os.getenv("OWNER_CONVERSATION_MODEL", "deepseek-chat")
DEFAULT_CONVERSATION_TEMPERATURE = float(
    os.getenv("OWNER_CONVERSATION_TEMPERATURE", "0.5")
)
# Increased from 200 to 1500 to allow more contextual and complete responses
DEFAULT_CONVERSATION_MAX_TOKENS = int(os.getenv("OWNER_CONVERSATION_MAX_TOKENS", "1500"))
# Always force Owner Agent requests through DeepSeek unless explicitly overridden
DEFAULT_LLM_PROVIDER = os.getenv("OWNER_LLM_PROVIDER", "deepseek")

# Conversation Window Configuration
# Increased from 12 to 30 messages to maintain context in longer conversations
CONVERSATION_WINDOW_SIZE = int(os.getenv("OWNER_CONVERSATION_WINDOW_SIZE", "30"))
# Threshold for triggering conversation compression (prevent token overflow)
CONVERSATION_COMPRESSION_THRESHOLD = int(os.getenv("OWNER_CONVERSATION_COMPRESSION_THRESHOLD", "25"))

# Use same model for conversation and completion detection
CONVERSATION_MODEL = DEFAULT_CONVERSATION_MODEL

# Summary Model Settings
SUMMARY_MODEL = os.getenv("OWNER_SUMMARY_MODEL", DEFAULT_CONVERSATION_MODEL)
SUMMARY_TEMPERATURE = float(os.getenv("OWNER_SUMMARY_TEMPERATURE", "0.2"))
SUMMARY_MAX_TOKENS = int(os.getenv("OWNER_SUMMARY_MAX_TOKENS", "32000"))
SUMMARY_MAX_RETRIES = int(os.getenv("OWNER_SUMMARY_MAX_RETRIES", "2"))
SUMMARY_JSON_REMINDER = "Devuelve únicamente un objeto JSON válido sin bloques de código ni texto adicional."

# Backlog Update Model Settings
BACKLOG_UPDATE_TEMPERATURE = float(os.getenv("OWNER_BACKLOG_UPDATE_TEMPERATURE", "0.2"))
BACKLOG_UPDATE_MAX_TOKENS = int(os.getenv("OWNER_BACKLOG_UPDATE_MAX_TOKENS", "32000"))

# Backlog Default Values
DEFAULT_STORY_POINTS = int(os.getenv("OWNER_DEFAULT_STORY_POINTS", "5"))
DEFAULT_TASK_ESTIMATE_HOURS = int(os.getenv("OWNER_DEFAULT_TASK_ESTIMATE_HOURS", "4"))
DEFAULT_STORY_TITLE = os.getenv("OWNER_DEFAULT_STORY_TITLE", "Historia sin título")
DEFAULT_TASK_TITLE = os.getenv("OWNER_DEFAULT_TASK_TITLE", "Tarea técnica")
