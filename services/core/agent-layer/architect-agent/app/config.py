"""Runtime settings for the architect agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional
from urllib.parse import urlparse

from libs.vectorstore.qdrant_store import DistanceMetric


def _env(name: str, default: Optional[str] = None) -> str:
    value = os.getenv(name, default)
    if value is None:
        raise RuntimeError(f"Environment variable {name} is required")
    return value


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw is not None else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw is not None else default


def _env_list(name: str) -> List[str]:
    raw = os.getenv(name)
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _normalize_minio_endpoint(
    endpoint: str, secure_flag: bool, secure_override: bool
) -> tuple[str, bool]:
    if not endpoint:
        raise RuntimeError("MinIO endpoint must be provided")
    if "://" not in endpoint:
        return endpoint, secure_flag
    parsed = urlparse(endpoint)
    host = parsed.netloc or parsed.hostname or parsed.path
    if not host:
        raise RuntimeError(f"Invalid MinIO endpoint: {endpoint}")
    normalized_secure = secure_flag if secure_override else parsed.scheme == "https"
    return host, normalized_secure


@dataclass(slots=True)
class ChatSettings:
    model: str
    temperature: float
    max_tokens: int
    fallbacks: List[str]


@dataclass(slots=True)
class EmbeddingSettings:
    model: str
    dimension: int


@dataclass(slots=True)
class MinioSettings:
    endpoint: str
    access_key: str
    secret_key: str
    secure: bool
    bucket: str
    prefix: str


@dataclass(slots=True)
class QdrantSettings:
    url: str
    api_key: Optional[str]
    collection: str
    vector_name: str
    distance: DistanceMetric
    timeout: float
    on_disk_payload: bool


@dataclass(slots=True)
class DatabaseSettings:
    url: str


@dataclass(slots=True)
class AgentSettings:
    llm_gateway_url: str
    embeddings_service_url: str
    chat: ChatSettings
    embedding: EmbeddingSettings
    minio: MinioSettings
    qdrant: QdrantSettings
    database: DatabaseSettings
    chunk_size: int
    chunk_overlap: int
    qdrant_top_k: int
    memory_similar_messages: int
    summary_model: Optional[str]

    @classmethod
    def from_env(cls) -> "AgentSettings":
        llm_gateway_url = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8080")
        embeddings_service_url = os.getenv("EMBEDDINGS_SERVICE_URL", "http://embeddings-service:8210")

        chat_model = os.getenv("ARCHITECT_CHAT_MODEL", os.getenv("ARCHITECT_MODEL", "gpt-4o-mini"))
        temperature = _env_float("ARCHITECT_CHAT_TEMPERATURE", 0.2)
        max_tokens = _env_int("ARCHITECT_CHAT_MAX_TOKENS", 2200)
        fallbacks = _env_list("ARCHITECT_CHAT_FALLBACKS")

        embedding_model = os.getenv("ARCHITECT_EMBEDDING_MODEL", os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"))
        embedding_dim = _env_int("ARCHITECT_EMBEDDING_DIM", 1536)

        minio_endpoint = _env("ARCHITECT_MINIO_ENDPOINT", os.getenv("MINIO_ENDPOINT"))
        minio_access_key = _env("ARCHITECT_MINIO_ACCESS_KEY", os.getenv("MINIO_ACCESS_KEY"))
        minio_secret_key = _env("ARCHITECT_MINIO_SECRET_KEY", os.getenv("MINIO_SECRET_KEY"))
        minio_secure_raw = os.getenv("ARCHITECT_MINIO_SECURE")
        global_minio_secure_raw = os.getenv("MINIO_SECURE") if minio_secure_raw is None else None
        minio_secure = _env_bool(
            "ARCHITECT_MINIO_SECURE", _env_bool("MINIO_SECURE", False)
        )
        secure_override = minio_secure_raw is not None or global_minio_secure_raw is not None
        minio_endpoint, minio_secure = _normalize_minio_endpoint(
            minio_endpoint, minio_secure, secure_override
        )
        minio_bucket = os.getenv("ARCHITECT_MINIO_BUCKET", "architect-designs")
        minio_prefix = os.getenv("ARCHITECT_MINIO_PREFIX", "designs")

        qdrant_url = _env("ARCHITECT_QDRANT_URL", os.getenv("QDRANT_URL"))
        qdrant_api_key = os.getenv("ARCHITECT_QDRANT_API_KEY", os.getenv("QDRANT_API_KEY"))
        qdrant_collection = _env("ARCHITECT_QDRANT_COLLECTION", os.getenv("QDRANT_COLLECTION"))
        qdrant_vector_name = os.getenv("ARCHITECT_QDRANT_VECTOR_NAME", "architect-doc")
        distance_name = os.getenv("ARCHITECT_QDRANT_DISTANCE", "cosine").lower()
        distance = (
            DistanceMetric(distance_name)
            if distance_name in DistanceMetric._value2member_map_
            else DistanceMetric.COSINE
        )
        qdrant_timeout = _env_float("ARCHITECT_QDRANT_TIMEOUT", 10.0)
        qdrant_on_disk_payload = _env_bool("ARCHITECT_QDRANT_ON_DISK_PAYLOAD", True)

        raw_database_url = (
            os.getenv("ARCHITECT_DATABASE_URL")
            or os.getenv("DATABASE_URL")
            or os.getenv("STORAGE_DATABASE_URL")
        )
        if not raw_database_url:
            raise RuntimeError(
                "ARCHITECT_DATABASE_URL (or DATABASE_URL / STORAGE_DATABASE_URL) must be set"
            )
        database_url = raw_database_url

        chunk_size = _env_int("ARCHITECT_CHUNK_SIZE", 1400)
        chunk_overlap = _env_int("ARCHITECT_CHUNK_OVERLAP", 200)
        qdrant_top_k = _env_int("ARCHITECT_QDRANT_TOP_K", 8)
        memory_similar_messages = _env_int("ARCHITECT_MEMORY_MESSAGES", 6)
        summary_model = os.getenv("ARCHITECT_SUMMARY_MODEL")

        return cls(
            llm_gateway_url=llm_gateway_url,
            embeddings_service_url=embeddings_service_url,
            chat=ChatSettings(
                model=chat_model,
                temperature=temperature,
                max_tokens=max_tokens,
                fallbacks=fallbacks,
            ),
            embedding=EmbeddingSettings(
                model=embedding_model,
                dimension=embedding_dim,
            ),
            minio=MinioSettings(
                endpoint=minio_endpoint,
                access_key=minio_access_key,
                secret_key=minio_secret_key,
                secure=minio_secure,
                bucket=minio_bucket,
                prefix=minio_prefix,
            ),
            qdrant=QdrantSettings(
                url=qdrant_url,
                api_key=qdrant_api_key,
                collection=qdrant_collection,
                vector_name=qdrant_vector_name,
                distance=distance,
                timeout=qdrant_timeout,
                on_disk_payload=qdrant_on_disk_payload,
            ),
            database=DatabaseSettings(url=database_url),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            qdrant_top_k=qdrant_top_k,
            memory_similar_messages=memory_similar_messages,
            summary_model=summary_model,
        )


settings = AgentSettings.from_env()
