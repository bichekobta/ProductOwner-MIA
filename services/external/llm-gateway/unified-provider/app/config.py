"""Application configuration using Pydantic settings.

This module provides centralized configuration management for the unified
LLM provider application using Pydantic Settings.
"""

import logging
import os
from typing import Literal

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings.

    All settings can be configured via environment variables.
    Settings are validated using Pydantic at startup.

    Example .env file:
        ```
        # Application
        ENVIRONMENT=production
        LOG_LEVEL=INFO
        DEBUG=false

        # Redis Cache
        REDIS_URL=redis://redis:6379/0
        ENABLE_CACHE=true
        CACHE_TTL_SECONDS=300

        # Providers
        ENABLED_PROVIDERS=groq,deepseek,gemini,anthropic
        PROVIDER_TIMEOUT_SECONDS=30.0
        PROVIDER_MAX_RETRIES=3

        # API Keys
        GROQ_API_KEY=gsk_...
        DEEPSEEK_API_KEY=sk-...
        GEMINI_API_KEY=AIza...
        ANTHROPIC_API_KEY=sk-ant-...

        # Server
        SERVER_HOST=0.0.0.0
        SERVER_PORT=8000
        WORKERS=4
        ```
    """

    # ========================================================================
    # APPLICATION SETTINGS
    # ========================================================================

    environment: Literal["development", "staging", "production"] = "development"
    """Application environment"""

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    """Logging level"""

    debug: bool = False
    """Debug mode (enables additional logging, auto-reload, etc.)"""

    # ========================================================================
    # SERVER SETTINGS
    # ========================================================================

    server_host: str = "0.0.0.0"
    """Server host address"""

    server_port: int = 8000
    """Server port"""

    workers: int = 1
    """Number of worker processes (use 4+ in production)"""

    # ========================================================================
    # REDIS CACHE SETTINGS
    # ========================================================================

    redis_url: str = "redis://redis:6379/0"
    """Redis connection URL"""

    enable_cache: bool = True
    """Enable Redis caching"""

    cache_ttl_seconds: int = 300
    """Cache time-to-live in seconds (5 minutes)"""

    # ========================================================================
    # PROVIDER SETTINGS
    # ========================================================================

    enabled_providers: str = "groq,deepseek,gemini,anthropic"
    """Comma-separated list of enabled providers"""

    provider_timeout_seconds: float = 30.0
    """Provider API request timeout"""

    provider_max_retries: int = 3
    """Maximum retry attempts for provider API calls"""

    # ========================================================================
    # API KEYS
    # ========================================================================

    groq_api_key: str = ""
    """Groq API key"""

    deepseek_api_key: str = ""
    """DeepSeek API key"""

    gemini_api_key: str = ""
    """Google Gemini API key"""

    anthropic_api_key: str = ""
    """Anthropic Claude API key"""

    # ========================================================================
    # CORS SETTINGS
    # ========================================================================

    cors_origins: str = "*"
    """CORS allowed origins (comma-separated or '*')"""

    cors_allow_credentials: bool = True
    """CORS allow credentials"""

    cors_allow_methods: str = "*"
    """CORS allowed methods"""

    cors_allow_headers: str = "*"
    """CORS allowed headers"""

    # ========================================================================
    # OBSERVABILITY
    # ========================================================================

    enable_metrics: bool = True
    """Enable Prometheus metrics endpoint"""

    metrics_port: int = 8001
    """Prometheus metrics port"""

    # ========================================================================
    # DEBUGGING
    # ========================================================================

    enable_debugpy: bool = False
    """Enable remote debugging with debugpy"""

    debugpy_port: int = 5678
    """Debugpy remote debugging port"""

    # ========================================================================
    # PYDANTIC CONFIG
    # ========================================================================

    class Config:
        """Pydantic configuration."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False  # Allow GROQ_API_KEY or groq_api_key

    # ========================================================================
    # COMPUTED PROPERTIES
    # ========================================================================

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development."""
        return self.environment == "development"

    @property
    def enabled_providers_list(self) -> list[str]:
        """Get list of enabled providers."""
        return [p.strip() for p in self.enabled_providers.split(",")]

    @property
    def cors_origins_list(self) -> list[str]:
        """Get list of CORS origins."""
        if self.cors_origins == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",")]

    # ========================================================================
    # VALIDATION
    # ========================================================================

    def validate_production_settings(self) -> None:
        """Validate settings for production environment.

        Raises:
            ValueError: If production settings are invalid
        """
        if not self.is_production:
            return

        errors = []

        # Check debug mode
        if self.debug:
            errors.append("DEBUG must be False in production")

        # Check log level
        if self.log_level == "DEBUG":
            errors.append("LOG_LEVEL should not be DEBUG in production")

        # Check API keys
        if not self.groq_api_key and "groq" in self.enabled_providers_list:
            errors.append("GROQ_API_KEY not configured")

        if not self.deepseek_api_key and "deepseek" in self.enabled_providers_list:
            errors.append("DEEPSEEK_API_KEY not configured")

        if not self.gemini_api_key and "gemini" in self.enabled_providers_list:
            errors.append("GEMINI_API_KEY not configured")

        if not self.anthropic_api_key and "anthropic" in self.enabled_providers_list:
            errors.append("ANTHROPIC_API_KEY not configured")

        # Check workers
        if self.workers < 2:
            errors.append("WORKERS should be >= 2 in production")

        if errors:
            error_msg = "Production configuration errors:\n" + "\n".join(
                f"  - {err}" for err in errors
            )
            raise ValueError(error_msg)

    def get_api_key(self, provider: str) -> str:
        """Get API key for a provider.

        Args:
            provider: Provider name (groq, deepseek, gemini, anthropic)

        Returns:
            API key string

        Raises:
            ValueError: If provider is unknown
        """
        api_key_map = {
            "groq": self.groq_api_key,
            "deepseek": self.deepseek_api_key,
            "gemini": self.gemini_api_key,
            "anthropic": self.anthropic_api_key,
        }

        if provider not in api_key_map:
            raise ValueError(
                f"Unknown provider: {provider}. "
                f"Valid providers: {list(api_key_map.keys())}"
            )

        return api_key_map[provider]

    def log_config(self) -> None:
        """Log current configuration (excluding secrets)."""
        logger.info("=" * 60)
        logger.info("Application Configuration")
        logger.info("=" * 60)
        logger.info(f"Environment: {self.environment}")
        logger.info(f"Log Level: {self.log_level}")
        logger.info(f"Debug: {self.debug}")
        logger.info(f"Server: {self.server_host}:{self.server_port}")
        logger.info(f"Workers: {self.workers}")
        logger.info(f"Redis URL: {self.redis_url}")
        logger.info(f"Cache Enabled: {self.enable_cache}")
        logger.info(f"Cache TTL: {self.cache_ttl_seconds}s")
        logger.info(f"Enabled Providers: {self.enabled_providers}")
        logger.info(f"Provider Timeout: {self.provider_timeout_seconds}s")
        logger.info(f"Provider Max Retries: {self.provider_max_retries}")

        # Log API key status (not values)
        for provider in self.enabled_providers_list:
            api_key = self.get_api_key(provider)
            status = "Configured" if api_key else "Missing"
            logger.info(f"{provider.upper()}_API_KEY: {status}")

        logger.info("=" * 60)


# ============================================================================
# GLOBAL SETTINGS INSTANCE
# ============================================================================

# Create global settings instance
settings = Settings()

# Configure logging based on settings
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Log configuration
settings.log_config()

# Validate production settings
if settings.is_production:
    try:
        settings.validate_production_settings()
        logger.info("Production settings validated")
    except ValueError as e:
        logger.critical(f"Production validation failed: {e}")
        raise
