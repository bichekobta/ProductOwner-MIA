"""
Helper module for reading Docker Secrets with fallback to environment variables.

Docker Secrets se montan en /run/secrets/ dentro del contenedor.
Si no existe el secret, hace fallback a variable de ambiente.
"""

import os
from pathlib import Path
from typing import Optional


def read_secret(secret_name: str, env_var_name: Optional[str] = None) -> Optional[str]:
    """
    Lee un secret de Docker Secrets con fallback a variable de ambiente.
    
    Args:
        secret_name: Nombre del secret (ej: 'github_token')
        env_var_name: Nombre de la variable de ambiente como fallback
                     Si no se especifica, usa secret_name en mayúsculas
    
    Returns:
        El valor del secret, o None si no se encuentra
    
    Ejemplo:
        >>> token = read_secret('github_token', 'GITHUB_PERSONAL_ACCESS_TOKEN')
        >>> # Intenta leer /run/secrets/github_token
        >>> # Si no existe, lee ${GITHUB_PERSONAL_ACCESS_TOKEN}
    """
    # Path del secret en Docker
    secret_path = Path(f"/run/secrets/{secret_name}")
    
    # Intentar leer del secret
    if secret_path.exists():
        try:
            value = secret_path.read_text().strip()
            if value:
                print(f"✓ Secret '{secret_name}' loaded from Docker Secrets")
                return value
        except Exception as e:
            print(f"⚠ Error reading secret '{secret_name}': {e}")
    
    # Fallback a variable de ambiente
    if env_var_name is None:
        env_var_name = secret_name.upper()
    
    value = os.getenv(env_var_name)
    if value:
        print(f"⚠ Secret '{secret_name}' loaded from environment variable (fallback)")
        return value
    
    print(f"✗ Secret '{secret_name}' not found (neither in /run/secrets nor env vars)")
    return None


def get_github_token() -> Optional[str]:
    """Obtiene GitHub token con fallback a variable de ambiente"""
    return read_secret('github_token', 'GITHUB_PERSONAL_ACCESS_TOKEN')


def get_atlassian_token() -> Optional[str]:
    """Obtiene Atlassian API token con fallback a variable de ambiente"""
    return read_secret('atlassian_api_token', 'ATLASSIAN_API_TOKEN')


def get_postgres_password() -> Optional[str]:
    """Obtiene PostgreSQL password con fallback a variable de ambiente"""
    return read_secret('postgres_password', 'POSTGRES_PASSWORD')


def get_openai_key() -> Optional[str]:
    """Obtiene OpenAI API key con fallback a variable de ambiente"""
    return read_secret('openai_api_key', 'OPENAI_API_KEY')


def get_minio_credentials() -> tuple[Optional[str], Optional[str]]:
    """Obtiene MinIO access key y secret key"""
    access_key = read_secret('minio_access_key', 'MINIO_ACCESS_KEY')
    secret_key = read_secret('minio_secret_key', 'MINIO_SECRET_KEY')
    return access_key, secret_key


def get_groq_key() -> Optional[str]:
    """Obtiene Groq API key con fallback a variable de ambiente"""
    return read_secret('groq_api_key', 'GROQ_API_KEY')


def get_gemini_key() -> Optional[str]:
    """Obtiene Gemini API key con fallback a variable de ambiente"""
    return read_secret('gemini_api_key', 'GEMINI_API_KEY')

