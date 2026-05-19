"""PostgreSQL-backed catalog and conversation service for IA-Factory.

This service exposes REST endpoints to manage projects, conversations, chat
messages, document metadata, chunk lineage (mapped to Qdrant), and audit events.
Vectors and document blobs live outside the database (Qdrant / MinIO).
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import time
import unicodedata
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Literal
from urllib.parse import urlparse

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5681"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [STORAGE-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

import httpx
from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from langchain_community.chat_message_histories import PostgresChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from minio import Minio
from minio.commonconfig import ENABLED
from minio.error import S3Error
from minio.versioningconfig import VersioningConfig
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.exc import IntegrityError, OperationalError


DATABASE_URL = os.getenv("STORAGE_DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("STORAGE_DATABASE_URL environment variable is required")

engine: Engine = create_engine(DATABASE_URL, future=True, pool_pre_ping=True)

logger = logging.getLogger(__name__)

MINIO_ENDPOINT_ENV = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
parsed_endpoint = urlparse(MINIO_ENDPOINT_ENV if "://" in MINIO_ENDPOINT_ENV else f"http://{MINIO_ENDPOINT_ENV}")
endpoint_host = parsed_endpoint.netloc or parsed_endpoint.path or parsed_endpoint.hostname
if parsed_endpoint.port and ":" not in endpoint_host:
    endpoint_host = f"{parsed_endpoint.hostname}:{parsed_endpoint.port}"
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY")
if not MINIO_ACCESS_KEY or not MINIO_SECRET_KEY:
    raise RuntimeError("MINIO_ACCESS_KEY and MINIO_SECRET_KEY must be set")
secure_override = os.getenv("MINIO_SECURE")
secure_default = parsed_endpoint.scheme == "https"
MINIO_SECURE = secure_override.lower() == "true" if secure_override else secure_default
minio_client = Minio(
    endpoint_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
)
MINIO_BUCKET_PREFIX = os.getenv("MINIO_BUCKET_PREFIX", "proj-")
MINIO_TEMPLATES_BUCKET = os.getenv("MINIO_TEMPLATES_BUCKET", "iaf-templates")
ALLOWED_TEMPLATE_AGENTS = {"Owner", "Architect", "Developer"}

# Qdrant configuration
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

GLOBAL_TEMPLATE_FILES: Dict[str, str] = {
    "templates/Owner/default.txt": """# Plantilla de Documento - Owner

## Contexto del Proyecto
- Nombre del proyecto:
- Stakeholders clave:
- Visión resumida:

## Objetivos de Negocio
1. 
2. 
3. 

## Requerimientos Funcionales
- RF-01:
- RF-02:

## Requerimientos No Funcionales
- RNF-01 (Disponibilidad, Desempeño, Seguridad, etc.)

## Riesgos y Suposiciones
- Riesgo:
- Mitigación:

## Próximos Pasos
- Acción responsable/fecha
""",
    "templates/Architect/default.txt": """# Plantilla de Documento - Arquitecto

## Resumen Ejecutivo
- Propósito de la arquitectura:
- Contexto operativo:

## Vista de Solución
- Componentes principales
- Integraciones externas

## Decisiones de Arquitectura
- Decisión | Estado | Justificación

## Diagramas Requeridos
1. Arquitectura
2. Base de Datos
3. Secuencia
4. Componentes

## Consideraciones de Calidad
- Escalabilidad:
- Observabilidad:
- Seguridad:

## Recomendaciones
- Roadmap técnico:
- Riesgos técnicos:
""",
    "templates/Developer/default.txt": """# Plantilla de Documento - Desarrollador

## Resumen Técnico
- Alcance de desarrollo:
- Suposiciones clave:

## Diseño Detallado
- Módulo 1:
  - Descripción
  - Interfaces
- Módulo 2:

## Estrategia de Implementación
- Historias/PBIs:
- Dependencias:

## Plan de Pruebas
- Unitarias:
- Integración:
- E2E:

## Checklist de Entrega
- [ ] Código documentado
- [ ] Pipelines actualizados
- [ ] Métricas observabilidad
- [ ] Plan de despliegue validado
""",
}

LC_TABLE_NAME = os.getenv("STORAGE_LC_TABLE_NAME", "langchain_chat_history")

AGENT_KINDS = {"project_manager", "software_architect", "pm", "architect", "developer"}
MESSAGE_ROLES = {
    "user",
    "project_manager_agent",
    "software_architect_agent",
    "system",
}
DOC_STATUSES = {"draft", "in_review", "approved", "archived"}


SCHEMA_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS roles (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        name VARCHAR(50) UNIQUE NOT NULL,
        description TEXT,
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        email VARCHAR(255) UNIQUE NOT NULL,
        hashed_password TEXT NOT NULL,
        full_name VARCHAR(255),
        is_active BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMPTZ DEFAULT NOW(),
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
    """,
    """
    CREATE TABLE IF NOT EXISTS user_roles (
        user_id UUID REFERENCES users(id) ON DELETE CASCADE,
        role_id UUID REFERENCES roles(id) ON DELETE CASCADE,
        assigned_at TIMESTAMPTZ DEFAULT NOW(),
        PRIMARY KEY (user_id, role_id)
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_user_roles_user ON user_roles(user_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_user_roles_role ON user_roles(role_id);
    """,
    """
    DO $$
    BEGIN
        CREATE TYPE agent_kind AS ENUM ('project_manager', 'software_architect', 'pm', 'architect', 'developer');
    EXCEPTION WHEN duplicate_object THEN
        NULL;
    END $$;
    """,
    """
    DO $$
    BEGIN
        CREATE TYPE message_role AS ENUM (
            'user','project_manager_agent','software_architect_agent','system'
        );
    EXCEPTION WHEN duplicate_object THEN
        NULL;
    END $$;
    """,
    """
    DO $$
    BEGIN
        CREATE TYPE doc_status AS ENUM ('draft','in_review','approved','archived');
    EXCEPTION WHEN duplicate_object THEN
        NULL;
    END $$;
    """,
    """
    CREATE TABLE IF NOT EXISTS projects (
      id UUID PRIMARY KEY,
      code TEXT UNIQUE,
      name TEXT NOT NULL,
      description TEXT,
      created_by UUID NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'description'
        ) THEN
            ALTER TABLE projects ADD COLUMN description TEXT;
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'backlog'
        ) THEN
            ALTER TABLE projects ADD COLUMN backlog JSONB DEFAULT '{}';
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'diagrams'
        ) THEN
            ALTER TABLE projects ADD COLUMN diagrams JSONB DEFAULT '{}';
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'developer_workspace'
        ) THEN
            ALTER TABLE projects ADD COLUMN developer_workspace JSONB DEFAULT NULL;
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'jira_project_key'
        ) THEN
            ALTER TABLE projects ADD COLUMN jira_project_key VARCHAR(20);
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'confluence_space_key'
        ) THEN
            ALTER TABLE projects ADD COLUMN confluence_space_key VARCHAR(255);
        END IF;
    END $$;
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'projects' AND column_name = 'github_repo_url'
        ) THEN
            ALTER TABLE projects ADD COLUMN github_repo_url VARCHAR(500);
        END IF;
    END $$;
    """,
    """
    CREATE TABLE IF NOT EXISTS project_storage (
      project_id UUID PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
      minio_bucket TEXT NOT NULL,
      qdrant_collection TEXT NOT NULL,
      embedding_model TEXT NOT NULL DEFAULT 'local-emb-384',
      embedding_dim INT NOT NULL DEFAULT 384,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    DROP TABLE IF EXISTS project_sessions CASCADE;
    """,
    """
    CREATE TABLE project_sessions (
      session_id UUID PRIMARY KEY,
      project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      project_name TEXT NOT NULL,
      current_phase TEXT NOT NULL DEFAULT 'owner',
      status TEXT NOT NULL DEFAULT 'active',
      context JSONB DEFAULT '{}',
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
      updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS conversations (
      id TEXT PRIMARY KEY,
      project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      agent agent_kind NOT NULL,
      started_by UUID NOT NULL,
      started_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_conversations_project_agent
      ON conversations(project_id, agent);
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
      id UUID PRIMARY KEY,
      conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
      role message_role NOT NULL,
      content TEXT NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_messages_conv_created
      ON messages(conversation_id, created_at);
    """,
    """
    CREATE TABLE IF NOT EXISTS documents (
      id UUID PRIMARY KEY,
      project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      title TEXT NOT NULL,
      doc_type TEXT NOT NULL DEFAULT 'architecture_md',
      status doc_status NOT NULL DEFAULT 'draft',
      current_version INT NOT NULL DEFAULT 0,
      created_by UUID NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_documents_project
      ON documents(project_id);
    """,
    """
    CREATE TABLE IF NOT EXISTS document_versions (
      id UUID PRIMARY KEY,
      document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      version INT NOT NULL,
      storage_key TEXT NOT NULL,
      sha256 TEXT NOT NULL,
      size_bytes BIGINT NOT NULL,
      preview TEXT,
      created_by UUID NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
      UNIQUE(document_id, version)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS message_attachments (
      message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
      document_version_id UUID NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
      PRIMARY KEY (message_id, document_version_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS doc_chunks (
      id UUID PRIMARY KEY,
      project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      doc_version INT NOT NULL,
      chunk_id INT NOT NULL,
      token_count INT,
      section TEXT,
      qdrant_point_id TEXT NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
      UNIQUE(document_id, doc_version, chunk_id)
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_doc_chunks_project ON doc_chunks(project_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_doc_chunks_docver ON doc_chunks(document_id, doc_version);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_project_sessions_status
      ON project_sessions(status);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_project_sessions_project
      ON project_sessions(project_id);
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_events (
      id UUID PRIMARY KEY,
      project_id UUID,
      actor UUID,
      source TEXT,
      action TEXT NOT NULL,
      target_kind TEXT,
      target_id TEXT,
      details JSONB,
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE OR REPLACE VIEW pm_conversations_v AS
      SELECT * FROM conversations WHERE agent = 'project_manager';
    """,
    """
    CREATE OR REPLACE VIEW architect_conversations_v AS
      SELECT * FROM conversations WHERE agent = 'software_architect';
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_project_sessions_status
      ON project_sessions(status);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_project_sessions_project
      ON project_sessions(project_id);
    """,
    """
    INSERT INTO roles (name, description) VALUES
        ('admin', 'Administrador del sistema'),
        ('pm', 'Project Manager Officer'),
        ('architect', 'Software Architect'),
        ('developer', 'Developer'),
        ('viewer', 'Solo lectura')
    ON CONFLICT (name) DO NOTHING;
    """,
    """
    INSERT INTO users (email, hashed_password, full_name, is_active) VALUES
        ('admin@aifactory.com', '$2b$12$ysrhwmlsVS2lObHxHUYHie67dKGUBIKNAgUSj9S2piQXXQzuXlHZa', 'Administrador', TRUE),
        ('usuario1@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 1', TRUE),
        ('usuario2@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 2', TRUE),
        ('usuario3@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 3', TRUE),
        ('usuario4@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 4', TRUE),
        ('usuario5@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 5', TRUE),
        ('usuario6@iafactory.com', '$2b$12$nXxOGryEU.uZOyBT1QIbAuHRgzyi/yVawyAMM2RAHhw95M7BAaFFy', 'Usuario 6', TRUE)
    ON CONFLICT (email) DO NOTHING;
    """,
    """
    INSERT INTO user_roles (user_id, role_id)
    SELECT u.id, r.id FROM users u, roles r
    WHERE u.email = 'admin@aifactory.com' AND r.name = 'admin'
    ON CONFLICT DO NOTHING;
    """,
    """
    INSERT INTO user_roles (user_id, role_id)
    SELECT u.id, r.id FROM users u, roles r
    WHERE u.email IN ('usuario1@iafactory.com', 'usuario2@iafactory.com', 'usuario3@iafactory.com', 
                      'usuario4@iafactory.com', 'usuario5@iafactory.com', 'usuario6@iafactory.com') 
    AND r.name = 'viewer'
    ON CONFLICT DO NOTHING;
    """,
]


