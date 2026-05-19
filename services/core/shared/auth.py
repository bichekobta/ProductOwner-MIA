"""Shared authentication module."""

import os
import sys
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Configuration
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours

# Load SECRET_KEY from Vault (with fallback to env var)
# NOTE: We use a lazy-loading pattern to avoid event loop conflicts with Uvicorn
_SECRET_KEY = None

def _load_secret_key():
    """Lazy-load SECRET_KEY from Vault on first access."""
    global _SECRET_KEY
    
    if _SECRET_KEY is not None:
        return _SECRET_KEY
    
    try:
        # Import vault_client dynamically
        try:
            from .vault_client import load_vault_secret
        except ImportError:
            from vault_client import load_vault_secret
        
        # Try to load from Vault
        try:
            _SECRET_KEY = asyncio.run(
                load_vault_secret(
                    "jwt_secret",
                    fallback_env_var="JWT_SECRET",
                    required=False
                )
            )
            if _SECRET_KEY:
                logger.info("✅ JWT_SECRET loaded from Vault")
        except RuntimeError:
            # Event loop already running, fall back to env var
            _SECRET_KEY = os.getenv("JWT_SECRET", "CHANGE_ME_IN_PRODUCTION")
            if _SECRET_KEY == "CHANGE_ME_IN_PRODUCTION":
                logger.warning("⚠️  Using default JWT_SECRET (INSECURE)")
            else:
                logger.info("✅ JWT_SECRET loaded from environment variable")
    except Exception as e:
        logger.error(f"❌ Error loading JWT_SECRET: {e}")
        _SECRET_KEY = os.getenv("JWT_SECRET", "CHANGE_ME_IN_PRODUCTION")
    
    return _SECRET_KEY

# Default SECRET_KEY (will be overridden)
SECRET_KEY = os.getenv("JWT_SECRET", "CHANGE_ME_IN_PRODUCTION")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


class TokenPayload(BaseModel):
    """JWT token payload."""
    sub: str  # user_id
    exp: datetime
    iat: datetime


class User(BaseModel):
    """User model."""
    user_id: str
    email: str
    is_active: bool = True


def hash_password(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.utcnow()
    }
    
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> TokenPayload:
    """Verify and decode JWT token."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return TokenPayload(**payload)
    
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    """Get current authenticated user."""
    token_payload = verify_token(token)
    
    # Import here to avoid circular dependency
    import os
    import psycopg2
    from psycopg2.extras import RealDictCursor
    
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:password@postgres:5432/ai_factory"
    )
    
    try:
        with psycopg2.connect(DATABASE_URL) as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, email, is_active
                    FROM users
                    WHERE id::text = %s
                """, (token_payload.sub,))
                
                db_user = cur.fetchone()
                
                if not db_user:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="User not found",
                        headers={"WWW-Authenticate": "Bearer"},
                    )
                
                return User(
                    user_id=str(db_user["id"]),
                    email=db_user["email"],
                    is_active=db_user["is_active"]
                )
    except psycopg2.Error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )


# Optional: Dependency for active users only
async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)]
) -> User:
    """Get current active user."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

