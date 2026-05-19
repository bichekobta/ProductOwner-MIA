"""
Endpoints module - Extracted from main.py.

This module contains all HTTP endpoints organized by functionality:
- health: Health check endpoints
- tasks: Task dispatch endpoints
- mcp: MCP (Model Context Protocol) endpoints
- config: Configuration endpoints
- sessions: Session management endpoints
- stream: SSE streaming endpoints

Each module maintains EXACT same behavior as original main.py.
NO functionality changes - just reorganization.
"""

from .config import router as config_router
from .health import router as health_router
from .health import startup_event
from .mcp import router as mcp_router
from .messages import router as messages_router
from .sessions import router as sessions_router
from .stream import router as stream_router
from .tasks import router as tasks_router
from .user_sessions import router as user_sessions_router

__all__ = [
    "config_router",
    "health_router",
    "mcp_router",
    "messages_router",
    "sessions_router",
    "stream_router",
    "tasks_router",
    "user_sessions_router",
    "startup_event",
]
