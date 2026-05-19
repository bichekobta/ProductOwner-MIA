"""
Core vault service - Business logic for credential management.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from ..database import get_db_session
from ..encryption import encrypt_credential, decrypt_credential
from ..models import (
    CredentialCreateRequest,
    CredentialUpdateRequest,
    CredentialResponse,
    DecryptedCredentialResponse,
)

logger = logging.getLogger(__name__)


class VaultService:
    """Service for managing credentials in the vault."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_credential(
        self,
        request: CredentialCreateRequest,
        created_by: Optional[UUID] = None
    ) -> CredentialResponse:
        """
        Create a new credential in the vault.
        
        Args:
            request: Credential creation request
            created_by: ID of user creating the credential
        
        Returns:
            CredentialResponse: Created credential (without sensitive values)
        
        Raises:
            ValueError: If validation fails
            IntegrityError: If unique constraint violation
        """
        # Validar que al menos una asociación existe
        if not request.project_id and not request.user_id:
            # Permitir credenciales globales (sin proyecto ni usuario)
            pass
        
        # Validar credenciales requeridas según tipo
        self._validate_credential_request(request)
        
        # Preparar metadata
        metadata = request.metadata or {}
        if request.oauth_client_id:
            metadata.setdefault("oauth", {})["client_id"] = request.oauth_client_id
        if request.oauth_client_secret:
            metadata.setdefault("oauth", {})["client_secret"] = request.oauth_client_secret
        if request.oauth_cloud_id:
            metadata.setdefault("oauth", {})["cloud_id"] = request.oauth_cloud_id
        if request.oauth_scope:
            metadata.setdefault("oauth", {})["scope"] = request.oauth_scope
        
        metadata["auth_type"] = self._determine_auth_type(request)
        
        # Encriptar credenciales
        encrypted_url = encrypt_credential(request.url) if request.url else None
        encrypted_username = encrypt_credential(request.username) if request.username else None
        
        # Encriptar token (api_token o personal_token)
        encrypted_token = None
        if request.api_token:
            encrypted_token = encrypt_credential(request.api_token)
        elif request.personal_token:
            encrypted_token = encrypt_credential(request.personal_token)
        
        # Encriptar OAuth tokens si existen
        if request.oauth_access_token:
            metadata.setdefault("oauth", {})["access_token"] = encrypt_credential(request.oauth_access_token)
        
        # Encriptar metadata completa
        import json
        encrypted_metadata = encrypt_credential(json.dumps(metadata)) if metadata else None
        
        # Insertar en base de datos
        from sqlalchemy import text
        
        insert_stmt = text("""
            INSERT INTO mcp_credentials (
                credential_type, project_id, user_id, name, description,
                encrypted_url, encrypted_username, encrypted_token, encrypted_metadata,
                is_active, expires_at, created_by
            ) VALUES (
                :credential_type, :project_id, :user_id, :name, :description,
                :encrypted_url, :encrypted_username, :encrypted_token, :encrypted_metadata,
                :is_active, :expires_at, :created_by
            ) RETURNING id, created_at, updated_at
        """)
        
        result = self.db.execute(insert_stmt, {
            "credential_type": request.credential_type,
            "project_id": str(request.project_id) if request.project_id else None,
            "user_id": str(request.user_id) if request.user_id else None,
            "name": request.name,
            "description": request.description,
            "encrypted_url": encrypted_url,
            "encrypted_username": encrypted_username,
            "encrypted_token": encrypted_token,
            "encrypted_metadata": encrypted_metadata,
            "is_active": True,
            "expires_at": request.expires_at,
            "created_by": str(created_by) if created_by else None,
        })
        
        row = result.fetchone()
        credential_id = row[0]
        created_at = row[1]
        updated_at = row[2]
        
        self.db.commit()
        
        logger.info(f"Created credential {credential_id} of type {request.credential_type}")
        
        # Registrar en audit log
        self._log_access(
            credential_id=credential_id,
            access_type="create",
            accessed_by=created_by,
            success=True
        )
        
        return CredentialResponse(
            id=credential_id,
            name=request.name,
            credential_type=request.credential_type,
            project_id=request.project_id,
            user_id=request.user_id,
            description=request.description,
            is_active=True,
            expires_at=request.expires_at,
            created_at=created_at,
            updated_at=updated_at,
            created_by=created_by
        )
    
    def get_credential(self, credential_id: UUID) -> Optional[CredentialResponse]:
        """Get credential by ID (without sensitive values)."""
        from sqlalchemy import text
        
        stmt = text("""
            SELECT id, name, credential_type, project_id, user_id, description,
                   is_active, expires_at, created_at, updated_at, created_by
            FROM mcp_credentials
            WHERE id = :id
        """)
        
        result = self.db.execute(stmt, {"id": str(credential_id)})
        row = result.mappings().first()
        
        if not row:
            return None
        
        return CredentialResponse(**dict(row))
    
    def list_credentials(
        self,
        project_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        credential_type: Optional[str] = None,
        is_active: Optional[bool] = None
    ) -> List[CredentialResponse]:
        """List credentials with filters."""
        from sqlalchemy import text
        
        conditions = []
        params = {}
        
        if project_id:
            conditions.append("project_id = :project_id")
            params["project_id"] = str(project_id)
        
        if user_id:
            conditions.append("user_id = :user_id")
            params["user_id"] = str(user_id)
        
        if credential_type:
            conditions.append("credential_type = :credential_type")
            params["credential_type"] = credential_type
        
        if is_active is not None:
            conditions.append("is_active = :is_active")
            params["is_active"] = is_active
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        stmt = text(f"""
            SELECT id, name, credential_type, project_id, user_id, description,
                   is_active, expires_at, created_at, updated_at, created_by
            FROM mcp_credentials
            WHERE {where_clause}
            ORDER BY created_at DESC
        """)
        
        result = self.db.execute(stmt, params)
        rows = result.mappings().all()
        
        return [CredentialResponse(**dict(row)) for row in rows]
    
    def update_credential(
        self,
        credential_id: UUID,
        request: CredentialUpdateRequest,
        updated_by: Optional[UUID] = None
    ) -> Optional[CredentialResponse]:
        """Update a credential."""
        # Obtener credencial existente
        credential = self.get_credential(credential_id)
        if not credential:
            return None
        
        # Construir update dinámico
        updates = {}
        encrypted_updates = {}
        
        if request.name is not None:
            updates["name"] = request.name
        if request.description is not None:
            updates["description"] = request.description
        if request.is_active is not None:
            updates["is_active"] = request.is_active
        if request.expires_at is not None:
            updates["expires_at"] = request.expires_at
        
        # Encriptar nuevos valores si se proporcionan
        if request.url is not None:
            encrypted_updates["encrypted_url"] = encrypt_credential(request.url) if request.url else None
        if request.username is not None:
            encrypted_updates["encrypted_username"] = encrypt_credential(request.username) if request.username else None
        if request.api_token is not None:
            encrypted_updates["encrypted_token"] = encrypt_credential(request.api_token) if request.api_token else None
        if request.personal_token is not None:
            encrypted_updates["encrypted_token"] = encrypt_credential(request.personal_token) if request.personal_token else None
        
        # Actualizar metadata si se proporciona
        if request.metadata is not None:
            import json
            encrypted_updates["encrypted_metadata"] = encrypt_credential(json.dumps(request.metadata))
        
        updates["updated_at"] = datetime.utcnow()
        
        # Construir y ejecutar UPDATE
        from sqlalchemy import text
        
        set_clauses = []
        params = {"id": str(credential_id)}
        
        for key, value in updates.items():
            set_clauses.append(f"{key} = :{key}")
            params[key] = value
        
        for key, value in encrypted_updates.items():
            set_clauses.append(f"{key} = :{key}")
            params[key] = value
        
        if not set_clauses:
            return credential  # No hay cambios
        
        set_clause = ", ".join(set_clauses)
        
        stmt = text(f"""
            UPDATE mcp_credentials
            SET {set_clause}
            WHERE id = :id
            RETURNING id, name, credential_type, project_id, user_id, description,
                      is_active, expires_at, created_at, updated_at, created_by
        """)
        
        result = self.db.execute(stmt, params)
        row = result.mappings().first()
        
        if not row:
            return None
        
        self.db.commit()
        
        logger.info(f"Updated credential {credential_id}")
        
        # Registrar en audit log
        self._log_access(
            credential_id=credential_id,
            access_type="update",
            accessed_by=updated_by,
            success=True
        )
        
        return CredentialResponse(**dict(row))
    
    def delete_credential(
        self,
        credential_id: UUID,
        deleted_by: Optional[UUID] = None
    ) -> bool:
        """Delete a credential (hard delete: elimina de la base de datos)."""
        from sqlalchemy import text
        
        # Primero verificar que existe
        check_stmt = text("""
            SELECT id FROM mcp_credentials WHERE id = :id
        """)
        check_result = self.db.execute(check_stmt, {"id": str(credential_id)})
        if not check_result.fetchone():
            return False
        
        # Registrar en audit log antes de eliminar (no crítico si falla)
        try:
            self._log_access(
                credential_id=credential_id,
                access_type="delete",
                accessed_by=deleted_by,
                success=True
            )
        except Exception as e:
            logger.warning(f"Failed to log credential deletion access: {e}")
        
        # Eliminar la credencial
        # NOTA: Los logs de acceso se eliminan automáticamente por ON DELETE CASCADE
        # Las credenciales encriptadas están en la misma tabla, no en tabla separada
        delete_stmt = text("""
            DELETE FROM mcp_credentials WHERE id = :id
        """)
        result = self.db.execute(delete_stmt, {"id": str(credential_id)})
        self.db.commit()
        
        logger.info(f"✅ Deleted credential {credential_id} from database (hard delete)")
        
        return True
    
    def _validate_credential_request(self, request: CredentialCreateRequest):
        """Validar que la solicitud tenga las credenciales requeridas."""
        if request.credential_type in ('jira', 'confluence'):
            if not request.url:
                raise ValueError(f"{request.credential_type} requires 'url'")
            if not (request.api_token or request.personal_token or request.oauth_access_token):
                raise ValueError(
                    f"{request.credential_type} requires one of: api_token, personal_token, oauth_access_token"
                )
        elif request.credential_type == 'github':
            if not (request.api_token or request.personal_token):
                raise ValueError("github requires 'api_token' or 'personal_token'")
    
    def _determine_auth_type(self, request: CredentialCreateRequest) -> str:
        """Determinar tipo de autenticación."""
        if request.oauth_access_token or request.oauth_client_id:
            return "oauth2"
        elif request.personal_token:
            return "personal_token"
        else:
            return "basic"
    
    def _log_access(
        self,
        credential_id: UUID,
        access_type: str,
        accessed_by: Optional[UUID] = None,
        service_name: Optional[str] = None,
        success: bool = True,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Registrar acceso en audit log."""
        from sqlalchemy import text
        import json
        
        stmt = text("""
            INSERT INTO credential_access_logs (
                credential_id, accessed_by, service_name, access_type,
                success, error_message, metadata
            ) VALUES (
                :credential_id, :accessed_by, :service_name, :access_type,
                :success, :error_message, :metadata
            )
        """)
        
        self.db.execute(stmt, {
            "credential_id": str(credential_id),
            "accessed_by": str(accessed_by) if accessed_by else None,
            "service_name": service_name,
            "access_type": access_type,
            "success": success,
            "error_message": error_message,
            "metadata": json.dumps(metadata or {})
        })
        self.db.commit()

