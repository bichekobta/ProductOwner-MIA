"""Test auth module."""

import pytest
from datetime import timedelta
from jose import jwt

import sys
sys.path.append('services/core/shared')
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    verify_token,
    SECRET_KEY,
    ALGORITHM
)


def test_hash_password():
    """Test password hashing."""
    password = "test123"
    hashed = hash_password(password)
    
    assert hashed != password
    assert len(hashed) > 50


def test_verify_password():
    """Test password verification."""
    password = "test123"
    hashed = hash_password(password)
    
    assert verify_password(password, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_create_access_token():
    """Test JWT token creation."""
    user_id = "test_user"
    token = create_access_token(user_id)
    
    # Decode without verification to check payload
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    
    assert payload["sub"] == user_id
    assert "exp" in payload
    assert "iat" in payload


def test_verify_token_valid():
    """Test token verification with valid token."""
    user_id = "test_user"
    token = create_access_token(user_id)
    
    token_payload = verify_token(token)
    
    assert token_payload.sub == user_id


def test_verify_token_invalid():
    """Test token verification with invalid token."""
    from fastapi import HTTPException
    
    with pytest.raises(HTTPException) as exc_info:
        verify_token("invalid_token")
    
    assert exc_info.value.status_code == 401


def test_verify_token_expired():
    """Test token verification with expired token."""
    from fastapi import HTTPException
    
    user_id = "test_user"
    token = create_access_token(user_id, expires_delta=timedelta(seconds=-10))
    
    with pytest.raises(HTTPException) as exc_info:
        verify_token(token)
    
    assert exc_info.value.status_code == 401

