"""
Credentials CRUD endpoints.
"""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db_session
from ..models import (
    CredentialCreateRequest,
    CredentialUpdateRequest,
    CredentialResponse,
    CredentialListResponse,
)
from ..services.vault_service import VaultService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/credentials", tags=["credentials"])


def get_vault_service(db: Session = Depends(get_db_session)) -> VaultService:
    """Dependency for getting vault service."""
    return VaultService(db)


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
async def create_credential(
    request: CredentialCreateRequest,
    vault_service: VaultService = Depends(get_vault_service),
    # TODO: Agregar autenticación cuando esté disponible
    # current_user: dict = Depends(get_current_user)
) -> CredentialResponse:
    """
    Create a new credential in the vault.
    
    The credential will be encrypted before storage.
    """
    try:
        # TODO: Obtener user_id del token JWT
        created_by = None  # current_user.get("user_id") if current_user else None
        
        credential = vault_service.create_credential(request, created_by=created_by)
        return credential
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating credential: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create credential"
        )


@router.get("", response_model=CredentialListResponse)
async def list_credentials(
    project_id: Optional[UUID] = Query(None, description="Filter by project ID"),
    user_id: Optional[UUID] = Query(None, description="Filter by user ID"),
    type: Optional[str] = Query(None, description="Filter by credential type"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    vault_service: VaultService = Depends(get_vault_service),
) -> CredentialListResponse:
    """List credentials with optional filters."""
    try:
        credentials = vault_service.list_credentials(
            project_id=project_id,
            user_id=user_id,
            credential_type=type,
            is_active=is_active
        )
        return CredentialListResponse(
            credentials=credentials,
            total=len(credentials)
        )
    except Exception as e:
        logger.error(f"Error listing credentials: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list credentials"
        )


@router.get("/{credential_id}", response_model=CredentialResponse)
async def get_credential(
    credential_id: UUID,
    vault_service: VaultService = Depends(get_vault_service),
) -> CredentialResponse:
    """Get a specific credential by ID (without sensitive values)."""
    credential = vault_service.get_credential(credential_id)
    if not credential:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credential not found"
        )
    return credential


@router.put("/{credential_id}", response_model=CredentialResponse)
async def update_credential(
    credential_id: UUID,
    request: CredentialUpdateRequest,
    vault_service: VaultService = Depends(get_vault_service),
    # TODO: Agregar autenticación
    # current_user: dict = Depends(get_current_user)
) -> CredentialResponse:
    """Update a credential."""
    try:
        # TODO: Obtener user_id del token JWT
        updated_by = None  # current_user.get("user_id") if current_user else None
        
        credential = vault_service.update_credential(
            credential_id,
            request,
            updated_by=updated_by
        )
        if not credential:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Credential not found"
            )
        return credential
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error updating credential: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update credential"
        )


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credential(
    credential_id: UUID,
    vault_service: VaultService = Depends(get_vault_service),
    # TODO: Agregar autenticación
    # current_user: dict = Depends(get_current_user)
):
    """Delete a credential (hard delete: removes from database)."""
    try:
        # TODO: Obtener user_id del token JWT
        deleted_by = None  # current_user.get("user_id") if current_user else None
        
        success = vault_service.delete_credential(credential_id, deleted_by=deleted_by)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Credential not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting credential: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete credential"
        )

