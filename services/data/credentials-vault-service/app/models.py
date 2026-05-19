"""
Pydantic models for Credentials Vault Service.

Defines request/response models for API endpoints.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator


# ============================================
# Request Models
# ============================================

class CredentialCreateRequest(BaseModel):
    """Request model for creating a credential."""
    
    name: str = Field(..., description="Nombre descriptivo de la credencial")
    credential_type: str = Field(..., description="Tipo de credencial: jira, confluence, github, bitbucket")
    project_id: Optional[UUID] = Field(None, description="ID del proyecto (opcional)")
    user_id: Optional[UUID] = Field(None, description="ID del usuario (opcional)")
    description: Optional[str] = Field(None, description="Descripción de la credencial")
    
    # Credenciales (se encriptarán)
    url: Optional[str] = Field(None, description="URL del servicio")
    username: Optional[str] = Field(None, description="Username/email")
    api_token: Optional[str] = Field(None, description="API token")
    personal_token: Optional[str] = Field(None, description="Personal access token")
    
    # OAuth (opcional)
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None
    oauth_access_token: Optional[str] = None
    oauth_cloud_id: Optional[str] = None
    oauth_scope: Optional[str] = None
    
    # Metadata adicional
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    expires_at: Optional[datetime] = None
    
    @validator('credential_type')
    def validate_credential_type(cls, v):
        """Validar que el tipo de credencial sea válido."""
        valid_types = {'jira', 'confluence', 'github', 'bitbucket'}
        if v not in valid_types:
            raise ValueError(f"credential_type must be one of {valid_types}")
        return v
    
    @validator('url')
    def validate_url(cls, v, values):
        """Validar URL si se proporciona."""
        if v and not v.startswith(('http://', 'https://')):
            raise ValueError("URL must start with http:// or https://")
        return v


class CredentialUpdateRequest(BaseModel):
    """Request model for updating a credential."""
    
    name: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    username: Optional[str] = None
    api_token: Optional[str] = None
    personal_token: Optional[str] = None
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None
    oauth_access_token: Optional[str] = None
    oauth_cloud_id: Optional[str] = None
    oauth_scope: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    expires_at: Optional[datetime] = None


# ============================================
# Response Models
# ============================================

class CredentialResponse(BaseModel):
    """Response model for credential (sin valores sensibles)."""
    
    id: UUID
    name: str
    credential_type: str
    project_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    description: Optional[str] = None
    is_active: bool
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    created_by: Optional[UUID] = None
    
    class Config:
        from_attributes = True


class CredentialListResponse(BaseModel):
    """Response model for listing credentials."""
    
    credentials: List[CredentialResponse]
    total: int


class DecryptedCredentialResponse(BaseModel):
    """Response model for decrypted credential (solo para uso interno)."""
    
    credential_id: UUID
    url: Optional[str] = None
    username: Optional[str] = None
    api_token: Optional[str] = None
    personal_token: Optional[str] = None
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None
    oauth_access_token: Optional[str] = None
    oauth_cloud_id: Optional[str] = None
    oauth_scope: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source: str = Field(..., description="Origen: 'project', 'user', 'global'")
    expires_at: Optional[datetime] = None


class AccessLogResponse(BaseModel):
    """Response model for access log."""
    
    id: UUID
    credential_id: UUID
    accessed_by: Optional[UUID] = None
    service_name: Optional[str] = None
    access_type: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[UUID] = None
    accessed_at: datetime
    success: bool
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        from_attributes = True


class AccessLogListResponse(BaseModel):
    """Response model for listing access logs."""
    
    logs: List[AccessLogResponse]
    total: int

