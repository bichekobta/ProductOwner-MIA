"""Authentication routes."""

from datetime import timedelta
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr

# Import from shared library
import sys
sys.path.append('/app/shared')
from auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
    User,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

# Import database operations
from app.db import (
    get_user_by_email,
    get_user_by_id,
    create_user,
    assign_role_to_user,
    list_users,
    list_roles,
)

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class TokenResponse(BaseModel):
    """Token response."""
    access_token: str
    token_type: str
    expires_in: int


class RegisterRequest(BaseModel):
    """Registration request."""
    email: EmailStr
    password: str


class RegisterResponse(BaseModel):
    """Registration response."""
    user_id: str
    email: str
    message: str


class LoginRequest(BaseModel):
    """Login request - accepts JSON format."""
    user: str  # Email or username
    password: str


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Login endpoint - Authenticate with email and password (JSON format)."""
    # Get user from database (request.user contains the email)
    user = get_user_by_email(request.user)
    
    if not user or not verify_password(request.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    # Create JWT token
    access_token = create_access_token(
        user_id=str(user["id"]),
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest):
    """Register new user."""
    # Check if user already exists
    existing_user = get_user_by_email(request.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_pwd = hash_password(request.password)
    user = create_user(
        email=request.email,
        hashed_password=hashed_pwd,
        full_name=None
    )
    
    # Assign default 'viewer' role
    assign_role_to_user(str(user["id"]), "viewer")
    
    return RegisterResponse(
        user_id=str(user["id"]),
        email=user["email"],
        message="User registered successfully"
    )


@router.get("/me", response_model=User)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    """Get current user info."""
    return current_user


@router.post("/logout")
async def logout():
    """Logout endpoint (stateless JWT, client-side only)."""
    return {"message": "Logged out successfully. Please delete your token."}