app = FastAPI(title="IA-Factory Storage Service", version="v1")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return safe 422 responses even when the request body has binary data."""

    def _sanitize(value: Any) -> Any:
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        if isinstance(value, list):
            return [_sanitize(v) for v in value]
        if isinstance(value, dict):
            return {k: _sanitize(v) for k, v in value.items()}
        return value

    safe_errors = _sanitize(exc.errors())
    return JSONResponse(status_code=422, content={"detail": safe_errors})


def _initialize_schema() -> None:
    retries = int(os.getenv("POSTGRES_INIT_RETRIES", "10"))
    delay = float(os.getenv("POSTGRES_INIT_DELAY", "2"))
    for attempt in range(1, retries + 1):
        try:
            with engine.begin() as conn:
                for statement in SCHEMA_STATEMENTS:
                    conn.execute(text(statement))
            return
        except OperationalError as exc:
            if attempt == retries:
                raise
            logger.warning(
                "Postgres not ready (attempt %s/%s): %s", attempt, retries, exc
            )
            time.sleep(delay)


def _row_to_dict(row: RowMapping) -> Dict[str, Any]:
    data: Dict[str, Any] = dict(row)
    for key, value in list(data.items()):
        if isinstance(value, uuid.UUID):
            data[key] = str(value)
        elif isinstance(value, datetime):
            data[key] = value.isoformat()
    return data


class ProjectCreate(BaseModel):
    name: str
    code: Optional[str] = None
    description: Optional[str] = None
    created_by: uuid.UUID




def _project_exists(project_id: uuid.UUID) -> bool:
    with engine.begin() as conn:
        return conn.execute(text("SELECT 1 FROM projects WHERE id = :id"), {"id": project_id}).scalar() is not None


def _document_row(document_id: uuid.UUID) -> Optional[RowMapping]:
    with engine.begin() as conn:
        return conn.execute(text("SELECT * FROM documents WHERE id = :id"), {"id": document_id}).mappings().first()


def _bucket_name(project_id: uuid.UUID) -> str:
    return f"{MINIO_BUCKET_PREFIX}{project_id}"


def ensure_bucket(project_id: uuid.UUID) -> str:
    bucket = _bucket_name(project_id)
    try:
        if not minio_client.bucket_exists(bucket):
            minio_client.make_bucket(bucket)
            logger.info("Created MinIO bucket %s", bucket)
        minio_client.set_bucket_versioning(bucket, VersioningConfig(ENABLED))
    except S3Error as exc:  # pragma: no cover - depends on external service
        logger.error("Failed to ensure MinIO bucket %s: %s", bucket, exc)
        raise
    return bucket


def ensure_templates_bucket() -> str:
    bucket = MINIO_TEMPLATES_BUCKET
    try:
        if not minio_client.bucket_exists(bucket):
            minio_client.make_bucket(bucket)
            logger.info("Created MinIO templates bucket %s", bucket)
        minio_client.set_bucket_versioning(bucket, VersioningConfig(ENABLED))
    except S3Error as exc:  # pragma: no cover - depends on external service
        logger.error("Failed to ensure templates bucket %s: %s", bucket, exc)
        raise
    return bucket


def _sanitize_filename(filename: str) -> str:
    sanitized = filename.replace(" ", "_").replace("/", "_").replace("\\", "_")
    return sanitized or "artifact"


def bootstrap_global_templates() -> None:
    """Ensure templates bucket/folders/files exist on service startup."""
    try:
        bucket = ensure_templates_bucket()
        created = 0
        skipped = 0
        for object_name, content in GLOBAL_TEMPLATE_FILES.items():
            try:
                minio_client.stat_object(bucket, object_name)
                skipped += 1
                continue
            except S3Error as exc:
                if exc.code not in {"NoSuchKey", "NoSuchObject"}:
                    raise
            data = content.strip().encode("utf-8") + b"\n"
            minio_client.put_object(
                bucket,
                object_name,
                io.BytesIO(data),
                length=len(data),
                content_type="text/plain",
            )
            created += 1
        logger.info(
            "Global templates ready | bucket=%s | created=%d | skipped=%d",
            bucket,
            created,
            skipped,
        )
    except Exception as exc:  # pragma: no cover - best-effort bootstrap
        logger.warning("Failed to bootstrap global templates: %s", exc)


bootstrap_global_templates()


def ensure_project_folders(project_id: uuid.UUID) -> Dict[str, Any]:
    """
    Ensure the base folder structure exists for a project inside its MinIO bucket.

    Creates the following prefixes (idempotent):
      - <project_id>/
      - <project_id>/Owner/
      - <project_id>/Architect/
      - <project_id>/Developer/
    """
    bucket = ensure_bucket(project_id)
    base_prefix = f"{project_id}/"
    folder_names = ["Owner", "Architect", "Developer"]
    prefixes = [base_prefix] + [f"{base_prefix}{name}/" for name in folder_names]

    for prefix in prefixes:
        normalized_prefix = prefix if prefix.endswith("/") else f"{prefix}/"
        # Represent folders in S3-compatible storage by creating empty objects
        data_stream = io.BytesIO(b"")
        try:
            minio_client.put_object(
                bucket,
                normalized_prefix,
                data_stream,
                length=0,
                content_type="application/x-directory",
            )
        except S3Error as exc:
            logger.error(
                "Failed to ensure folder %s in bucket %s: %s",
                normalized_prefix,
                bucket,
                exc,
            )
            raise

    logger.info(
        "Ensured base folder structure for project %s | bucket=%s | folders=%s",
        project_id,
        bucket,
        prefixes,
    )
    return {"bucket": bucket, "folders": prefixes}


class ProjectStorageUpsert(BaseModel):
    minio_bucket: Optional[str] = None
    qdrant_collection: Optional[str] = None
    embedding_model: Optional[str] = Field(default="local-emb-384")
    embedding_dim: Optional[int] = Field(default=384)


class ConversationCreate(BaseModel):
    agent: str
    started_by: uuid.UUID
    id: Optional[str] = None  # Opcional: si se proporciona, se usa como conversation_id (soporta formato compuesto)


class MessageCreate(BaseModel):
    role: str
    content: str


class DocumentCreate(BaseModel):
    title: str
    doc_type: Optional[str] = Field(default="architecture_md")
    status: Optional[str] = Field(default="draft")
    created_by: uuid.UUID


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None


class DocumentVersionCreate(BaseModel):
    version: Optional[int] = None
    storage_key: Optional[str] = None
    sha256: Optional[str] = None
    size_bytes: Optional[int] = None
    preview: Optional[str] = None
    content: str
    created_by: uuid.UUID


class MessageAttachmentCreate(BaseModel):
    document_version_id: uuid.UUID


class DocChunkCreate(BaseModel):
    project_id: uuid.UUID
    doc_version: int
    chunk_id: int
    token_count: Optional[int] = None
    section: Optional[str] = None
    qdrant_point_id: str


class DocChunkBatch(BaseModel):
    chunks: List[DocChunkCreate]


class AuditEventCreate(BaseModel):
    project_id: Optional[uuid.UUID] = None
    actor: Optional[uuid.UUID] = None
    source: Optional[str] = None
    action: str
    target_kind: Optional[str] = None
    target_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


@app.on_event("startup")
async def on_startup() -> None:
    _initialize_schema()


@app.get("/healthz")
async def healthcheck() -> Dict[str, str]:
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT 1"))
        status = "ok"
    except Exception:  # pragma: no cover - defensive
        status = "degraded"
    return {"status": status}


def _generate_jira_key(project_name: str = None, attempt: int = 1) -> str:
    """Generate a unique Jira project key (2-10 uppercase alphanumeric).
    
    Jira keys must be:
    - 2-10 characters
    - Uppercase letters and numbers
    - Cannot contain spaces or special characters
    
    Strategy:
    1. Try to use first letters of project name words
    2. If that fails or is too short, use UUID hash
    3. Append attempt number if needed for retry
    """
    if project_name and project_name.strip():
        # Extract first letter of each word
        words = project_name.split()
        base_key = ''.join(word[0].upper() for word in words if word)
        
        # Validate length (2-10 chars)
        if 2 <= len(base_key) <= 10 and base_key.isalnum():
            if attempt == 1:
                return base_key
            else:
                # Append attempt number if retrying
                candidate = f"{base_key}{attempt}"
                if len(candidate) <= 10:
                    return candidate
    
    # Fallback: Use hash of project ID
    hash_val = hashlib.md5(str(uuid.uuid4()).encode()).hexdigest()[:8].upper()
    return hash_val


@app.post("/v1/projects")
async def create_project(payload: ProjectCreate) -> Dict[str, Any]:
    project_id = uuid.uuid4()
    
    # Generate unique Jira key if not provided
    project_code = payload.code
    if not project_code:
        project_code = _generate_jira_key(payload.name)
        logger.info(f"Generated Jira key for project '{payload.name}': {project_code}")
    
    stmt = text(
        """
        INSERT INTO projects (id, code, name, description, created_by)
        VALUES (:id, :code, :name, :description, :created_by)
        RETURNING *
        """
    )
    try:
        with engine.begin() as conn:
            row = conn.execute(
                stmt,
                {
                    "id": project_id,
                    "code": project_code,
                    "name": payload.name,
                    "description": payload.description,
                    "created_by": payload.created_by,
                },
            ).mappings().one()
    except IntegrityError as exc:
        # If code already exists, try generating a new one with retry
        if "code" in str(exc).lower():
            logger.warning(f"Project code '{project_code}' already exists, generating alternative...")
            # Try up to 3 times with different codes
            for attempt in range(2, 5):
                alternative_code = _generate_jira_key(payload.name, attempt)
                try:
                    with engine.begin() as conn:
                        row = conn.execute(
                            stmt,
                            {
                                "id": project_id,
                                "code": alternative_code,
                                "name": payload.name,
                                "description": payload.description,
                                "created_by": payload.created_by,
                            },
                        ).mappings().one()
                    logger.info(f"✅ Project created with alternative code: {alternative_code}")
                    break
                except IntegrityError:
                    continue
            else:
                # All retries failed
                raise HTTPException(
                    status_code=409, 
                    detail=f"Could not generate unique project code. Please try again or specify a unique code."
                ) from exc
        else:
            raise HTTPException(status_code=409, detail="Project creation failed") from exc
    try:
        ensure_bucket(row["id"])
    except S3Error as exc:
        raise HTTPException(status_code=502, detail=f"Failed to prepare project bucket: {exc}") from exc
    return _row_to_dict(row)


async def _delete_jira_project(jira_key: str) -> bool:
    """Delete Jira project via MCP hub.
    
    Returns:
        bool: True if deleted successfully, False if failed
    """
    try:
        mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "delete_jira_project",
                    "arguments": {"key": jira_key}
                }
            )
            response.raise_for_status()
            result = response.json()
            # Check if the tool returned success
            if result.get("success"):
                logger.info(f"✅ Deleted Jira project: {jira_key}")
                return True
            else:
                error_msg = result.get("error", "Unknown error")
                logger.warning(f"⚠️  Failed to delete Jira project {jira_key}: {error_msg}")
                return False
    except Exception as e:
        logger.warning(f"⚠️  Failed to delete Jira project {jira_key}: {e}")
        return False


async def _delete_confluence_space(space_key: str) -> bool:
    """Delete Confluence space via MCP hub.
    
    Returns:
        bool: True if deleted successfully, False if failed
    """
    try:
        mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "delete_confluence_space",
                    "arguments": {"key": space_key}
                }
            )
            response.raise_for_status()
            result = response.json()
            # Check if the tool returned success
            if result.get("success"):
                logger.info(f"✅ Deleted Confluence space: {space_key}")
                return True
            else:
                error_msg = result.get("error", "Unknown error")
                logger.warning(f"⚠️  Failed to delete Confluence space {space_key}: {error_msg}")
                return False
    except Exception as e:
        logger.warning(f"⚠️  Failed to delete Confluence space {space_key}: {e}")
        return False


async def _delete_github_repo(repo_url: str) -> bool:
    """Delete GitHub repository via MCP hub.
    
    Returns:
        bool: True if deleted successfully, False if failed
    """
    try:
        mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "delete_github_repo",
                    "arguments": {"repo_url": repo_url}
                }
            )
            response.raise_for_status()
            result = response.json()
            # Check if the tool returned success
            if result.get("success"):
                logger.info(f"✅ Deleted GitHub repo: {repo_url}")
                return True
            else:
                error_msg = result.get("error", "Unknown error")
                logger.warning(f"⚠️  Failed to delete GitHub repo {repo_url}: {error_msg}")
                return False
    except Exception as e:
        logger.warning(f"⚠️  Failed to delete GitHub repo {repo_url}: {e}")
        return False


@app.get("/v1/projects")
async def list_projects(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    List projects. If user_id is provided, only return projects created by that user.
    If user_id is not provided, return all projects (for admin/backward compatibility).
    """
    logger.info(f"📋 Listing projects - user_id parameter: {user_id}")
    if user_id:
        stmt = text("SELECT * FROM projects WHERE created_by = :user_id ORDER BY created_at DESC")
        with engine.begin() as conn:
            rows = conn.execute(stmt, {"user_id": user_id}).mappings().all()
        logger.info(f"✅ Found {len(rows)} projects for user {user_id}")
    else:
        stmt = text("SELECT * FROM projects ORDER BY created_at DESC")
        with engine.begin() as conn:
            rows = conn.execute(stmt).mappings().all()
        logger.info(f"✅ Found {len(rows)} total projects (no filter)")
    return [_row_to_dict(r) for r in rows]


