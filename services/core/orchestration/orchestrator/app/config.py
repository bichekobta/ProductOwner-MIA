"""Orchestrator configuration - Extracted from main.py without changing logic."""

from __future__ import annotations

import os
from typing import List


class Settings:
    """
    Orchestrator settings from environment variables.

    This maintains EXACT same behavior as original main.py.
    NO functionality changes - just reorganization.
    """

    # Service URLs - same defaults as original
    VECTOR_SERVICE_URL: str = os.getenv(
        "VECTOR_SERVICE_URL", "http://vector-service:8205"
    )
    STORAGE_SERVICE_URL: str = os.getenv(
        "STORAGE_SERVICE_URL", "http://storage-service:8206"
    )
    MCP_HUB_URL: str = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
    LLM_GATEWAY_URL: str = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8080")

    # Configuration - same defaults as original
    CONFIG_ROOT: str = os.getenv("CONFIG_ROOT", "/app/config")
    DEFAULT_CONFIG_FILE: str = os.getenv("DEFAULT_CONFIG_FILE", "agents.json")

    # System - same defaults as original
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    @staticmethod
    def get_cors_origins() -> List[str]:
        """
        Get CORS origins from environment.

        Maintains EXACT same logic as ConfigManager.get_cors_origins()
        from original main.py lines 57-61.
        """
        origins_str = os.getenv("CORS_ORIGINS", "*")
        if origins_str == "*":
            return ["*"]
        return [origin.strip() for origin in origins_str.split(",")]


# Global settings instance - mimics original pattern
settings = Settings()
