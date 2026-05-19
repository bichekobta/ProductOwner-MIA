"""
Configuration Module - Centralizar carga de secretos desde Vault
"""

import os
import logging
from typing import Optional

from .vault_client import load_vault_secret, VaultClientError

logger = logging.getLogger(__name__)


class Config:
    """Configuración centralizada de la aplicación con Vault."""

    # ===== AUTHENTICATION =====
    @staticmethod
    async def get_jwt_secret() -> str:
        """Cargar JWT_SECRET desde Vault o env."""
        try:
            return await load_vault_secret(
                "jwt_secret",
                fallback_env_var="JWT_SECRET",
                required=True
            )
        except ValueError:
            logger.warning("⚠️  JWT_SECRET not configured")
            return "CHANGE_ME_IN_PRODUCTION"

    # ===== DATABASE =====
    @staticmethod
    async def get_database_url() -> str:
        """Construir DATABASE_URL con password desde Vault."""
        try:
            password = await load_vault_secret(
                "postgres_password",
                fallback_env_var="POSTGRES_PASSWORD",
                required=False
            )
        except VaultClientError:
            password = os.getenv("POSTGRES_PASSWORD", "postgres")
        
        db_user = os.getenv("POSTGRES_USER", "postgres")
        db_host = os.getenv("POSTGRES_HOST", "postgres")
        db_port = os.getenv("POSTGRES_PORT", "5432")
        db_name = os.getenv("POSTGRES_DB", "ai_factory")
        
        return f"postgresql://{db_user}:{password}@{db_host}:{db_port}/{db_name}"

    @staticmethod
    async def get_postgres_password() -> str:
        """Cargar POSTGRES_PASSWORD desde Vault o env."""
        try:
            return await load_vault_secret(
                "postgres_password",
                fallback_env_var="POSTGRES_PASSWORD",
                required=False
            )
        except VaultClientError:
            return os.getenv("POSTGRES_PASSWORD", "postgres")

    # ===== CACHE / REDIS =====
    @staticmethod
    async def get_redis_url() -> str:
        """Construir REDIS_URL con password desde Vault."""
        redis_host = os.getenv("REDIS_HOST", "redis")
        redis_port = os.getenv("REDIS_PORT", "6379")
        
        try:
            redis_password = await load_vault_secret(
                "redis_password",
                fallback_env_var="REDIS_PASSWORD",
                required=False
            )
        except VaultClientError:
            redis_password = os.getenv("REDIS_PASSWORD", "")
        
        if redis_password:
            return f"redis://:{redis_password}@{redis_host}:{redis_port}/0"
        
        return f"redis://{redis_host}:{redis_port}/0"

    @staticmethod
    async def get_redis_password() -> str:
        """Cargar REDIS_PASSWORD desde Vault o env."""
        try:
            return await load_vault_secret(
                "redis_password",
                fallback_env_var="REDIS_PASSWORD",
                required=False
            )
        except VaultClientError:
            return os.getenv("REDIS_PASSWORD", "")

    # ===== LLM PROVIDERS =====
    @staticmethod
    async def get_openai_api_key() -> str:
        """Cargar OPENAI_API_KEY desde Vault o env."""
        try:
            return await load_vault_secret(
                "openai_api_key",
                fallback_env_var="OPENAI_API_KEY",
                required=False
            )
        except VaultClientError:
            return os.getenv("OPENAI_API_KEY", "")

    @staticmethod
    async def get_gemini_api_key() -> str:
        """Cargar GEMINI_API_KEY desde Vault o env."""
        try:
            return await load_vault_secret(
                "gemini_api_key",
                fallback_env_var="GEMINI_API_KEY",
                required=False
            )
        except VaultClientError:
            return os.getenv("GEMINI_API_KEY", "")

    @staticmethod
    async def get_groq_api_key() -> str:
        """Cargar GROQ_API_KEY desde Vault o env."""
        try:
            return await load_vault_secret(
                "groq_api_key",
                fallback_env_var="GROQ_API_KEY",
                required=False
            )
        except VaultClientError:
            return os.getenv("GROQ_API_KEY", "")

    # ===== CLOUD STORAGE =====
    @staticmethod
    async def get_minio_access_key() -> str:
        """Cargar MINIO_ACCESS_KEY desde Vault o env."""
        try:
            return await load_vault_secret(
                "minio_access_key",
                fallback_env_var="MINIO_ACCESS_KEY",
                required=False
            )
        except VaultClientError:
            return os.getenv("MINIO_ACCESS_KEY", "minioadmin")

    @staticmethod
    async def get_minio_secret_key() -> str:
        """Cargar MINIO_SECRET_KEY desde Vault o env."""
        try:
            return await load_vault_secret(
                "minio_secret_key",
                fallback_env_var="MINIO_SECRET_KEY",
                required=False
            )
        except VaultClientError:
            return os.getenv("MINIO_SECRET_KEY", "minioadmin")

    @staticmethod
    async def get_minio_url() -> str:
        """Construir URL completa de MinIO."""
        host = os.getenv("MINIO_ENDPOINT", "minio:9000")
        secure = os.getenv("MINIO_SECURE", "false").lower() in ("true", "1")
        protocol = "https" if secure else "http"
        return f"{protocol}://{host}"

    # ===== INTEGRATIONS =====
    @staticmethod
    async def get_github_token() -> str:
        """Cargar GITHUB_TOKEN desde Vault o env."""
        try:
            return await load_vault_secret(
                "github_token",
                fallback_env_var="GITHUB_TOKEN",
                required=False
            )
        except VaultClientError:
            return os.getenv("GITHUB_TOKEN", "")

    @staticmethod
    async def get_atlassian_api_token() -> str:
        """Cargar ATLASSIAN_API_TOKEN desde Vault o env."""
        try:
            return await load_vault_secret(
                "atlassian_api_token",
                fallback_env_var="ATLASSIAN_API_TOKEN",
                required=False
            )
        except VaultClientError:
            return os.getenv("ATLASSIAN_API_TOKEN", "")

    # ===== VAULT CONFIG =====
    @staticmethod
    def get_vault_url() -> str:
        """Obtener URL del servicio Vault."""
        return os.getenv(
            "VAULT_SERVICE_URL",
            "http://credentials-vault-service:8210"
        )

    @staticmethod
    def get_environment() -> str:
        """Obtener entorno actual (development, staging, production)."""
        return os.getenv("ENVIRONMENT", "development")

    @staticmethod
    def is_vault_enabled() -> bool:
        """Verificar si Vault está habilitado."""
        return os.getenv("VAULT_ENABLED", "true").lower() in ("true", "1", "yes")

    # ===== LOGGING =====
    @staticmethod
    def get_log_level() -> str:
        """Obtener nivel de logging."""
        return os.getenv("LOG_LEVEL", "INFO").upper()

    @staticmethod
    def is_debug() -> bool:
        """Verificar si está en modo debug."""
        return os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")


async def load_all_secrets() -> dict:
    """
    Cargar todos los secretos necesarios al iniciar.
    Útil para validar que todo esté configurado correctamente.
    
    Returns:
        Diccionario con todos los secretos cargados
    """
    logger.info("📋 Loading all secrets from Vault...")
    
    secrets = {
        "jwt_secret": await Config.get_jwt_secret(),
        "postgres_password": await Config.get_postgres_password(),
        "redis_password": await Config.get_redis_password(),
        "openai_api_key": await Config.get_openai_api_key(),
        "gemini_api_key": await Config.get_gemini_api_key(),
        "groq_api_key": await Config.get_groq_api_key(),
        "minio_access_key": await Config.get_minio_access_key(),
        "minio_secret_key": await Config.get_minio_secret_key(),
        "github_token": await Config.get_github_token(),
        "atlassian_api_token": await Config.get_atlassian_api_token(),
    }
    
    # Log which secrets are configured
    for secret_name, secret_value in secrets.items():
        if secret_value:
            logger.info(f"✅ {secret_name}: configured")
        else:
            logger.warning(f"⚠️  {secret_name}: NOT configured")
    
    logger.info("✅ All secrets loaded successfully")
    return secrets
