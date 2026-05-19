"""Session management with Redis."""

import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

import redis
from pydantic import BaseModel


class Session(BaseModel):
    """Session model."""
    session_id: str
    user_id: str
    created_at: datetime
    last_activity: datetime
    metadata: Dict[str, Any] = {}


class SessionManager:
    """Manage user sessions in Redis."""
    
    def __init__(self, redis_url: str = "redis://redis:6379/0"):
        """Initialize session manager."""
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.session_ttl = 86400  # 24 hours
    
    def create_session(self, user_id: str, metadata: Optional[Dict] = None) -> Session:
        """Create new session."""
        session_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            created_at=now,
            last_activity=now,
            metadata=metadata or {}
        )
        
        # Store in Redis
        key = f"session:{session_id}"
        self.redis_client.setex(
            key,
            self.session_ttl,
            session.model_dump_json()
        )
        
        # Index by user
        user_key = f"user_sessions:{user_id}"
        self.redis_client.sadd(user_key, session_id)
        self.redis_client.expire(user_key, self.session_ttl)
        
        return session
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """Get session by ID."""
        key = f"session:{session_id}"
        data = self.redis_client.get(key)
        
        if not data:
            return None
        
        session = Session.model_validate_json(data)
        
        # Update last activity
        session.last_activity = datetime.utcnow()
        self.redis_client.setex(key, self.session_ttl, session.model_dump_json())
        
        return session
    
    def delete_session(self, session_id: str) -> bool:
        """Delete session."""
        key = f"session:{session_id}"
        
        # Get session to find user_id
        data = self.redis_client.get(key)
        if data:
            session = Session.model_validate_json(data)
            user_key = f"user_sessions:{session.user_id}"
            self.redis_client.srem(user_key, session_id)
        
        return self.redis_client.delete(key) > 0
    
    def get_user_sessions(self, user_id: str) -> list[Session]:
        """Get all sessions for a user."""
        user_key = f"user_sessions:{user_id}"
        session_ids = self.redis_client.smembers(user_key)
        
        sessions = []
        for session_id in session_ids:
            session = self.get_session(session_id)
            if session:
                sessions.append(session)
        
        return sessions
    
    def health_check(self) -> bool:
        """Check Redis connectivity."""
        try:
            return self.redis_client.ping()
        except Exception:
            return False

