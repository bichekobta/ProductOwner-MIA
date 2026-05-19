"""User session management endpoints (Redis-based authentication sessions)."""

import sys
sys.path.append('/app/shared')

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import get_current_user, User
from sessions import SessionManager, Session

# Initialize session manager
session_manager = SessionManager()

router = APIRouter(prefix="/sessions", tags=["User Sessions"])


class CreateSessionRequest(BaseModel):
    """Create session request."""
    metadata: dict = {}


class SessionResponse(BaseModel):
    """Session response."""
    session_id: str
    user_id: str
    created_at: str
    last_activity: str


@router.post("", response_model=SessionResponse)
async def create_session(
    request: CreateSessionRequest,
    current_user: User = Depends(get_current_user)
):
    """Create new user session for authenticated user."""
    session = session_manager.create_session(
        user_id=current_user.user_id,
        metadata=request.metadata
    )
    
    return SessionResponse(
        session_id=session.session_id,
        user_id=session.user_id,
        created_at=session.created_at.isoformat(),
        last_activity=session.last_activity.isoformat()
    )


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get user session by ID."""
    session = session_manager.get_session(session_id)
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Verify user owns session
    if session.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return SessionResponse(
        session_id=session.session_id,
        user_id=session.user_id,
        created_at=session.created_at.isoformat(),
        last_activity=session.last_activity.isoformat()
    )


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """Delete user session."""
    session = session_manager.get_session(session_id)
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    session_manager.delete_session(session_id)
    
    return {"message": "Session deleted"}


@router.get("/users/me/sessions", response_model=list[SessionResponse])
async def get_my_sessions(current_user: User = Depends(get_current_user)):
    """Get all user sessions for current user."""
    sessions = session_manager.get_user_sessions(current_user.user_id)
    
    return [
        SessionResponse(
            session_id=s.session_id,
            user_id=s.user_id,
            created_at=s.created_at.isoformat(),
            last_activity=s.last_activity.isoformat()
        )
        for s in sessions
    ]

