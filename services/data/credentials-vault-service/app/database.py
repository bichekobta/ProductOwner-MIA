"""
Database module for Credentials Vault Service.

Handles PostgreSQL connection and schema initialization.
"""

import logging
import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

logger = logging.getLogger(__name__)

# Database connection
DATABASE_URL = os.getenv("VAULT_DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("VAULT_DATABASE_URL environment variable is required")

engine: Engine = create_engine(DATABASE_URL, future=True, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Schema initialization statements
SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS mcp_credentials (
        -- Identificadores
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        credential_type VARCHAR(50) NOT NULL,
        
        -- Asociación (opcional - puede ser global, por proyecto, o por usuario)
        project_id UUID,
        user_id UUID,
        
        -- Metadata visible (no encriptado)
        name VARCHAR(255) NOT NULL,
        description TEXT,
        
        -- Credenciales encriptadas (AES-256-GCM)
        encrypted_url TEXT,
        encrypted_username TEXT,
        encrypted_token TEXT,
        encrypted_metadata TEXT,
        
        -- Estado y control
        is_active BOOLEAN DEFAULT TRUE,
        expires_at TIMESTAMPTZ,
        
        -- Auditoría
        created_at TIMESTAMPTZ DEFAULT NOW(),
        updated_at TIMESTAMPTZ DEFAULT NOW(),
        created_by UUID,
        
        -- Constraints
        CONSTRAINT valid_credential_type CHECK (
            credential_type IN ('jira', 'confluence', 'github', 'bitbucket')
        )
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_mcp_credentials_project 
    ON mcp_credentials(project_id) WHERE project_id IS NOT NULL;
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_mcp_credentials_user 
    ON mcp_credentials(user_id) WHERE user_id IS NOT NULL;
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_mcp_credentials_type 
    ON mcp_credentials(credential_type);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_mcp_credentials_active 
    ON mcp_credentials(is_active) WHERE is_active = TRUE;
    """,
    """
    CREATE TABLE IF NOT EXISTS credential_access_logs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        
        -- Referencia a la credencial accedida
        credential_id UUID NOT NULL REFERENCES mcp_credentials(id) ON DELETE CASCADE,
        
        -- Contexto del acceso
        accessed_by UUID,
        service_name VARCHAR(100),
        access_type VARCHAR(50) NOT NULL,
        
        -- Metadata de la solicitud
        ip_address INET,
        user_agent TEXT,
        request_id UUID,
        
        -- Resultado
        accessed_at TIMESTAMPTZ DEFAULT NOW(),
        success BOOLEAN DEFAULT TRUE,
        error_message TEXT,
        
        -- Metadata adicional
        metadata JSONB DEFAULT '{}'
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_access_logs_credential 
    ON credential_access_logs(credential_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_access_logs_accessed_at 
    ON credential_access_logs(accessed_at DESC);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_access_logs_user 
    ON credential_access_logs(accessed_by) WHERE accessed_by IS NOT NULL;
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_access_logs_service 
    ON credential_access_logs(service_name);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_access_logs_success 
    ON credential_access_logs(success) WHERE success = FALSE;
    """,
]


def init_database():
    """Initialize database schema."""
    logger.info("Initializing credentials vault database schema...")
    
    with engine.begin() as conn:
        for statement in SCHEMA_STATEMENTS:
            try:
                conn.execute(text(statement))
                logger.debug(f"Executed schema statement: {statement[:50]}...")
            except Exception as e:
                logger.warning(f"Schema statement may have failed (table might exist): {e}")
    
    logger.info("Database schema initialized successfully")


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Dependency for getting database session.
    
    Usage:
        with get_db() as db:
            # Use db session
            pass
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db_session() -> Session:
    """
    Get a database session (for use in FastAPI dependencies).
    
    Returns:
        Session: SQLAlchemy session
    """
    return SessionLocal()

