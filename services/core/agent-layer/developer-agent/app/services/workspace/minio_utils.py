"""MinIO client helper for developer agent."""

from __future__ import annotations

import logging
import os
from typing import Optional
from urllib.parse import urlparse

from minio import Minio

logger = logging.getLogger(__name__)


def _normalize_minio_endpoint(endpoint: str) -> tuple[str, bool]:
    parsed = urlparse(
        endpoint if "://" in endpoint else f"http://{endpoint}"
    )
    host = parsed.netloc or parsed.path or parsed.hostname or endpoint
    secure_default = parsed.scheme == "https"
    secure_override = os.getenv("MINIO_SECURE")
    secure = (
        secure_override.lower() == "true"
        if secure_override is not None
        else secure_default
    )
    return host, secure


def get_minio_client() -> Optional[Minio]:
    endpoint = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "")
    secret_key = os.getenv("MINIO_SECRET_KEY", "")
    if not endpoint or not access_key or not secret_key:
        logger.warning(
            "[MinIO] Missing endpoint or credentials; MINIO_ENDPOINT=%s",
            endpoint,
        )
        return None
    host, secure = _normalize_minio_endpoint(endpoint)
    try:
        return Minio(host, access_key=access_key, secret_key=secret_key, secure=secure)
    except Exception as exc:
        logger.error("[MinIO] Failed to create client: %s", exc)
        return None


def ensure_bucket(client: Minio, bucket: str) -> None:
    try:
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            logger.info("[MinIO] Created bucket %s", bucket)
    except Exception as exc:
        logger.error("[MinIO] Failed to ensure bucket %s: %s", bucket, exc)
        raise