@app.get("/v1/projects/{project_id}")
async def get_project(project_id: uuid.UUID) -> Dict[str, Any]:
    stmt = text("SELECT * FROM projects WHERE id = :id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"id": project_id}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    return _row_to_dict(row)


@app.delete("/v1/projects/{project_id}")
async def delete_project(project_id: uuid.UUID) -> Dict[str, Any]:
    """
    Delete a project and all related data (cascade delete).
    
    This endpoint performs a complete cascade deletion:
    1. Deletes Jira project (if created)
    2. Deletes Confluence space (if created)
    3. Deletes GitHub repository (if created)
    4. Deletes Qdrant collection(s) associated with the project
    5. Deletes MinIO bucket and all objects
    6. Deletes project from database (cascade deletes related records)
    """
    deletion_errors = []
    deletion_summary = {
        "jira": False,
        "confluence": False,
        "github": False,
        "qdrant": False,
        "minio": False,
        "database": False
    }
    
    # Verificar que el proyecto existe
    stmt = text("SELECT * FROM projects WHERE id = :id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"id": project_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")
    
    # 0. Eliminar integraciones externas (Jira, Confluence, GitHub)
    jira_key = row.get("jira_project_key")
    confluence_key = row.get("confluence_space_key")
    github_url = row.get("github_repo_url")
    
    if jira_key:
        deletion_summary["jira"] = await _delete_jira_project(jira_key)
    
    if confluence_key:
        deletion_summary["confluence"] = await _delete_confluence_space(confluence_key)
    
    if github_url:
        deletion_summary["github"] = await _delete_github_repo(github_url)
    
    # 1. Obtener información de storage (Qdrant collection y MinIO bucket)
    project_storage_stmt = text("SELECT * FROM project_storage WHERE project_id = :project_id")
    with engine.begin() as conn:
        storage_row = conn.execute(project_storage_stmt, {"project_id": project_id}).mappings().first()
    
    # 2. Eliminar colección(es) de Qdrant
    try:
        qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY if QDRANT_API_KEY else None)
        
        # Intentar eliminar colecciones en ambos formatos posibles
        collection_names_to_try = []
        if storage_row:
            collection_name = storage_row.get("qdrant_collection")
            if collection_name:
                collection_names_to_try.append(collection_name)
        
        # Agregar formatos estándar
        collection_names_to_try.extend([
            f"project-{project_id}",
            f"proj-{project_id}",
        ])
        
        # Eliminar colecciones únicas (sin duplicados)
        for collection_name in set(collection_names_to_try):
            try:
                # Intentar eliminar (mejor que checks previos)
                qdrant_client.delete_collection(collection_name=collection_name)
                logger.info("✅ Deleted Qdrant collection: %s", collection_name)
                deletion_summary["qdrant"] = True
            except Exception as exc:
                error_str = str(exc).lower()
                # Ignorar si colección no existe
                if "not found" not in error_str and "doesn't exist" not in error_str:
                    error_msg = f"Failed to delete Qdrant collection '{collection_name}': {str(exc)}"
                    logger.warning("⚠️ %s", error_msg)
                    deletion_errors.append(error_msg)
                else:
                    logger.debug("Qdrant collection does not exist: %s", collection_name)
    except Exception as exc:
        error_msg = f"Failed to connect to Qdrant or delete collections: {str(exc)}"
        logger.error("❌ %s", error_msg)
        deletion_errors.append(error_msg)
    
    # 3. Eliminar bucket de MinIO y todos sus objetos
    bucket_name = _bucket_name(project_id)
    try:
        if minio_client.bucket_exists(bucket_name):
            # Listar y eliminar todos los objetos del bucket
            objects_to_delete = minio_client.list_objects(bucket_name, recursive=True)
            object_count = 0
            for obj in objects_to_delete:
                try:
                    minio_client.remove_object(bucket_name, obj.object_name)
                    object_count += 1
                except S3Error as exc:
                    error_msg = f"Failed to delete MinIO object '{obj.object_name}': {str(exc)}"
                    logger.warning("⚠️ %s", error_msg)
                    deletion_errors.append(error_msg)
            
            logger.info("✅ Deleted %d objects from MinIO bucket: %s", object_count, bucket_name)
            
            # Eliminar el bucket (debe estar vacío)
            try:
                minio_client.remove_bucket(bucket_name)
                logger.info("✅ Deleted MinIO bucket: %s", bucket_name)
            except S3Error as exc:
                # Si el bucket no está vacío, intentar eliminar objetos con versionado
                error_str = str(exc).lower()
                if "bucket not empty" in error_str or "not empty" in error_str:
                    logger.warning("⚠️ Bucket not empty, attempting to delete all versions...")
                    try:
                        # Eliminar todas las versiones de objetos
                        from minio.deleteobjects import DeleteObject
                        # Listar objetos con versiones
                        delete_object_list = []
                        for obj in minio_client.list_objects(bucket_name, recursive=True, include_version=True):
                            delete_object_list.append(DeleteObject(obj.object_name, version_id=obj.version_id if hasattr(obj, 'version_id') else None))
                        
                        if delete_object_list:
                            errors = minio_client.remove_objects(bucket_name, delete_object_list)
                            for error in errors:
                                logger.warning("⚠️ Error deleting object version: %s", error)
                        
                        # Intentar eliminar el bucket nuevamente
                        minio_client.remove_bucket(bucket_name)
                        logger.info("✅ Deleted MinIO bucket after version cleanup: %s", bucket_name)
                    except Exception as cleanup_exc:
                        error_msg = f"Failed to delete MinIO bucket '{bucket_name}' (version cleanup failed): {str(cleanup_exc)}"
                        logger.error("❌ %s", error_msg)
                        deletion_errors.append(error_msg)
                else:
                    error_msg = f"Failed to delete MinIO bucket '{bucket_name}': {str(exc)}"
                    logger.error("❌ %s", error_msg)
                    deletion_errors.append(error_msg)
        else:
            logger.debug("MinIO bucket does not exist: %s", bucket_name)
    except Exception as exc:
        error_msg = f"Failed to delete MinIO bucket '{bucket_name}': {str(exc)}"
        logger.error("❌ %s", error_msg)
        deletion_errors.append(error_msg)
    
    if storage_row or bucket_name:
        deletion_summary["minio"] = True
    
    # 4. Eliminar el proyecto de la base de datos (las foreign keys con ON DELETE CASCADE eliminarán los datos relacionados)
    try:
        with engine.begin() as conn:
            delete_stmt = text("DELETE FROM projects WHERE id = :id")
            conn.execute(delete_stmt, {"id": project_id})
            conn.commit()
        logger.info("✅ Deleted project from database: %s", project_id)
        deletion_summary["database"] = True
    except Exception as exc:
        error_msg = f"Failed to delete project from database: {str(exc)}"
        logger.error("❌ %s", error_msg)
        deletion_errors.append(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)
    
    # Preparar respuesta
    response = {
        "message": "Project deleted successfully",
        "project_id": str(project_id),
        "deleted": deletion_summary
    }
    
    if deletion_errors:
        response["warnings"] = deletion_errors
        response["message"] = "Project deleted with some warnings (check warnings field)"
        logger.warning("⚠️ Project deletion completed with %d warning(s)", len(deletion_errors))
    
    return response


