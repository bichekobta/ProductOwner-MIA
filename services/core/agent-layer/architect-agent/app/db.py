"""Persistence utilities for the architect agent."""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from typing import Any, Dict, Iterable, List, Optional, Sequence

from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.engine import Connection, Engine, Row
from sqlalchemy.dialects.postgresql import JSONB

from .config import settings


engine: Engine = create_engine(settings.database.url, future=True, pool_pre_ping=True)


def _vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.10f}" for v in values) + "]"


def init_db() -> None:
    embedding_dim = settings.embedding.dimension
    statements = [
        # Note: pgvector extension not required - we use Qdrant for vector storage
        # "CREATE EXTENSION IF NOT EXISTS vector",
        """
        CREATE TABLE IF NOT EXISTS architect_sessions (
            id UUID PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_architect_sessions_project ON architect_sessions(project_id)",
        """
        CREATE TABLE IF NOT EXISTS architect_messages (
            id UUID PRIMARY KEY,
            session_id UUID NOT NULL REFERENCES architect_sessions(id) ON DELETE CASCADE,
            project_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_architect_messages_session ON architect_messages(session_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_architect_messages_project ON architect_messages(project_id, created_at)",
        # Note: Embeddings stored in Qdrant, not PostgreSQL
        # f"""
        # CREATE TABLE IF NOT EXISTS architect_message_embeddings (
        #     message_id UUID PRIMARY KEY REFERENCES architect_messages(id) ON DELETE CASCADE,
        #     embedding vector({embedding_dim}) NOT NULL,
        #     model TEXT NOT NULL,
        #     created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        # )
        # """,
        # "CREATE INDEX IF NOT EXISTS idx_architect_msg_embeddings_model ON architect_message_embeddings(model)",
        """
        CREATE TABLE IF NOT EXISTS architect_documents (
            id UUID PRIMARY KEY,
            session_id UUID NOT NULL REFERENCES architect_sessions(id) ON DELETE CASCADE,
            project_id TEXT NOT NULL,
            version INT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT,
            storage_bucket TEXT NOT NULL,
            storage_key TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            size_bytes BIGINT NOT NULL,
            preview TEXT,
            metadata JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE(session_id, version)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_architect_documents_project ON architect_documents(project_id)",
        """
        CREATE TABLE IF NOT EXISTS architect_document_chunks (
            id UUID PRIMARY KEY,
            document_id UUID NOT NULL REFERENCES architect_documents(id) ON DELETE CASCADE,
            chunk_index INT NOT NULL,
            content TEXT NOT NULL,
            qdrant_point_id TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE(document_id, chunk_index)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS architect_confluence_pages (
            id UUID PRIMARY KEY,
            session_id UUID NOT NULL REFERENCES architect_sessions(id) ON DELETE CASCADE,
            project_id TEXT NOT NULL,
            turn INT NOT NULL,
            confluence_page_id TEXT NOT NULL,
            confluence_page_url TEXT NOT NULL,
            confluence_page_title TEXT NOT NULL,
            space_key TEXT NOT NULL,
            qdrant_collection TEXT NOT NULL,
            qdrant_points JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE(session_id, turn)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_architect_pages_session ON architect_confluence_pages(session_id, turn DESC)",
        "CREATE INDEX IF NOT EXISTS idx_architect_pages_project ON architect_confluence_pages(project_id, created_at DESC)",
        "CREATE INDEX IF NOT EXISTS idx_architect_pages_confluence ON architect_confluence_pages(confluence_page_id)",
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


@contextmanager
def session_scope() -> Iterable[Connection]:
    with engine.begin() as conn:
        yield conn


def ensure_session(project_id: str, session_id: Optional[str], title: Optional[str]) -> uuid.UUID:
    with session_scope() as conn:
        if session_id:
            try:
                session_uuid = uuid.UUID(session_id)
            except ValueError:
                session_uuid = None
            if session_uuid:
                row = conn.execute(
                    text("SELECT id FROM architect_sessions WHERE id = :id AND project_id = :project_id"),
                    {"id": session_uuid, "project_id": project_id},
                ).first()
                if row:
                    conn.execute(
                        text("UPDATE architect_sessions SET updated_at = NOW() WHERE id = :id"),
                        {"id": row.id},
                    )
                    return row.id
        new_id = uuid.uuid4()
        conn.execute(
            text(
                "INSERT INTO architect_sessions (id, project_id, title) VALUES (:id, :project_id, :title)"
            ),
            {"id": new_id, "project_id": project_id, "title": title},
        )
        return new_id


def append_message(
    session_id: uuid.UUID,
    project_id: str,
    role: str,
    content: str,
    metadata: Optional[Dict[str, Any]],
    embedding: Optional[Sequence[float]],
    model_name: str,
) -> uuid.UUID:
    message_id = uuid.uuid4()
    with session_scope() as conn:
        stmt = (
            text(
                """
                INSERT INTO architect_messages (id, session_id, project_id, role, content, metadata)
                VALUES (:id, :session_id, :project_id, :role, :content, :metadata)
                """
            ).bindparams(bindparam("metadata", type_=JSONB))
        )
        conn.execute(
            stmt,
            {
                "id": message_id,
                "session_id": session_id,
                "project_id": project_id,
                "role": role,
                "content": content,
                "metadata": metadata,
            },
        )
        # Note: Embeddings stored in Qdrant, not PostgreSQL
        # if embedding is not None:
        #     embedding_literal = _vector_literal(embedding)
        #     stmt_embed = (
        #         text(
        #             """
        #             INSERT INTO architect_message_embeddings (message_id, embedding, model)
        #             VALUES (:message_id, CAST(:embedding AS vector), :model)
        #             """
        #         ).bindparams(bindparam("embedding"))
        #     )
        #     conn.execute(
        #         stmt_embed,
        #         {
        #             "message_id": message_id,
        #             "embedding": embedding_literal,
        #             "model": model_name,
        #         },
        #     )
    return message_id


def fetch_recent_messages(session_id: uuid.UUID, limit: int) -> List[Dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT role, content, metadata, created_at
                FROM architect_messages
                WHERE session_id = :session_id
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {"session_id": session_id, "limit": limit},
        ).all()
    return [dict(row._mapping) for row in reversed(rows)]


def fetch_similar_messages(project_id: str, embedding: Sequence[float], limit: int) -> List[Dict[str, Any]]:
    # Note: Similarity search now done via Qdrant, not PostgreSQL
    # Return empty list for now - vector search handled by vectorstore.py
    return []
    # if limit <= 0:
    #     return []
    # embedding_literal = _vector_literal(embedding)
    # with engine.connect() as conn:
    #     stmt = (
    #         text(
    #             """
    #             SELECT m.role, m.content, m.metadata, m.created_at,
    #                    e.embedding <-> CAST(:embedding AS vector) AS distance
    #             FROM architect_message_embeddings e
    #             JOIN architect_messages m ON m.id = e.message_id
    #             WHERE m.project_id = :project_id
    #             ORDER BY distance ASC
    #             LIMIT :limit
    #             """
    #         ).bindparams(bindparam("embedding"))
    #     )
    #     rows: List[Row] = conn.execute(
    #         stmt,
    #         {
    #             "project_id": project_id,
    #             "embedding": embedding_literal,
    #             "limit": limit,
    #         },
    #     ).all()
    # return [dict(row._mapping) for row in rows]


def next_document_version(session_id: uuid.UUID) -> int:
    with engine.connect() as conn:
        current = conn.execute(
            text(
                "SELECT COALESCE(MAX(version), 0) AS version FROM architect_documents WHERE session_id = :session_id"
            ),
            {"session_id": session_id},
        ).scalar_one()
    return int(current) + 1


def record_document(
    session_id: uuid.UUID,
    project_id: str,
    version: int,
    title: str,
    summary: str,
    bucket: str,
    key: str,
    sha256_hash: str,
    size_bytes: int,
    preview: str,
    metadata: Optional[Dict[str, Any]],
) -> uuid.UUID:
    document_id = uuid.uuid4()
    with session_scope() as conn:
        stmt = (
            text(
                """
                INSERT INTO architect_documents (
                    id, session_id, project_id, version, title, summary,
                    storage_bucket, storage_key, sha256, size_bytes, preview, metadata
                ) VALUES (
                    :id, :session_id, :project_id, :version, :title, :summary,
                    :bucket, :key, :sha256, :size, :preview, :metadata
                )
                """
            ).bindparams(bindparam("metadata", type_=JSONB))
        )
        conn.execute(
            stmt,
            {
                "id": document_id,
                "session_id": session_id,
                "project_id": project_id,
                "version": version,
                "title": title,
                "summary": summary,
                "bucket": bucket,
                "key": key,
                "sha256": sha256_hash,
                "size": size_bytes,
                "preview": preview,
                "metadata": metadata,
            },
        )
    return document_id


def record_document_chunks(
    document_id: uuid.UUID,
    chunks: Iterable[Dict[str, Any]],
) -> None:
    chunk_rows = [
        {
            "id": uuid.uuid4(),
            "document_id": document_id,
            "chunk_index": chunk["index"],
            "content": chunk["content"],
            "qdrant_point_id": chunk["qdrant_point_id"],
        }
        for chunk in chunks
    ]
    if not chunk_rows:
        return
    with session_scope() as conn:
        conn.execute(
            text(
                """
                INSERT INTO architect_document_chunks (id, document_id, chunk_index, content, qdrant_point_id)
                VALUES (:id, :document_id, :chunk_index, :content, :qdrant_point_id)
                ON CONFLICT (document_id, chunk_index) DO UPDATE SET qdrant_point_id = EXCLUDED.qdrant_point_id
                """
            ),
            chunk_rows,
        )


def fetch_recent_documents(session_id: uuid.UUID, limit: int = 3) -> List[Dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT version, title, summary, preview, created_at
                FROM architect_documents
                WHERE session_id = :session_id
                ORDER BY version DESC
                LIMIT :limit
                """
            ),
            {"session_id": session_id, "limit": limit},
        ).all()
    return [dict(row._mapping) for row in rows]


def record_confluence_page(
    session_id: uuid.UUID,
    project_id: str,
    turn: int,
    page_id: str,
    page_url: str,
    page_title: str,
    space_key: str,
    qdrant_collection: str,
    qdrant_points: List[str],
) -> uuid.UUID:
    """Record a Confluence page in PostgreSQL."""
    record_id = uuid.uuid4()
    with session_scope() as conn:
        stmt = (
            text(
                """
                INSERT INTO architect_confluence_pages (
                    id, session_id, project_id, turn,
                    confluence_page_id, confluence_page_url, confluence_page_title, space_key,
                    qdrant_collection, qdrant_points
                ) VALUES (
                    :id, :session_id, :project_id, :turn,
                    :page_id, :page_url, :page_title, :space_key,
                    :collection, :points
                )
                ON CONFLICT (session_id, turn) 
                DO UPDATE SET
                    confluence_page_id = EXCLUDED.confluence_page_id,
                    confluence_page_url = EXCLUDED.confluence_page_url,
                    confluence_page_title = EXCLUDED.confluence_page_title,
                    qdrant_points = EXCLUDED.qdrant_points,
                    created_at = NOW()
                RETURNING id
                """
            ).bindparams(bindparam("points", type_=JSONB))
        )
        result = conn.execute(
            stmt,
            {
                "id": record_id,
                "session_id": session_id,
                "project_id": project_id,
                "turn": turn,
                "page_id": page_id,
                "page_url": page_url,
                "page_title": page_title,
                "space_key": space_key,
                "collection": qdrant_collection,
                "points": qdrant_points,
            },
        )
        # Get the actual ID (might be different if conflict occurred)
        row = result.first()
        if row:
            record_id = row[0]
    return record_id

# Token logging utilities
def log_token_usage(
    model_name: str,
    provider: str,
    prompt_tokens: int,
    completion_tokens: int,
    response_time_ms: Optional[int] = None,
    project_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens_requested: Optional[int] = None
):
    """Log token usage to PostgreSQL and expose Prometheus metrics."""
    import logging
    
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent / "shared"))
        from llm_usage_logger import log_llm_usage
        
        log_llm_usage(
            agent_name="architect",
            model_name=model_name,
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            response_time_ms=response_time_ms,
            project_id=project_id,
            workspace_id=workspace_id,
            temperature=temperature,
            max_tokens_requested=max_tokens_requested
        )
    except Exception as e:
        logging.warning(f"Failed to log token usage to DB: {e}")
    
    # Expose metrics to Prometheus
    try:
        from .main import llm_tokens_total, llm_cost_total, llm_requests_total
        
        # Record prompt tokens
        llm_tokens_total.labels(
            model=model_name,
            agent="architect",
            provider=provider,
            token_type="prompt"
        ).inc(prompt_tokens)
        
        # Record completion tokens
        llm_tokens_total.labels(
            model=model_name,
            agent="architect",
            provider=provider,
            token_type="completion"
        ).inc(completion_tokens)
        
        # Record total request
        llm_requests_total.labels(
            model=model_name,
            agent="architect",
            provider=provider,
            status="success"
        ).inc()
        
        # Estimate cost (approximate pricing)
        # OpenAI: GPT-4 = $0.03/1K input, $0.06/1K output
        # Claude: $3/1M input, $15/1M output
        # Gemini: $0.0005/1K input, $0.0015/1K output
        cost = 0.0
        if "gpt-4" in model_name.lower():
            cost = (prompt_tokens * 0.03 + completion_tokens * 0.06) / 1000
        elif "claude" in model_name.lower():
            cost = (prompt_tokens * 0.003 + completion_tokens * 0.015) / 1000
        elif "gemini" in model_name.lower():
            cost = (prompt_tokens * 0.0005 + completion_tokens * 0.0015) / 1000
        
        if cost > 0:
            llm_cost_total.labels(
                model=model_name,
                agent="architect",
                provider=provider
            ).inc(cost)
        
    except Exception as e:
        logging.warning(f"Failed to update Prometheus metrics: {e}")