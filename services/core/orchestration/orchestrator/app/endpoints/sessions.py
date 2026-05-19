"""Session management endpoints - Extracted from main.py."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from ..dependencies import get_session_manager
from ..models import ProjectSessionCreateRequest, ProjectSessionUpdateRequest
from ..session_manager import ProjectSessionData, SessionManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/sessions", tags=["Sessions"])


@router.post("", response_model=ProjectSessionData)
async def create_project_session(
    request: ProjectSessionCreateRequest,
    session_manager: SessionManager = Depends(get_session_manager),
) -> ProjectSessionData:
    """
    Create a new project session.

    This is EXACT replica of original main.py lines 176-195.
    NO logic changes - just moved to separate module with dependency injection.

    Args:
        request: Project session creation request with name and context
        session_manager: Injected session manager

    Returns:
        Created project session data

    Raises:
        HTTPException: If session creation fails
    """
    try:
        logger.info(f"Creating project session: {request.project_name}")

        session = await session_manager.create_session(
            project_name=request.project_name, initial_context=request.initial_context
        )

        logger.info(
            f"✅ Created session {session.session_id} for project: {request.project_name}"
        )
        return session

    except Exception as e:
        logger.error(f"Failed to create session: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Create project session failed: {str(e)}"
        )


@router.get("/{session_id}", response_model=ProjectSessionData)
async def get_project_session(
    session_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
) -> ProjectSessionData:
    """
    Get project session by ID.

    This is EXACT replica of original main.py lines 198-206.
    NO logic changes - just moved to separate module with dependency injection.

    Args:
        session_id: Session identifier
        session_manager: Injected session manager

    Returns:
        Project session data

    Raises:
        HTTPException: If session not found or retrieval fails
    """
    try:
        session = await session_manager.get_session(session_id)
        return session
    except Exception as e:
        error_msg = str(e).lower()
        # Session not found - return 404
        if "not found" in error_msg:
            logger.warning(f"Session not found: {session_id}")
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )
        # Other errors - return 500
        logger.error(f"Failed to get session {session_id}: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Get session {session_id} failed: {str(e)}"
        )


@router.get("")
async def list_active_sessions(
    session_manager: SessionManager = Depends(get_session_manager),
):
    """
    List all active project sessions.

    This is EXACT replica of original main.py lines 209-217.
    NO logic changes - just moved to separate module with dependency injection.

    Args:
        session_manager: Injected session manager

    Returns:
        Dictionary with list of active sessions

    Raises:
        HTTPException: If listing fails
    """
    try:
        sessions = await session_manager.list_active_sessions()
        return {"sessions": [session.model_dump() for session in sessions]}
    except Exception as e:
        logger.error(f"Failed to list sessions: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"List active sessions failed: {str(e)}"
        )


@router.put("/{session_id}/context")
async def update_session_context(
    session_id: str,
    context_update: Dict[str, Any],
    session_manager: SessionManager = Depends(get_session_manager),
):
    """
    Update session context.

    This is EXACT replica of original main.py lines 220-229.
    NO logic changes - just moved to separate module with dependency injection.

    Args:
        session_id: Session identifier
        context_update: Context data to update
        session_manager: Injected session manager

    Returns:
        Dictionary with success status and updated session

    Raises:
        HTTPException: If context update fails
    """
    try:
        if "notification_email" in context_update:
            logger.info(
                "📧 Notification email received | session=%s | email=%s",
                session_id,
                context_update.get("notification_email"),
            )
        session = await session_manager.update_context(session_id, context_update)
        return {"success": True, "session": session.model_dump()}
    except Exception as e:
        logger.error(f"Failed to update context for session {session_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Update context for session {session_id} failed: {str(e)}",
        )


@router.patch("/{session_id}")
async def update_session(
    session_id: str,
    request: ProjectSessionUpdateRequest,
    session_manager: SessionManager = Depends(get_session_manager),
):
    """
    Update session status, phase, or context.

    Args:
        session_id: Session identifier
        request: Update payload
        session_manager: Injected session manager

    Returns:
        Dictionary with success status and updated session
    """
    try:
        session = await session_manager.update_session(
            session_id=session_id,
            current_phase=request.current_phase,
            status=request.status,
            context_update=request.context
        )
        return {"success": True, "session": session.model_dump()}
    except Exception as e:
        logger.error(f"Failed to update session {session_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Update session {session_id} failed: {str(e)}",
        )


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
):
    """
    Delete session permanently (hard delete).
    
    Args:
        session_id: Session identifier
        session_manager: Injected session manager
    
    Returns:
        Dictionary with success status
    
    Raises:
        HTTPException: If deletion fails
    """
    try:
        await session_manager.delete_session(session_id)
        return {"success": True, "message": f"Session {session_id} deleted"}
    except Exception as e:
        logger.error(f"Failed to delete session {session_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Delete session {session_id} failed: {str(e)}",
        )


@router.get("/projects/list")
async def list_projects(
    user_id: str | None = None,
    session_manager: SessionManager = Depends(get_session_manager),
):
    """
    List projects from storage service, optionally filtered by user_id.
    
    If user_id is provided, only returns projects created by that user.
    If user_id is not provided, returns all projects (admin view).
    
    Args:
        user_id: Optional user ID to filter projects
        session_manager: Injected session manager
    
    Returns:
        List of projects
    
    Raises:
        HTTPException: If listing fails
    """
    import httpx
    import os
    
    try:
        storage_url = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")
        
        params = {}
        if user_id:
            params["user_id"] = user_id
            logger.info(f"Listing projects for user_id={user_id}")
        else:
            logger.info("Listing all projects (no user filter)")
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{storage_url}/v1/projects", params=params)
            response.raise_for_status()
            projects = response.json()
            
        logger.info(f"Found {len(projects)} projects")
        return {"projects": projects}
        
    except httpx.HTTPStatusError as e:
        logger.error(f"Storage service returned {e.response.status_code}: {e.response.text}")
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Failed to fetch projects: {e.response.text}"
        )
    except Exception as e:
        logger.error(f"Failed to list projects: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"List projects failed: {str(e)}",
        )