@app.patch("/v1/projects/{project_id}")
async def update_project(project_id: uuid.UUID, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update project fields (including integration metadata for cascading deletes)."""
    # Verificar que el proyecto existe
    stmt = text("SELECT * FROM projects WHERE id = :id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"id": project_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Construir query de actualización dinámicamente
        updates = []
        params = {"id": project_id}
        
        # Campos permitidos (incluyendo integrations metadata)
        allowed_fields = {
            "name", "code", "description", "backlog", "diagrams", "developer_workspace",
            "jira_project_key", "confluence_space_key", "github_repo_url"
        }
        
        for field in allowed_fields:
            if field in payload:
                updates.append(f"{field} = :{field}")
                params[field] = payload[field]
        
        if not updates:
            raise HTTPException(status_code=400, detail="No fields to update")
        
        update_stmt = text(f"UPDATE projects SET {', '.join(updates)} WHERE id = :id RETURNING *")
        updated_row = conn.execute(update_stmt, params).mappings().one()
        conn.commit()
    
    return _row_to_dict(updated_row)


@app.get("/v1/project-sessions")
async def list_project_sessions(
    status: Optional[str] = Query(None, description="Filter by status: active, completed, failed"),
    project_id: Optional[str] = Query(None, description="Filter by project_id")
) -> List[Dict[str, Any]]:
    """List project sessions with optional filters."""
    query = "SELECT * FROM project_sessions WHERE 1=1"
    params = {}
    
    if status:
        query += " AND status = :status"
        params["status"] = status
    
    if project_id:
        query += " AND project_id = :project_id"
        params["project_id"] = project_id
    
    query += " ORDER BY created_at DESC"
    
    stmt = text(query)
    with engine.begin() as conn:
        rows = conn.execute(stmt, params).mappings().all()
    return [_row_to_dict(r) for r in rows]


class ProjectSessionCreate(BaseModel):
    """Request to create a project session."""
    session_id: str
    project_id: str
    project_name: str
    current_phase: str = "owner"
    status: str = "active"
    context: Optional[Dict[str, Any]] = None
    
    # Atlassian configuration
    jira_project_key: Optional[str] = None
    confluence_space_key: Optional[str] = None


@app.post("/v1/project-sessions")
async def create_project_session(payload: ProjectSessionCreate) -> Dict[str, Any]:
    """Create a new project session."""
    import json
    
    stmt = text("""
        INSERT INTO project_sessions (session_id, project_id, project_name, current_phase, status, context)
        VALUES (:session_id, :project_id, :project_name, :current_phase, :status, :context)
        RETURNING *
    """)
    
    try:
        # Inyectar Atlassian config en context si se proporcionan
        context_data = payload.context or {}
        if payload.jira_project_key or payload.confluence_space_key:
            context_data["atlassian"] = {
                "project_key": payload.jira_project_key,
                "space_key": payload.confluence_space_key or payload.jira_project_key,
            }
        
        with engine.begin() as conn:
            row = conn.execute(stmt, {
                "session_id": payload.session_id,
                "project_id": payload.project_id,
                "project_name": payload.project_name,
                "current_phase": payload.current_phase,
                "status": payload.status,
                "context": json.dumps(context_data)
            }).mappings().one()
        return _row_to_dict(row)
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Session already exists") from exc


class ProjectSessionUpdate(BaseModel):
    """Request to update a project session."""
    current_phase: Optional[str] = None
    status: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class TemplateFilePayload(BaseModel):
    """Template file definition for global templates."""
    path: str
    content: str


class TemplateInitRequest(BaseModel):
    """Request payload to initialize global documentation templates."""
    files: List[TemplateFilePayload]


class ProjectArtifactUpload(BaseModel):
    """Upload payload for project-specific artifacts (stored per agent)."""
    agent: Literal["Owner", "Architect", "Developer"]
    filename: str
    content: str
    content_type: Optional[str] = Field(default="text/plain")
    metadata: Optional[Dict[str, Any]] = Field(default=None)


@app.put("/v1/project-sessions/{session_id}")
async def update_project_session(
    session_id: str,
    payload: ProjectSessionUpdate
) -> Dict[str, Any]:
    """Update a project session."""
    import json
    
    updates = []
    params = {"session_id": session_id}
    
    if payload.current_phase is not None:
        updates.append("current_phase = :current_phase")
        params["current_phase"] = payload.current_phase
    
    if payload.status is not None:
        updates.append("status = :status")
        params["status"] = payload.status
    
    if payload.context is not None:
        updates.append("context = :context")
        params["context"] = json.dumps(payload.context)
    
    if updates:
        updates.append("updated_at = NOW()")
        stmt = text(f"""
            UPDATE project_sessions 
            SET {', '.join(updates)}
            WHERE session_id = :session_id
            RETURNING *
        """)
        
        with engine.begin() as conn:
            row = conn.execute(stmt, params).mappings().first()
        
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")
        
        return _row_to_dict(row)
    
    raise HTTPException(status_code=400, detail="No fields to update")


@app.get("/v1/project-sessions/{session_id}")
async def get_project_session(session_id: str) -> Dict[str, Any]:
    """Get a project session by session_id."""
    stmt = text("SELECT * FROM project_sessions WHERE session_id = :session_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"session_id": session_id}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    return _row_to_dict(row)


class BacklogUpdate(BaseModel):
    """Request to update backlog in session context."""
    backlog: Dict[str, Any]


class DiagramsUpdate(BaseModel):
    """Request to update diagrams metadata in session context."""
    diagrams: Dict[str, Any]


class WorkspaceUpdate(BaseModel):
    """Request to update developer workspace in project context."""
    workspace: Dict[str, Any]


@app.put("/v1/project-sessions/{session_id}/backlog")
async def update_session_backlog(
    session_id: str,
    payload: BacklogUpdate
) -> Dict[str, Any]:
    """Update backlog in session context."""
    import json

    # Obtener contexto actual
    stmt_get = text("SELECT context FROM project_sessions WHERE session_id = :session_id")
    with engine.begin() as conn:
        row = conn.execute(stmt_get, {"session_id": session_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        current_context = row["context"] if row["context"] else {}
        # Actualizar solo el backlog, preservando el resto del contexto
        current_context["backlog"] = payload.backlog

        # Guardar contexto actualizado
        stmt_update = text("""
            UPDATE project_sessions
            SET context = :context, updated_at = NOW()
            WHERE session_id = :session_id
            RETURNING *
        """)
        updated_row = conn.execute(
            stmt_update,
            {"session_id": session_id, "context": json.dumps(current_context)}
        ).mappings().one()
    
    return _row_to_dict(updated_row)


@app.get("/v1/project-sessions/{session_id}/backlog")
async def get_session_backlog(session_id: str) -> Dict[str, Any]:
    """Get backlog from session context."""
    stmt = text("SELECT context FROM project_sessions WHERE session_id = :session_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"session_id": session_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        context = row["context"] if row["context"] else {}
        backlog = context.get("backlog")
        if backlog is None:
            return {"backlog": None}
        return {"backlog": backlog}


@app.put("/v1/project-sessions/{session_id}/diagrams")
async def update_session_diagrams(
    session_id: str,
    payload: DiagramsUpdate
) -> Dict[str, Any]:
    """Update diagrams metadata in session context."""
    import json

    # Obtener contexto actual
    stmt_get = text("SELECT context FROM project_sessions WHERE session_id = :session_id")
    with engine.begin() as conn:
        row = conn.execute(stmt_get, {"session_id": session_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        current_context = row["context"] if row["context"] else {}
        # Actualizar solo los diagramas, preservando el resto del contexto
        current_context["diagrams"] = payload.diagrams

        # Guardar contexto actualizado
        stmt_update = text("""
            UPDATE project_sessions
            SET context = :context, updated_at = NOW()
            WHERE session_id = :session_id
            RETURNING *
        """)
        updated_row = conn.execute(
            stmt_update,
            {"session_id": session_id, "context": json.dumps(current_context)}
        ).mappings().one()
    
    return _row_to_dict(updated_row)


@app.get("/v1/project-sessions/{session_id}/diagrams")
async def get_session_diagrams(session_id: str) -> Dict[str, Any]:
    """Get diagrams metadata from session context."""
    stmt = text("SELECT context FROM project_sessions WHERE session_id = :session_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"session_id": session_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        context = row["context"] if row["context"] else {}
        diagrams = context.get("diagrams")
        if diagrams is None:
            return {"diagrams": None}
        return {"diagrams": diagrams}


@app.post("/v1/projects/{project_id}/folders/init")
async def initialize_project_folders(project_id: uuid.UUID) -> Dict[str, Any]:
    """Ensure MinIO folder structure for a project (project_id + Owner/Architect/Developer)."""
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        result = ensure_project_folders(project_id)
    except S3Error as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to initialize project folders: {exc}",
        ) from exc
    return result


@app.post("/v1/templates/init")
async def initialize_global_templates(payload: TemplateInitRequest) -> Dict[str, Any]:
    """Ensure global documentation templates bucket/structure and upload default files."""
    if not payload.files:
        raise HTTPException(status_code=400, detail="No template files provided")

    bucket = ensure_templates_bucket()
    folder_prefixes = [
        "templates/",
        "templates/Owner/",
        "templates/Architect/",
        "templates/Developer/",
    ]

    # Ensure folder placeholders exist (idempotent)
    for prefix in folder_prefixes:
        try:
            minio_client.put_object(
                bucket,
                prefix,
                io.BytesIO(b""),
                length=0,
                content_type="application/x-directory",
            )
        except S3Error as exc:
            # Ignore existing directory markers
            if exc.code not in {"BucketAlreadyOwnedByYou", "BucketAlreadyExists"}:
                logger.warning(
                    "Failed to create directory placeholder %s in bucket %s: %s",
                    prefix,
                    bucket,
                    exc,
                )

    created_files: List[str] = []
    skipped_files: List[str] = []
    for file in payload.files:
        normalized_path = file.path.strip().lstrip("/")
        if not normalized_path:
            raise HTTPException(status_code=400, detail="Template path cannot be empty")
        object_name = (
            normalized_path
            if normalized_path.lower().startswith("templates/")
            else f"templates/{normalized_path}"
        )

        try:
            minio_client.stat_object(bucket, object_name)
            skipped_files.append(object_name)
            continue
        except S3Error as exc:
            if exc.code not in {"NoSuchKey", "NoSuchObject"}:
                logger.error(
                    "Failed to stat template object %s in bucket %s: %s",
                    object_name,
                    bucket,
                    exc,
                )
                raise HTTPException(
                    status_code=502,
                    detail=f"Failed to access template {object_name}: {exc}",
                ) from exc

        data = file.content.encode("utf-8")
        try:
            minio_client.put_object(
                bucket,
                object_name,
                io.BytesIO(data),
                length=len(data),
                content_type="text/plain",
            )
            created_files.append(object_name)
        except S3Error as exc:
            logger.error(
                "Failed to upload template %s in bucket %s: %s",
                object_name,
                bucket,
                exc,
            )
            raise HTTPException(
                status_code=502,
                detail=f"Failed to upload template {object_name}: {exc}",
            ) from exc

    return {
        "bucket": bucket,
        "created": created_files,
        "skipped": skipped_files,
    }


@app.get("/v1/templates/{agent}")
async def get_template(agent: str) -> Dict[str, Any]:
    """Retrieve the documentation template for a specific agent from MinIO."""
    normalized_agent = agent.capitalize()
    if normalized_agent not in ALLOWED_TEMPLATE_AGENTS:
        raise HTTPException(status_code=400, detail="Unsupported agent for templates")

    bucket = ensure_templates_bucket()
    object_name = f"templates/{normalized_agent}/default.txt"

    response = None
    try:
        response = minio_client.get_object(bucket, object_name)
        content = response.read().decode("utf-8")
        return {"agent": normalized_agent, "content": content, "bucket": bucket, "path": object_name}
    except S3Error as exc:
        if exc.code == "NoSuchKey":
            raise HTTPException(status_code=404, detail="Template not found") from exc
        raise HTTPException(
            status_code=502, detail=f"Failed to download template: {exc}"
        ) from exc
    finally:
        if response:
            response.close()
            response.release_conn()


@app.post("/v1/projects/{project_id}/artifacts")
async def upload_project_artifact(project_id: uuid.UUID, payload: ProjectArtifactUpload) -> Dict[str, Any]:
    """Upload a project-specific artifact to the appropriate agent folder in MinIO."""
    if payload.agent not in ALLOWED_TEMPLATE_AGENTS:
        raise HTTPException(status_code=400, detail="Unsupported agent for artifacts")
    if not payload.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    if payload.content is None:
        raise HTTPException(status_code=400, detail="Content is required")
    project_exists = _project_exists(project_id)

    try:
        ensure_project_folders(project_id)
    except S3Error as exc:
        raise HTTPException(
            status_code=502, detail=f"Failed to prepare project folders: {exc}"
        ) from exc

    bucket = _bucket_name(project_id)
    timestamp = int(time.time() * 1000)
    safe_name = _sanitize_filename(payload.filename)
    object_name = f"{project_id}/{payload.agent}/{timestamp}-{safe_name}"
    data = payload.content.encode("utf-8")

    try:
        minio_client.put_object(
            bucket,
            object_name,
            io.BytesIO(data),
            length=len(data),
            content_type=payload.content_type or "text/plain",
            metadata={k: str(v) for k, v in (payload.metadata or {}).items()},
        )
    except S3Error as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to upload artifact to MinIO: {exc}",
        ) from exc

    response_data = {
        "bucket": bucket,
        "object_name": object_name,
        "agent": payload.agent,
        "size_bytes": len(data),
        "content_type": payload.content_type or "text/plain",
    }

    if not project_exists:
        response_data["warning"] = "project_not_found_in_db"

    return response_data


@app.post("/v1/projects/{project_id}/storage")
async def upsert_project_storage(project_id: uuid.UUID, payload: ProjectStorageUpsert) -> Dict[str, Any]:
    stmt = text(
        """
        INSERT INTO project_storage (project_id, minio_bucket, qdrant_collection, embedding_model, embedding_dim)
        VALUES (:project_id, :bucket, :collection, :model, :dim)
        ON CONFLICT (project_id) DO UPDATE
          SET minio_bucket = EXCLUDED.minio_bucket,
              qdrant_collection = EXCLUDED.qdrant_collection,
              embedding_model = EXCLUDED.embedding_model,
              embedding_dim = EXCLUDED.embedding_dim
        RETURNING *
        """
    )
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    expected_bucket = _bucket_name(project_id)
    bucket_name = payload.minio_bucket or expected_bucket
    if bucket_name != expected_bucket:
        raise HTTPException(status_code=400, detail=f"MinIO bucket must be {expected_bucket}")
    try:
        ensure_bucket(project_id)
    except S3Error as exc:
        raise HTTPException(status_code=502, detail=f"Failed to prepare project bucket: {exc}") from exc
    collection_name = payload.qdrant_collection or f"proj-{project_id}"
    model_name = payload.embedding_model or "local-emb-384"
    dim_value = payload.embedding_dim or 384
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "project_id": project_id,
                "bucket": bucket_name,
                "collection": collection_name,
                "model": model_name,
                "dim": dim_value,
            },
        ).mappings().one()
    return _row_to_dict(row)


@app.get("/v1/projects/{project_id}/storage")
async def get_project_storage(project_id: uuid.UUID) -> Dict[str, Any]:
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    stmt = text("SELECT * FROM project_storage WHERE project_id = :project_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"project_id": project_id}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Storage configuration not found")
    return _row_to_dict(row)


@app.put("/v1/projects/{project_id}/backlog")
async def update_project_backlog(
    project_id: uuid.UUID,
    payload: BacklogUpdate
) -> Dict[str, Any]:
    """Update backlog in project (persistent across sessions)."""
    import json

    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    # Actualizar el backlog del proyecto
    stmt_update = text("""
        UPDATE projects
        SET backlog = :backlog
        WHERE id = :project_id
        RETURNING *
    """)
    with engine.begin() as conn:
        updated_row = conn.execute(
            stmt_update,
            {"project_id": project_id, "backlog": json.dumps(payload.backlog)}
        ).mappings().one()

    return _row_to_dict(updated_row)


@app.get("/v1/projects/{project_id}/backlog")
async def get_project_backlog(project_id: uuid.UUID) -> Dict[str, Any]:
    """Get backlog from project (persistent across sessions)."""
    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    stmt = text("SELECT backlog FROM projects WHERE id = :project_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"project_id": project_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        backlog = row["backlog"] if row["backlog"] else None
        return {"backlog": backlog}


@app.put("/v1/projects/{project_id}/diagrams")
async def update_project_diagrams(
    project_id: uuid.UUID,
    payload: DiagramsUpdate
) -> Dict[str, Any]:
    """Update diagrams in project (persistent across sessions)."""
    import json

    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    # Actualizar los diagramas del proyecto
    stmt_update = text("""
        UPDATE projects
        SET diagrams = :diagrams
        WHERE id = :project_id
        RETURNING *
    """)
    with engine.begin() as conn:
        updated_row = conn.execute(
            stmt_update,
            {"project_id": project_id, "diagrams": json.dumps(payload.diagrams)}
        ).mappings().one()

    return _row_to_dict(updated_row)


@app.get("/v1/projects/{project_id}/diagrams")
async def get_project_diagrams(project_id: uuid.UUID) -> Dict[str, Any]:
    """Get diagrams from project (persistent across sessions)."""
    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    stmt = text("SELECT diagrams FROM projects WHERE id = :project_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"project_id": project_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        diagrams = row["diagrams"] if row["diagrams"] else None
        return {"diagrams": diagrams}


@app.put("/v1/projects/{project_id}/workspace")
async def update_project_workspace(
    project_id: uuid.UUID,
    payload: WorkspaceUpdate
) -> Dict[str, Any]:
    """Update developer workspace in project (persistent across sessions)."""
    import json

    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    # Actualizar el workspace del proyecto
    stmt_update = text("""
        UPDATE projects
        SET developer_workspace = :workspace
        WHERE id = :project_id
        RETURNING *
    """)
    with engine.begin() as conn:
        updated_row = conn.execute(
            stmt_update,
            {"project_id": project_id, "workspace": json.dumps(payload.workspace)}
        ).mappings().one()

    logger.info(
        "✅ Developer workspace saved to project | project_id=%s | snapshot_files=%s",
        project_id,
        payload.workspace.get("snapshot", {}).get("stats", {}).get("total_files", 0)
    )

    return _row_to_dict(updated_row)


@app.get("/v1/projects/{project_id}/workspace")
async def get_project_workspace(project_id: uuid.UUID) -> Dict[str, Any]:
    """Get developer workspace from project (persistent across sessions)."""
    # Verificar que el proyecto existe
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    stmt = text("SELECT developer_workspace FROM projects WHERE id = :project_id")
    with engine.begin() as conn:
        row = conn.execute(stmt, {"project_id": project_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        # PostgreSQL JSONB returns a dict directly, no need for json.loads
        workspace = row["developer_workspace"] if row["developer_workspace"] else None
        
        if workspace:
            logger.info(
                "📂 Developer workspace retrieved from project | project_id=%s | snapshot_files=%s",
                project_id,
                workspace.get("snapshot", {}).get("stats", {}).get("total_files", 0)
            )
        
        return {"workspace": workspace}


@app.post("/v1/projects/{project_id}/conversations")
async def create_conversation(project_id: uuid.UUID, payload: ConversationCreate) -> Dict[str, Any]:
    if payload.agent not in AGENT_KINDS:
        raise HTTPException(status_code=400, detail="Unsupported agent kind")
    # Usar el ID proporcionado o generar uno nuevo (UUID como string)
    conversation_id = payload.id if payload.id else str(uuid.uuid4())
    
    # Validar que el proyecto existe - NO crear automáticamente
    if not _project_exists(project_id):
        raise HTTPException(
            status_code=404,
            detail=f"Project {project_id} not found. Please create the project first."
        )
    
    stmt = text(
        """
        INSERT INTO conversations (id, project_id, agent, started_by)
        VALUES (:id, :project_id, :agent, :started_by)
        ON CONFLICT (id) DO NOTHING
        RETURNING *
        """
    )
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "id": conversation_id,
                "project_id": project_id,
                "agent": payload.agent,
                "started_by": payload.started_by,
            },
        ).mappings().one_or_none()
    
    if not row:
        # Si no se insertó (porque ya existía), obtener la conversación existente
        stmt = text("SELECT * FROM conversations WHERE id = :id")
        with engine.begin() as conn:
            row = conn.execute(stmt, {"id": conversation_id}).mappings().one()
    
    return _row_to_dict(row)


@app.get("/v1/projects/{project_id}/conversations")
async def list_conversations(
    project_id: uuid.UUID,
    agent: Optional[str] = Query(default=None),
) -> List[Dict[str, Any]]:
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    params: Dict[str, Any] = {"project_id": project_id}
    if agent:
        if agent not in AGENT_KINDS:
            raise HTTPException(status_code=400, detail="Unsupported agent kind")
        condition = "AND agent = :agent"
        params["agent"] = agent
    else:
        condition = ""
    stmt = text(
        f"SELECT * FROM conversations WHERE project_id = :project_id {condition} ORDER BY started_at DESC"
    )
    with engine.begin() as conn:
        rows = conn.execute(stmt, params).mappings().all()
    return [_row_to_dict(r) for r in rows]


@app.post("/v1/conversations/{conversation_id}/messages")
async def append_message(conversation_id: str, payload: MessageCreate) -> Dict[str, Any]:
    if payload.role not in MESSAGE_ROLES:
        raise HTTPException(status_code=400, detail="Unsupported message role")
    message_id = uuid.uuid4()
    stmt = text(
        """
        INSERT INTO messages (id, conversation_id, role, content)
        VALUES (:id, :conversation_id, :role, :content)
        RETURNING *
        """
    )
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "id": message_id,
                "conversation_id": conversation_id,
                "role": payload.role,
                "content": payload.content,
            },
        ).mappings().one()
    return _row_to_dict(row)


@app.get("/v1/conversations/{conversation_id}/messages")
async def list_messages(conversation_id: str) -> List[Dict[str, Any]]:
    stmt = text(
        "SELECT * FROM messages WHERE conversation_id = :conversation_id ORDER BY created_at ASC"
    )
    with engine.begin() as conn:
        rows = conn.execute(stmt, {"conversation_id": conversation_id}).mappings().all()
    return [_row_to_dict(r) for r in rows]


@app.post("/v1/conversations/{conversation_id}/attachments")
async def upload_attachment(
    conversation_id: str,
    file: UploadFile = File(...),
    project_id: str = Form(...),
) -> Dict[str, Any]:
    """
    Sube un archivo adjunto a MinIO para una conversación específica.
    
    Estructura en MinIO: proj-{project_id}/conversations/{conversation_id}/attachments/{timestamp}-{filename}
    """
    try:
        # Validar que la conversación existe
        stmt = text("SELECT project_id FROM conversations WHERE id = :conversation_id")
        with engine.begin() as conn:
            row = conn.execute(stmt, {"conversation_id": conversation_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Validar que el project_id coincide
        conv_project_id = str(row["project_id"])
        if conv_project_id != project_id:
            raise HTTPException(
                status_code=400, 
                detail=f"Project ID mismatch: conversation belongs to {conv_project_id}, not {project_id}"
            )
        
        # Asegurar que el bucket existe
        project_uuid = uuid.UUID(project_id)
        bucket = ensure_bucket(project_uuid)
        
        # Leer el contenido del archivo
        content = await file.read()
        content_size = len(content)
        
        # Generar SHA256 del contenido
        sha256_hash = hashlib.sha256(content).hexdigest()
        
        # Generar storage_key: conversations/{conversation_id}/attachments/{timestamp}-{filename}
        timestamp = int(time.time() * 1000)  # milisegundos
        # AGGRESSIVE filename sanitization: only keep ASCII alphanumeric, dots, hyphens
        # Remove ALL non-ASCII characters first
        filename_ascii = file.filename.encode('ASCII', 'ignore').decode('ASCII')
        # Keep ONLY: a-z A-Z 0-9 . - _
        safe_filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename_ascii)
        # Remove consecutive underscores
        safe_filename = re.sub(r'_+', '_', safe_filename)
        # Remove leading/trailing underscores
        safe_filename = safe_filename.strip('_')
        storage_key = f"conversations/{conversation_id}/attachments/{timestamp}-{safe_filename}"
        
        # Metadata para MinIO - IMPORTANT: Use ONLY sanitized/ASCII values to avoid S3 signature issues
        metadata = {
            "x-amz-meta-conversation-id": conversation_id,
            "x-amz-meta-project-id": project_id,
            "x-amz-meta-sha256": sha256_hash,
            "x-amz-meta-filename": safe_filename,  # Use sanitized filename
            "x-amz-meta-content-type": file.content_type or "application/octet-stream",
        }
        
        # Subir a MinIO
        data_stream = io.BytesIO(content)
        try:
            minio_client.put_object(
                bucket,
                storage_key,
                data_stream,
                content_size,
                content_type=file.content_type or "application/octet-stream",
                metadata=metadata,
            )
            logger.info(
                "Uploaded attachment | conversation=%s | project=%s | file=%s | size=%s | key=%s",
                conversation_id,
                project_id,
                file.filename,
                content_size,
                storage_key,
            )
        except S3Error as exc:
            logger.error("Failed to upload attachment to MinIO: %s", exc)
            raise HTTPException(status_code=502, detail=f"Failed to upload to MinIO: {exc}") from exc
        
        # Retornar información del archivo subido
        return {
            "success": True,
            "conversation_id": conversation_id,
            "project_id": project_id,
            "filename": file.filename,
            "storage_key": storage_key,
            "size_bytes": content_size,
            "content_type": file.content_type,
            "sha256": sha256_hash,
            "bucket": bucket,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error uploading attachment: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to upload attachment: {str(exc)}") from exc


@app.get("/v1/conversations/{conversation_id}/attachments")
async def list_attachments(conversation_id: str) -> List[Dict[str, Any]]:
    """
    Lista todos los archivos adjuntos de una conversación desde MinIO.
    
    Args:
        conversation_id: ID de la conversación
        
    Returns:
        Lista de diccionarios con información de cada attachment
    """
    try:
        # Obtener el project_id de la conversación
        stmt = text("SELECT project_id FROM conversations WHERE id = :conversation_id")
        with engine.begin() as conn:
            row = conn.execute(stmt, {"conversation_id": conversation_id}).mappings().first()
        
        if not row:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        project_id = str(row["project_id"])
        project_uuid = uuid.UUID(project_id)
        bucket = f"{MINIO_BUCKET_PREFIX}{project_uuid}"
        
        # Verificar que el bucket existe
        if not minio_client.bucket_exists(bucket):
            return []
        
        # Listar objetos en MinIO con el prefijo de la conversación
        prefix = f"conversations/{conversation_id}/attachments/"
        attachments = []
        
        try:
            objects = minio_client.list_objects(bucket, prefix=prefix, recursive=True)
            for obj in objects:
                # Obtener metadata del objeto
                try:
                    stat = minio_client.stat_object(bucket, obj.object_name)
                    # Extraer filename del storage_key (última parte después del último /)
                    filename = obj.object_name.split("/")[-1]
                    
                    # Construir URL para descargar
                    url = f"/v1/files/{obj.object_name}"
                    
                    attachments.append({
                        "filename": filename,
                        "storage_key": obj.object_name,
                        "url": url,
                        "size_bytes": stat.size,
                        "content_type": stat.content_type or "application/octet-stream",
                        "last_modified": stat.last_modified.isoformat() if stat.last_modified else None,
                        "etag": stat.etag,
                    })
                except S3Error as e:
                    logger.warning(f"Could not stat object {obj.object_name}: {e}")
                    continue
                    
        except S3Error as exc:
            logger.error(f"MinIO error listing attachments: {exc}")
            raise HTTPException(status_code=502, detail=f"Failed to list attachments from MinIO: {exc}") from exc
        
        logger.info(f"Listed {len(attachments)} attachments for conversation {conversation_id}")
        return attachments
        
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Error listing attachments: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list attachments: {str(exc)}") from exc


@app.get("/v1/files/{storage_key:path}")
async def download_file(storage_key: str, project_id: Optional[str] = Query(None)) -> Any:
    """
    Descarga un archivo desde MinIO usando su storage_key.

    Args:
        storage_key: Ruta completa del archivo en MinIO (ej: conversations/{id}/attachments/file.pdf)
        project_id: ID del proyecto (opcional, se puede inferir del storage_key)

    Returns:
        StreamingResponse con el contenido del archivo
    """
    from fastapi.responses import StreamingResponse

    try:
        # Si no se proporciona project_id, intentar inferirlo
        if not project_id:
            # El storage_key puede ser de dos formas:
            # 1. conversations/{conversation_id}/attachments/... -> necesitamos buscar el proyecto
            # 2. documents/{project_id}/... -> proyecto directamente
            if storage_key.startswith("conversations/"):
                # Extraer conversation_id del storage_key
                parts = storage_key.split("/")
                if len(parts) >= 2:
                    conversation_id = parts[1]
                    # Buscar el proyecto de esta conversación
                    stmt = text("SELECT project_id FROM conversations WHERE id = :conversation_id")
                    with engine.begin() as conn:
                        row = conn.execute(stmt, {"conversation_id": conversation_id}).mappings().first()
                    if row:
                        project_id = str(row["project_id"])

        if not project_id:
            raise HTTPException(
                status_code=400,
                detail="Could not determine project_id from storage_key. Please provide project_id parameter."
            )

        # Obtener el bucket
        project_uuid = uuid.UUID(project_id)
        bucket = f"{MINIO_BUCKET_PREFIX}{project_uuid}"

        # Verificar que el bucket existe
        if not minio_client.bucket_exists(bucket):
            raise HTTPException(
                status_code=404,
                detail=f"Bucket {bucket} does not exist"
            )

        # Obtener el objeto de MinIO
        try:
            response = minio_client.get_object(bucket, storage_key)

            # Obtener metadata del objeto
            stat = minio_client.stat_object(bucket, storage_key)
            content_type = stat.content_type or "application/octet-stream"

            # Leer el contenido completo
            content = response.read()
            response.close()
            response.release_conn()

            logger.info(
                "Downloaded file | bucket=%s | key=%s | size=%d",
                bucket,
                storage_key,
                len(content)
            )

            # Retornar como StreamingResponse
            return StreamingResponse(
                io.BytesIO(content),
                media_type=content_type,
                headers={
                    "Content-Disposition": f"inline; filename={storage_key.split('/')[-1]}",
                    "Content-Length": str(len(content))
                }
            )

        except S3Error as exc:
            if exc.code == "NoSuchKey":
                raise HTTPException(
                    status_code=404,
                    detail=f"File not found: {storage_key}"
                )
            logger.error("MinIO error downloading file | bucket=%s | key=%s | error=%s", bucket, storage_key, exc)
            raise HTTPException(
                status_code=502,
                detail=f"Failed to download from MinIO: {exc}"
            )

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error downloading file | key=%s | error=%s", storage_key, exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to download file: {str(exc)}"
        )


@app.post("/v1/projects/{project_id}/documents")
async def create_document(project_id: uuid.UUID, payload: DocumentCreate) -> Dict[str, Any]:
    if payload.status and payload.status not in DOC_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid document status")
    document_id = uuid.uuid4()
    stmt = text(
        """
        INSERT INTO documents (id, project_id, title, doc_type, status, created_by)
        VALUES (:id, :project_id, :title, :doc_type, :status, :created_by)
        RETURNING *
        """
    )
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "id": document_id,
                "project_id": project_id,
                "title": payload.title,
                "doc_type": payload.doc_type or "architecture_md",
                "status": payload.status or "draft",
                "created_by": payload.created_by,
            },
        ).mappings().one()
    return _row_to_dict(row)


@app.get("/v1/projects/{project_id}/documents")
async def list_documents(project_id: uuid.UUID) -> List[Dict[str, Any]]:
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    stmt = text(
        "SELECT * FROM documents WHERE project_id = :project_id ORDER BY created_at DESC"
    )
    with engine.begin() as conn:
        rows = conn.execute(stmt, {"project_id": project_id}).mappings().all()
    return [_row_to_dict(r) for r in rows]




@app.get("/v1/documents/{document_id}")
async def get_document(document_id: uuid.UUID) -> Dict[str, Any]:
    row = _document_row(document_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return _row_to_dict(row)


@app.patch("/v1/documents/{document_id}")
async def update_document(document_id: uuid.UUID, payload: DocumentUpdate) -> Dict[str, Any]:
    assignments: List[str] = []
    params: Dict[str, Any] = {"id": document_id}
    if payload.title is not None:
        assignments.append("title = :title")
        params["title"] = payload.title
    if payload.status is not None:
        if payload.status not in DOC_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid document status")
        assignments.append("status = :status")
        params["status"] = payload.status
    if not assignments:
        raise HTTPException(status_code=400, detail="No updates supplied")
    stmt = text(
        f"UPDATE documents SET {', '.join(assignments)} WHERE id = :id RETURNING *"
    )
    with engine.begin() as conn:
        row = conn.execute(stmt, params).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return _row_to_dict(row)


@app.post("/v1/documents/{document_id}/versions")
async def add_document_version(document_id: uuid.UUID, payload: DocumentVersionCreate) -> Dict[str, Any]:
    if not payload.content:
        raise HTTPException(status_code=400, detail="Document content is required")
    doc_row = _document_row(document_id)
    if not doc_row:
        raise HTTPException(status_code=404, detail="Document not found")
    project_id = doc_row["project_id"]
    try:
        bucket = ensure_bucket(project_id)
    except S3Error as exc:
        raise HTTPException(status_code=502, detail=f"Failed to prepare project bucket: {exc}") from exc

    content_bytes = payload.content.encode("utf-8")
    computed_sha = hashlib.sha256(content_bytes).hexdigest()
    sha_value = payload.sha256 or computed_sha
    size_bytes = payload.size_bytes or len(content_bytes)

    with engine.begin() as conn:
        if payload.version is None:
            current = conn.execute(
                text("SELECT current_version FROM documents WHERE id = :id"),
                {"id": document_id},
            ).scalar()
            version = (int(current) if current is not None else 0) + 1
        else:
            version = payload.version
        storage_key = payload.storage_key or f"docs/{document_id}/v{version}.md"
        preview = payload.preview or payload.content[:2048]

        metadata = {
            "x-amz-meta-sha256": sha_value,
            "x-amz-meta-created_by": str(payload.created_by),
            "x-amz-meta-document_id": str(document_id),
            "x-amz-meta-version": str(version),
        }

        data_stream = io.BytesIO(content_bytes)
        try:
            minio_client.put_object(
                bucket,
                storage_key,
                data_stream,
                len(content_bytes),
                content_type="text/markdown; charset=utf-8",
                metadata=metadata,
            )
        except S3Error as exc:
            raise HTTPException(status_code=502, detail=f"Failed to upload document content: {exc}") from exc

        version_id = uuid.uuid4()
        row = conn.execute(
            text(
                """
                INSERT INTO document_versions (
                  id, document_id, version, storage_key, sha256, size_bytes, preview, created_by
                ) VALUES (
                  :id, :document_id, :version, :storage_key, :sha256, :size_bytes, :preview, :created_by
                ) RETURNING *
                """
            ),
            {
                "id": version_id,
                "document_id": document_id,
                "version": version,
                "storage_key": storage_key,
                "sha256": sha_value,
                "size_bytes": size_bytes,
                "preview": preview,
                "created_by": payload.created_by,
            },
        ).mappings().one()
        conn.execute(
            text(
                "UPDATE documents SET current_version = GREATEST(current_version, :version) WHERE id = :document_id"
            ),
            {"version": version, "document_id": document_id},
        )
    return _row_to_dict(row)


@app.get("/v1/documents/{document_id}/versions")
async def list_document_versions(document_id: uuid.UUID) -> List[Dict[str, Any]]:
    stmt = text(
        "SELECT * FROM document_versions WHERE document_id = :document_id ORDER BY version DESC"
    )
    with engine.begin() as conn:
        rows = conn.execute(stmt, {"document_id": document_id}).mappings().all()
    return [_row_to_dict(r) for r in rows]


@app.get("/v1/documents/{document_id}/versions/{version}/content")
async def get_document_version_content(document_id: uuid.UUID, version: int) -> Dict[str, Any]:
    doc_row = _document_row(document_id)
    if not doc_row:
        raise HTTPException(status_code=404, detail="Document not found")
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "SELECT * FROM document_versions WHERE document_id = :document_id AND version = :version"
            ),
            {"document_id": document_id, "version": version},
        ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Document version not found")
    bucket = _bucket_name(doc_row["project_id"])
    try:
        if not minio_client.bucket_exists(bucket):
            raise HTTPException(status_code=404, detail="Document bucket not found")
        stat = minio_client.stat_object(bucket, row["storage_key"])
        obj = minio_client.get_object(bucket, row["storage_key"])
        try:
            content_bytes = obj.read()
        finally:
            obj.close()
            obj.release_conn()
    except S3Error as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch document content: {exc}") from exc
    response = _row_to_dict(row)
    response["bucket"] = bucket
    response["metadata"] = dict(stat.metadata or {})
    response["content"] = content_bytes.decode("utf-8")
    return response

@app.post("/v1/messages/{message_id}/attachments")
async def attach_document_version(message_id: uuid.UUID, payload: MessageAttachmentCreate) -> Dict[str, Any]:
    stmt = text(
        """
        INSERT INTO message_attachments (message_id, document_version_id)
        VALUES (:message_id, :document_version_id)
        ON CONFLICT DO NOTHING
        RETURNING message_id, document_version_id
        """
    )
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "message_id": message_id,
                "document_version_id": payload.document_version_id,
            },
        ).mappings().first()
    if not row:
        # Record already existed
        return {
            "message_id": str(message_id),
            "document_version_id": str(payload.document_version_id),
            "status": "exists",
        }
    return _row_to_dict(row)


@app.post("/v1/documents/{document_id}/chunks")
async def register_chunks(document_id: uuid.UUID, payload: DocChunkBatch) -> Dict[str, Any]:
    if not payload.chunks:
        raise HTTPException(status_code=400, detail="No chunks provided")
    rows: List[Dict[str, Any]] = []
    doc_row = _document_row(document_id)
    if not doc_row:
        raise HTTPException(status_code=404, detail="Document not found")
    doc_project = doc_row.get("project_id")
    with engine.begin() as conn:
        for chunk in payload.chunks:
            if str(chunk.project_id) != str(doc_project):
                raise HTTPException(status_code=400, detail="Chunk project mismatch")
            chunk_id = uuid.uuid4()
            row = conn.execute(
                text(
                    """
                    INSERT INTO doc_chunks (
                      id, project_id, document_id, doc_version, chunk_id, token_count, section, qdrant_point_id
                    ) VALUES (
                      :id, :project_id, :document_id, :doc_version, :chunk_id, :token_count, :section, :point_id
                    ) ON CONFLICT (document_id, doc_version, chunk_id) DO UPDATE
                      SET token_count = EXCLUDED.token_count,
                          section = EXCLUDED.section,
                          qdrant_point_id = EXCLUDED.qdrant_point_id
                    RETURNING *
                    """
                ),
                {
                    "id": chunk_id,
                    "project_id": chunk.project_id,
                    "document_id": document_id,
                    "doc_version": chunk.doc_version,
                    "chunk_id": chunk.chunk_id,
                    "token_count": chunk.token_count,
                    "section": chunk.section,
                    "point_id": chunk.qdrant_point_id,
                },
            ).mappings().one()
            rows.append(_row_to_dict(row))
    return {"chunks": rows}


@app.get("/v1/documents/{document_id}/chunks")
async def list_chunks(document_id: uuid.UUID, doc_version: Optional[int] = Query(default=None)) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"document_id": document_id}
    condition = ""
    if doc_version is not None:
        condition = "AND doc_version = :doc_version"
        params["doc_version"] = doc_version
    stmt = text(
        f"SELECT * FROM doc_chunks WHERE document_id = :document_id {condition} ORDER BY doc_version DESC, chunk_id ASC"
    )
    with engine.begin() as conn:
        rows = conn.execute(stmt, params).mappings().all()
    return [_row_to_dict(r) for r in rows]


@app.post("/v1/audit")
async def record_audit_event(payload: AuditEventCreate) -> Dict[str, Any]:
    event_id = uuid.uuid4()
    stmt = text(
        """
        INSERT INTO audit_events (id, project_id, actor, source, action, target_kind, target_id, details)
        VALUES (:id, :project_id, :actor, :source, :action, :target_kind, :target_id, :details)
        RETURNING *
        """
    )
    with engine.begin() as conn:
        row = conn.execute(
            stmt,
            {
                "id": event_id,
                "project_id": payload.project_id,
                "actor": payload.actor,
                "source": payload.source,
                "action": payload.action,
                "target_kind": payload.target_kind,
                "target_id": payload.target_id,
                "details": json.dumps(payload.details) if payload.details else None,
            },
        ).mappings().one()
    return _row_to_dict(row)


@app.get("/v1/audit")
async def list_audit_events(
    project_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> List[Dict[str, Any]]:
    if project_id:
        stmt = text(
            "SELECT * FROM audit_events WHERE project_id = :project_id ORDER BY created_at DESC LIMIT :limit"
        )
        params = {"project_id": project_id, "limit": limit}
    else:
        stmt = text("SELECT * FROM audit_events ORDER BY created_at DESC LIMIT :limit")
        params = {"limit": limit}
    with engine.begin() as conn:
        rows = conn.execute(stmt, params).mappings().all()
    result = []
    for row in rows:
        data = _row_to_dict(row)
        if data.get("details") and isinstance(data["details"], str):
            try:
                data["details"] = json.loads(data["details"])
            except json.JSONDecodeError:
                pass
        result.append(data)
    return result

class LCMessageIn(BaseModel):
    role: str
    content: str


class LCConversation(BaseModel):
    messages: List[LCMessageIn]


# LangChain-compatible session helpers

def _history(session_id: str) -> PostgresChatMessageHistory:
    try:
        # PostgresChatMessageHistory expects psycopg-style connection string
        # Convert SQLAlchemy URL (postgresql+psycopg2://...) to psycopg format (postgresql://...)
        conn_string = DATABASE_URL.replace("postgresql+psycopg2://", "postgresql://")
        
        return PostgresChatMessageHistory(
            connection_string=conn_string,
            session_id=session_id,
            table_name=LC_TABLE_NAME,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _to_lc_message(msg: LCMessageIn) -> BaseMessage:
    role = msg.role.strip().lower()
    if role in ("user", "human"):
        return HumanMessage(content=msg.content)
    if role in ("assistant", "ai", "agent"):
        return AIMessage(content=msg.content)
    raise HTTPException(status_code=400, detail=f"Unsupported role: {msg.role}")


@app.get("/v1/lc/interactions/{session_id}")
async def lc_list_messages(session_id: str) -> Dict[str, Any]:
    history = _history(session_id)
    out: List[Dict[str, Any]] = []
    for message in history.messages:
        role = "user" if isinstance(message, HumanMessage) else "assistant"
        out.append({"role": role, "content": message.content})
    return {"session_id": session_id, "messages": out}


@app.post("/v1/lc/interactions/{session_id}")
async def lc_append_messages(session_id: str, body: LCConversation) -> Dict[str, Any]:
    history = _history(session_id)
    count = 0
    for msg in body.messages:
        history.add_message(_to_lc_message(msg))
        count += 1
    return {"session_id": session_id, "appended": count}


@app.delete("/v1/lc/interactions/{session_id}")
async def lc_clear_messages(session_id: str) -> Dict[str, Any]:
    history = _history(session_id)
    history.clear()
    return {"session_id": session_id, "cleared": True}
