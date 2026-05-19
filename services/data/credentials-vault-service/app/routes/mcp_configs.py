"""
MCP-specific endpoints for resolving credentials by context.
"""

import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db_session
from ..models import DecryptedCredentialResponse
from ..services.mcp_resolver import MCPResolver

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/mcp", tags=["mcp"])


def get_mcp_resolver(db: Session = Depends(get_db_session)) -> MCPResolver:
    """Dependency for getting MCP resolver."""
    return MCPResolver(db)


@router.get("/jira/{project_id}", response_model=DecryptedCredentialResponse)
async def get_jira_credentials(
    project_id: UUID,
    user_id: Optional[UUID] = Query(None, description="User ID for fallback"),
    resolver: MCPResolver = Depends(get_mcp_resolver),
) -> DecryptedCredentialResponse:
    """
    Get Jira credentials for a project (decrypted).
    
    Resolves credentials using priority:
    1. Project-specific credential
    2. User-specific credential (if user_id provided)
    3. Global credential
    """
    credentials = resolver.resolve_credentials(
        credential_type="jira",
        project_id=project_id,
        user_id=user_id
    )
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jira credentials not found for this project"
        )
    
    return credentials


@router.get("/confluence/{project_id}", response_model=DecryptedCredentialResponse)
async def get_confluence_credentials(
    project_id: UUID,
    user_id: Optional[UUID] = Query(None, description="User ID for fallback"),
    resolver: MCPResolver = Depends(get_mcp_resolver),
) -> DecryptedCredentialResponse:
    """Get Confluence credentials for a project (decrypted)."""
    credentials = resolver.resolve_credentials(
        credential_type="confluence",
        project_id=project_id,
        user_id=user_id
    )
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Confluence credentials not found for this project"
        )
    
    return credentials


@router.get("/github/{project_id}", response_model=DecryptedCredentialResponse)
async def get_github_credentials(
    project_id: UUID,
    user_id: Optional[UUID] = Query(None, description="User ID for fallback"),
    resolver: MCPResolver = Depends(get_mcp_resolver),
) -> DecryptedCredentialResponse:
    """Get GitHub credentials for a project (decrypted)."""
    credentials = resolver.resolve_credentials(
        credential_type="github",
        project_id=project_id,
        user_id=user_id
    )
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GitHub credentials not found for this project"
        )
    
    return credentials


@router.get("/resolve", response_model=DecryptedCredentialResponse)
async def resolve_credentials(
    type: str = Query(..., description="Credential type: jira, confluence, github"),
    project_id: Optional[UUID] = Query(None, description="Project ID"),
    user_id: Optional[UUID] = Query(None, description="User ID for fallback"),
    resolver: MCPResolver = Depends(get_mcp_resolver),
) -> DecryptedCredentialResponse:
    """
    Resolve credentials by context (flexible endpoint).
    
    This is a more flexible endpoint that allows resolving credentials
    without requiring a project_id in the path.
    """
    if type not in ('jira', 'confluence', 'github', 'bitbucket'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid credential type: {type}. Must be one of: jira, confluence, github, bitbucket"
        )
    
    credentials = resolver.resolve_credentials(
        credential_type=type,
        project_id=project_id,
        user_id=user_id
    )
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{type.capitalize()} credentials not found"
        )
    
    return credentials

