"""
Vault Client - Integración con Credentials Vault Service
Gestión centralizada de secretos por entorno
"""

import os
import logging
from typing import Optional, Dict, Any
from urllib.parse import urljoin

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class VaultClientError(Exception):
    """Excepción personalizada para errores del cliente Vault."""
    pass


class VaultClient:
    """Cliente para interactuar con Credentials Vault Service."""

    def __init__(
        self,
        vault_url: Optional[str] = None,
        environment: Optional[str] = None,
        timeout: float = 10.0
    ):
        """
        Inicializar cliente de Vault.
        
        Args:
            vault_url: URL del servicio Vault (ej: http://credentials-vault-service:8210)
            environment: Entorno (development, staging, production)
            timeout: Timeout en segundos para requests
        """
        self.vault_url = vault_url or os.getenv(
            "VAULT_SERVICE_URL",
            "http://credentials-vault-service:8210"
        )
        self.environment = environment or os.getenv("ENVIRONMENT", "development")
        self.timeout = timeout
        self.enabled = os.getenv("VAULT_ENABLED", "true").lower() in ("true", "1", "yes")
        
        logger.info(f"🔐 Vault Client initialized - URL: {self.vault_url}, Env: {self.environment}")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        Realizar request al Vault con reintentos automáticos.
        
        Args:
            method: Método HTTP (GET, POST, etc.)
            endpoint: Endpoint del Vault (sin URL base)
            
        Returns:
            Respuesta JSON del Vault
            
        Raises:
            VaultClientError: Si falla la request después de reintentos
        """
        url = urljoin(self.vault_url, endpoint)
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.request(method, url, **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            logger.error(f"❌ Vault request failed: {method} {url} - {e}")
            raise VaultClientError(f"Vault request failed: {e}")

    async def get_secret(self, secret_name: str) -> str:
        """
        Obtener un secreto por nombre usando credentials-vault-service API.
        
        El secreto se busca en el Vault con nombre: {secret_name}_{environment}
        Los secretos se almacenan en el campo 'personal_token' de una credencial GitHub "dummy"
        
        Args:
            secret_name: Nombre del secreto (ej: 'jwt_secret', 'postgres_password')
            
        Returns:
            Valor del secreto
            
        Raises:
            VaultClientError: Si el secreto no existe o hay error
        """
        if not self.enabled:
            logger.warning(f"⚠️  Vault disabled, skipping {secret_name}")
            return ""
        
        # Construir nombre de credencial: {secret_name}_{environment}
        credential_name = f"{secret_name}_{self.environment}"
        
        try:
            logger.debug(f"📤 Loading secret from Vault: {credential_name}")
            # Query credentials por nombre
            data = await self._request("GET", f"/v1/credentials?name={credential_name}")
            
            # La respuesta tiene estructura {"credentials": [...]}
            if isinstance(data, dict) and "credentials" in data:
                credentials = data["credentials"]
                
                # Buscar la credencial con el nombre exacto
                for cred in credentials:
                    if cred.get("name") == credential_name:
                        # El secreto está en personal_token (para GitHub) o api_token
                        secret_value = cred.get("personal_token") or cred.get("api_token")
                        if secret_value:
                            logger.info(f"✅ Secret loaded from Vault: {secret_name} ({self.environment})")
                            return secret_value
            
            raise VaultClientError(f"Secret {credential_name} not found in Vault")
            
        except VaultClientError as e:
            logger.error(f"❌ Failed to load {secret_name} from Vault: {e}")
            raise

    async def get_credentials(
        self,
        credential_type: str,
        context_id: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Obtener credenciales para una integración específica.
        
        Args:
            credential_type: Tipo de credencial (jira, github, confluence)
            context_id: ID del proyecto o contexto (opcional)
            
        Returns:
            Diccionario con credenciales
        """
        if not self.enabled:
            return {}
        
        try:
            endpoint = f"/v1/mcp/{credential_type}/{self.environment}"
            if context_id:
                endpoint += f"/{context_id}"
            
            data = await self._request("GET", endpoint)
            
            if data and "credentials" in data:
                return data["credentials"]
            
            return {}
        except VaultClientError:
            logger.warning(f"⚠️  No credentials found for {credential_type}/{self.environment}")
            return {}

    async def store_secret(
        self,
        secret_name: str,
        secret_value: str,
        metadata: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Almacenar un secreto en el Vault.
        
        Args:
            secret_name: Nombre del secreto (sin incluir path del entorno)
            secret_value: Valor del secreto
            metadata: Metadatos adicionales
            
        Returns:
            True si se almacenó exitosamente
        """
        if not self.enabled:
            return False
        
        try:
            path = f"/secret/{self.environment}/{secret_name}"
            payload = {
                "value": secret_value,
                "metadata": metadata or {}
            }
            
            data = await self._request("POST", f"/v1/credentials{path}", json=payload)
            logger.info(f"✅ Secret stored in Vault: {secret_name} ({self.environment})")
            return True
        except VaultClientError as e:
            logger.error(f"❌ Failed to store secret {secret_name}: {e}")
            return False

    async def update_secret(
        self,
        secret_name: str,
        secret_value: str
    ) -> bool:
        """
        Actualizar un secreto existente en el Vault.
        
        Args:
            secret_name: Nombre del secreto (sin incluir path del entorno)
            secret_value: Nuevo valor del secreto
            
        Returns:
            True si se actualizó exitosamente
        """
        if not self.enabled:
            return False
        
        try:
            path = f"/secret/{self.environment}/{secret_name}"
            payload = {"value": secret_value}
            
            data = await self._request("PUT", f"/v1/credentials{path}", json=payload)
            logger.info(f"✅ Secret updated in Vault: {secret_name} ({self.environment})")
            return True
        except VaultClientError as e:
            logger.error(f"❌ Failed to update secret {secret_name}: {e}")
            return False

    async def get_audit_logs(self, secret_name: str, limit: int = 50) -> list:
        """
        Obtener logs de auditoría de acceso a un secreto.
        
        Args:
            secret_name: Nombre del secreto
            limit: Número máximo de registros
            
        Returns:
            Lista de logs de auditoría
        """
        if not self.enabled:
            return []
        
        try:
            path = f"/secret/{self.environment}/{secret_name}"
            data = await self._request(
                "GET",
                f"/v1/audit/credentials{path}?limit={limit}"
            )
            
            if data and "logs" in data:
                return data["logs"]
            
            return []
        except VaultClientError:
            logger.warning(f"⚠️  Could not retrieve audit logs for {secret_name}")
            return []

    def __del__(self):
        """Limpiar recursos."""
        pass


# Singleton instance para uso global
_vault_client: Optional[VaultClient] = None


def get_vault_client(
    vault_url: Optional[str] = None,
    environment: Optional[str] = None
) -> VaultClient:
    """
    Obtener instancia singleton del cliente Vault.
    
    Args:
        vault_url: URL del servicio Vault (opcional)
        environment: Entorno (opcional)
        
    Returns:
        Instancia de VaultClient
    """
    global _vault_client
    
    if _vault_client is None:
        _vault_client = VaultClient(vault_url=vault_url, environment=environment)
    
    return _vault_client


async def load_vault_secret(
    secret_name: str,
    fallback_env_var: Optional[str] = None,
    required: bool = True
) -> str:
    """
    Cargar secreto desde Vault con fallback a variable de entorno.
    
    Args:
        secret_name: Nombre del secreto en Vault
        fallback_env_var: Variable de entorno alternativa
        required: Si True, lanza excepción si no encuentra el secreto
        
    Returns:
        Valor del secreto
        
    Raises:
        ValueError: Si required=True y no encuentra el secreto
    """
    vault = get_vault_client()
    
    try:
        # Intentar cargar desde Vault
        return await vault.get_secret(secret_name)
    except VaultClientError:
        # Fallback a variable de entorno
        env_var = fallback_env_var or secret_name.upper()
        value = os.getenv(env_var)
        
        if value:
            logger.info(f"ℹ️  Using fallback environment variable: {env_var}")
            return value
        
        if required:
            raise ValueError(
                f"Secret '{secret_name}' not found in Vault or environment ({env_var})"
            )
        
        logger.warning(f"⚠️  Secret {secret_name} not found, using empty string")
        return ""
