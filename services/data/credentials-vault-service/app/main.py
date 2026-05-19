"""
Credentials Vault Service - Main FastAPI application.

Secure credential management for MCP integrations (Jira, Confluence, GitHub).
"""

import os
import logging

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    try:
        import debugpy
        debug_port = int(os.getenv("DEBUGPY_PORT", "5690"))
        debugpy.listen(("0.0.0.0", debug_port))
        print(f"🐛 [CREDENTIALS-VAULT] Debugpy listening on port {debug_port}")
    except ImportError:
        print("⚠️ [CREDENTIALS-VAULT] debugpy not installed, skipping debug setup")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_database
from .routes import credentials, mcp_configs, audit

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Credentials Vault Service",
    description="Secure credential management for MCP integrations",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Configurar orígenes permitidos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database schema on startup."""
    logger.info("🚀 Credentials Vault Service starting...")
    try:
        init_database()
        logger.info("✅ Database schema initialized")
    except Exception as e:
        logger.error(f"❌ Failed to initialize database: {e}", exc_info=True)
        raise

# Health check endpoint
@app.get("/healthz")
async def healthcheck():
    """Readiness probe for container orchestrators."""
    return {"status": "ok", "service": "credentials-vault"}

@app.get("/health")
async def health():
    """Detailed health check."""
    return {
        "status": "healthy",
        "service": "credentials-vault",
        "version": "1.0.0"
    }

# Include routers
app.include_router(credentials.router)
app.include_router(mcp_configs.router)
app.include_router(audit.router)

logger.info("✅ Credentials Vault Service ready")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("VAULT_SERVICE_PORT", "8210"))
    uvicorn.run(app, host="0.0.0.0", port=port)

