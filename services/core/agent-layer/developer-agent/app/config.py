"""Developer agent configuration module.

Centralizes all environment variables and configuration constants.
Based on owner-agent pattern for consistency across microservices.
"""

import os
from typing import Optional



EMBEDDINGS_SERVICE_URL: str = os.getenv(
    "EMBEDDINGS_SERVICE_URL",
    "http://embeddings-service:8000"
)

QDRANT_URL: str = os.getenv(
    "QDRANT_URL",
    "http://qdrant:6333"
)

MINIO_ENDPOINT: str = os.getenv(
    "MINIO_ENDPOINT",
    "http://minio:9000"
)

MINIO_ACCESS_KEY: str = os.getenv("MINIO_ACCESS_KEY", "")
MINIO_SECRET_KEY: str = os.getenv("MINIO_SECRET_KEY", "")
MINIO_BUCKET_PREFIX: str = os.getenv("MINIO_BUCKET_PREFIX", "proj-")

LLM_GATEWAY_URL: str = os.getenv(
    "LLM_GATEWAY_URL",
    "http://llm-gateway:8000"
)

MCP_HUB_URL: str = os.getenv(
    "MCP_HUB_URL",
    "http://mcp-hub:8001"
)

REST_API_URL: str = os.getenv(
    "REST_API_URL",
    "http://rest-api:8000"
)

EVENT_SINK_URL: str = os.getenv(
    "EVENT_SINK_URL",
    f"{REST_API_URL}/internal/events"
)



WORKSPACE_DIR: str = os.getenv("WORKSPACE_DIR", "/workspace")



def _env_bool(name: str, default: bool = False) -> bool:
    """Parse boolean environment variable."""
    val = os.getenv(name)
    if val is None:
        return default
    return val.lower() == "true"


FEATURE_JIRA: bool = _env_bool("FEATURE_JIRA", False)
FEATURE_DOCS: bool = _env_bool("FEATURE_DOCS", False)
FEATURE_BITBUCKET: bool = _env_bool("FEATURE_BITBUCKET", False)
FEATURE_GITHUB: bool = _env_bool("FEATURE_GITHUB", False)



EMBEDDING_MODEL: str = os.getenv(
    "EMBEDDING_MODEL",
    "text-embedding-3-small"
)

QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "codebase_chunks")
QDRANT_VECTOR_NAME: str = os.getenv("QDRANT_VECTOR_NAME", "content")
QDRANT_TOP_K: int = int(os.getenv("QDRANT_TOP_K", "25"))
QDRANT_API_KEY: Optional[str] = os.getenv("QDRANT_API_KEY")

COMPOSER_MODEL: str = os.getenv("COMPOSER_MODEL", "deepseek-chat")
COMPOSER_TEMPERATURE: float = float(os.getenv("COMPOSER_TEMPERATURE", "0.3"))
COMPOSER_MAX_TOKENS: int = int(os.getenv("COMPOSER_MAX_TOKENS", "8000"))

VALIDATOR_MODEL: str = os.getenv("VALIDATOR_MODEL", "deepseek-chat")
VALIDATOR_TEMPERATURE: float = float(os.getenv("VALIDATOR_TEMPERATURE", "0.1"))
VALIDATOR_MAX_TOKENS: int = int(os.getenv("VALIDATOR_MAX_TOKENS", "2000"))

RECOVERY_MODEL: str = os.getenv("RECOVERY_MODEL", "deepseek-coder")
RECOVERY_TEMPERATURE: float = float(os.getenv("RECOVERY_TEMPERATURE", "0.2"))
RECOVERY_MAX_TOKENS: int = int(os.getenv("RECOVERY_MAX_TOKENS", "4000"))

LLM_MAX_RETRIES: int = int(os.getenv("LLM_MAX_RETRIES", "3"))
LLM_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT", "300"))



CODEX_SANDBOX: str = os.getenv("CODEX_SANDBOX", "danger-full-access")
CODEX_APPROVAL_POLICY: str = os.getenv("CODEX_APPROVAL_POLICY", "never")
CODEX_MODEL: Optional[str] = os.getenv("CODEX_MODEL")
CODEX_EXEC_TIMEOUT: int = int(os.getenv("CODEX_EXEC_TIMEOUT", "300"))



MAX_QDRANT_CHUNKS: int = int(os.getenv("MAX_QDRANT_CHUNKS", "25"))
MAX_JIRA_TASKS: int = int(os.getenv("MAX_JIRA_TASKS", "200"))
MAX_CONFLUENCE_DOCS: int = int(os.getenv("MAX_CONFLUENCE_DOCS", "100"))
MAX_MINIO_ARTIFACTS_PER_AGENT: int = int(os.getenv("MAX_MINIO_ARTIFACTS_PER_AGENT", "15"))
MAX_MINIO_FILE_SIZE_KB: int = int(os.getenv("MAX_MINIO_FILE_SIZE_KB", "100"))



VALIDATION_COMPLETENESS_THRESHOLD: float = float(
    os.getenv("VALIDATION_COMPLETENESS_THRESHOLD", "0.85")
)
MAX_RECOVERY_ATTEMPTS: int = int(os.getenv("MAX_RECOVERY_ATTEMPTS", "3"))



EMAIL_SENDER: str = os.getenv("EMAIL_SENDER", "noreply@ia-factory.com")
SMTP_HOST: Optional[str] = os.getenv("SMTP_HOST")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: Optional[str] = os.getenv("SMTP_USER")
SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")



ENABLE_DEBUGPY: bool = _env_bool("ENABLE_DEBUGPY", False)
DEBUGPY_PORT: int = int(os.getenv("DEBUGPY_PORT", "5683"))

AUTH_ENABLED: bool = True



AGENT_NAME: str = "Developer"

TOKEN_COSTS = {
    "deepseek-chat": {
        "input": 0.0014,
        "output": 0.0042,
    },
    "deepseek-coder": {
        "input": 0.0014,
        "output": 0.0042,
    },
    "gpt-4o-mini": {
        "input": 0.00015,
        "output": 0.0006,
    },
}



LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
