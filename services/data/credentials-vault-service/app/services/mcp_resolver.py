"""
MCP Resolver Service - Resolves credentials by context (project/user/global).
"""

import json
import logging
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..encryption import decrypt_credential
from ..models import DecryptedCredentialResponse

logger = logging.getLogger(__name__)


class MCPResolver:
    """Service for resolving credentials using priority algorithm."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def resolve_credentials(
        self,
        credential_type: str,
        project_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None
    ) -> Optional[DecryptedCredentialResponse]:
        """
        Resuelve credenciales usando algoritmo de prioridad.
        
        Prioridad:
        1. Credencial específica del proyecto
        2. Credencial del usuario
        3. Credencial global
        
        Args:
            credential_type: Tipo de credencial ('jira', 'confluence', 'github')
            project_id: ID del proyecto (opcional)
            user_id: ID del usuario (opcional)
        
        Returns:
            DecryptedCredentialResponse: Credenciales desencriptadas o None
        """
        # 1. Buscar credencial específica del proyecto
        if project_id:
            credential = self._get_credential_by_project(credential_type, project_id)
            if credential:
                return self._decrypt_and_format_credential(credential, source="project")
        
        # 2. Buscar credencial del usuario
        if user_id:
            credential = self._get_credential_by_user(credential_type, user_id)
            if credential:
                return self._decrypt_and_format_credential(credential, source="user")
        
        # 3. Buscar credencial global
        credential = self._get_global_credential(credential_type)
        if credential:
            return self._decrypt_and_format_credential(credential, source="global")
        
        # 4. No se encontró credencial
        logger.warning(
            f"No credential found for type={credential_type}, "
            f"project_id={project_id}, user_id={user_id}"
        )
        return None
    
    def _get_credential_by_project(
        self,
        credential_type: str,
        project_id: UUID
    ) -> Optional[Dict[str, Any]]:
        """Obtener credencial específica del proyecto."""
        stmt = text("""
            SELECT id, encrypted_url, encrypted_username, encrypted_token,
                   encrypted_metadata, expires_at
            FROM mcp_credentials
            WHERE project_id = :project_id
              AND credential_type = :credential_type
              AND is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 1
        """)
        
        result = self.db.execute(stmt, {
            "project_id": str(project_id),
            "credential_type": credential_type
        })
        
        row = result.mappings().first()
        return dict(row) if row else None
    
    def _get_credential_by_user(
        self,
        credential_type: str,
        user_id: UUID
    ) -> Optional[Dict[str, Any]]:
        """Obtener credencial del usuario."""
        stmt = text("""
            SELECT id, encrypted_url, encrypted_username, encrypted_token,
                   encrypted_metadata, expires_at
            FROM mcp_credentials
            WHERE user_id = :user_id
              AND project_id IS NULL
              AND credential_type = :credential_type
              AND is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 1
        """)
        
        result = self.db.execute(stmt, {
            "user_id": str(user_id),
            "credential_type": credential_type
        })
        
        row = result.mappings().first()
        return dict(row) if row else None
    
    def _get_global_credential(
        self,
        credential_type: str
    ) -> Optional[Dict[str, Any]]:
        """Obtener credencial global."""
        stmt = text("""
            SELECT id, encrypted_url, encrypted_username, encrypted_token,
                   encrypted_metadata, expires_at
            FROM mcp_credentials
            WHERE project_id IS NULL
              AND user_id IS NULL
              AND credential_type = :credential_type
              AND is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 1
        """)
        
        result = self.db.execute(stmt, {
            "credential_type": credential_type
        })
        
        row = result.mappings().first()
        return dict(row) if row else None
    
    def _decrypt_and_format_credential(
        self,
        credential: Dict[str, Any],
        source: str
    ) -> DecryptedCredentialResponse:
        """
        Desencriptar y formatear credencial.
        
        Args:
            credential: Diccionario con datos encriptados de la BD
            source: Origen de la credencial ('project', 'user', 'global')
        
        Returns:
            DecryptedCredentialResponse: Credencial desencriptada
        """
        # credential["id"] puede ser UUID o string, manejar ambos casos
        cred_id = credential["id"]
        credential_id = cred_id if isinstance(cred_id, UUID) else UUID(cred_id)
        
        # Desencriptar valores
        url = decrypt_credential(credential["encrypted_url"]) if credential.get("encrypted_url") else None
        username = decrypt_credential(credential["encrypted_username"]) if credential.get("encrypted_username") else None
        token = decrypt_credential(credential["encrypted_token"]) if credential.get("encrypted_token") else None
        
        # Desencriptar y parsear metadata
        metadata = {}
        if credential.get("encrypted_metadata"):
            try:
                metadata_str = decrypt_credential(credential["encrypted_metadata"])
                metadata = json.loads(metadata_str)
            except Exception as e:
                logger.warning(f"Failed to decrypt metadata: {e}")
                metadata = {}
        
        # Extraer valores de metadata
        oauth = metadata.get("oauth", {})
        
        # Determinar si es personal_token o api_token
        auth_type = metadata.get("auth_type", "basic")
        personal_token = None
        api_token = None
        
        if auth_type == "personal_token":
            personal_token = token
        else:
            api_token = token
        
        # Desencriptar OAuth tokens si existen
        oauth_access_token = None
        if "access_token" in oauth:
            try:
                oauth_access_token = decrypt_credential(oauth["access_token"])
            except Exception:
                pass
        
        return DecryptedCredentialResponse(
            credential_id=credential_id,
            url=url,
            username=username,
            api_token=api_token,
            personal_token=personal_token,
            oauth_client_id=oauth.get("client_id"),
            oauth_client_secret=oauth.get("client_secret"),
            oauth_access_token=oauth_access_token,
            oauth_cloud_id=oauth.get("cloud_id"),
            oauth_scope=oauth.get("scope"),
            metadata=metadata,
            source=source,
            expires_at=credential.get("expires_at")
        )

