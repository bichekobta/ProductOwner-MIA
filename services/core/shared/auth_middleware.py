"""
Simplified auth middleware for agents.
Instead of validating JWT, agents trust Kong-injected headers.
"""

from fastapi import Header, HTTPException
from typing import Optional
from pydantic import BaseModel


class User(BaseModel):
    """User model from Kong headers."""
    user_id: str
    email: str
    username: str


async def get_user_from_headers(
    x_user_id: Optional[str] = Header(None),
    x_user_email: Optional[str] = Header(None),
    x_user_username: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None)
) -> Optional[User]:
    """
    Get user from Kong-injected headers.
    
    Kong validates JWT and injects X-User-* headers.
    Agents trust these headers (Kong is the security boundary).
    
    Fallback: If headers not present, validate token directly (for direct access).
    
    Returns None if no authentication is provided (for internal service-to-service calls).
    """
    # If Kong headers present, trust them
    if x_user_id and x_user_email and x_user_username:
        return User(
            user_id=x_user_id,
            email=x_user_email,
            username=x_user_username
        )
    
    # Fallback: Direct access (not via Kong) - validate token
    if not authorization:
        # Return None for internal service-to-service calls (orchestrator -> agent)
        # The endpoint should handle None appropriately
        return None
    
    # Import here to avoid circular dependency
    from auth import verify_token, get_current_user
    from fastapi.security import OAuth2PasswordBearer
    
    try:
        # Use existing get_current_user which handles everything
        token = authorization.replace("Bearer ", "")
        
        # Verify token to get payload
        payload = verify_token(token)
        
        # Return user with available fields
        # TokenPayload only has 'sub' (user_id), so we use that
        return User(
            user_id=payload.sub,
            email=f"{payload.sub}@aifactory.com",  # Fallback
            username=payload.sub
        )
    except HTTPException:
        raise
    except Exception as e:
        # For internal calls, return None instead of raising
        # This allows orchestrator to call agents without auth
        return None

