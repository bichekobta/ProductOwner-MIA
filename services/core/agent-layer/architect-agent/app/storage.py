"""MinIO utilities for architecture documents."""

from __future__ import annotations

import hashlib
import io
from typing import Optional, Tuple

from minio import Minio
from minio.commonconfig import ENABLED
from minio.error import S3Error
from minio.versioningconfig import VersioningConfig

from .config import settings

# Lazy initialization to avoid errors if settings are not configured
_client: Optional[Minio] = None


def _get_client() -> Minio:
    """Get or create MinIO client with lazy initialization."""
    global _client
    if _client is not None:
        return _client
    
    if not settings.minio.endpoint:
        raise RuntimeError(
            "MinIO endpoint not configured. Set ARCHITECT_MINIO_ENDPOINT or MINIO_ENDPOINT"
        )
    
    _client = Minio(
        settings.minio.endpoint,
        access_key=settings.minio.access_key,
        secret_key=settings.minio.secret_key,
        secure=settings.minio.secure,
    )
    return _client


def ensure_bucket(bucket: str) -> None:
    try:
        client = _get_client()
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            client.set_bucket_versioning(bucket, VersioningConfig(ENABLED))
    except S3Error as exc:  # pragma: no cover - remote dependency
        raise RuntimeError(f"Unable to ensure MinIO bucket '{bucket}': {exc}") from exc


def store_markdown(bucket: str, object_name: str, content: str) -> Tuple[str, int]:
    ensure_bucket(bucket)
    data = content.encode("utf-8")
    sha256_hash = hashlib.sha256(data).hexdigest()
    stream = io.BytesIO(data)
    length = len(data)
    try:
        client = _get_client()
        client.put_object(
            bucket,
            object_name,
            stream,
            length,
            content_type="text/markdown",
        )
    except S3Error as exc:  # pragma: no cover - remote dependency
        raise RuntimeError(f"Failed to upload document to MinIO: {exc}") from exc
    return sha256_hash, length

