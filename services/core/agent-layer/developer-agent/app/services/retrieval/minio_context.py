from __future__ import annotations

import io
import logging
from typing import Any, Dict, List, Optional

from minio.error import S3Error

from app.services.workspace.minio_utils import get_minio_client

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def fetch_project_documents(
    bucket: Optional[str],
    project_id: Optional[str],
    *,
    max_files_per_agent: int = 5,
    max_bytes: int = 16000,
) -> List[Dict[str, Any]]:
    """Download recent Owner/Architect documents from MinIO for developer context."""

    if not bucket or not project_id:
        logger.info(
            "[DeveloperMinIO] Skipping fetch due to missing bucket/project | bucket=%s | project=%s",
            bucket,
            project_id,
        )
        return []

    client = get_minio_client()
    if client is None:
        logger.warning("[DeveloperMinIO] MinIO client unavailable; cannot fetch documents")
        return []

    project_segment = project_id.strip("/")
    base_prefixes = [f"{project_segment}/"]
    nested_prefix = f"{project_segment}/{project_segment}/"
    if nested_prefix not in base_prefixes:
        base_prefixes.append(nested_prefix)

    documents: List[Dict[str, Any]] = []
    agents = ["Architect", "Owner"]
    seen_objects = set()

    logger.info(
        "[DeveloperMinIO] Fetching documents | bucket=%s | project=%s | bases=%s | agents=%s",
        bucket,
        project_id,
        base_prefixes,
        agents,
    )

    for base_prefix in base_prefixes:
        for agent in agents:
            prefix = f"{base_prefix}{agent}/"
            try:
                objects = sorted(
                    list(client.list_objects(bucket, prefix=prefix, recursive=True)),
                    key=lambda obj: obj.last_modified,
                    reverse=True,
                )
                logger.info(
                    "[DeveloperMinIO] Listed %s objects for prefix %s (bucket=%s)",
                    len(objects),
                    prefix,
                    bucket,
                )
            except S3Error as exc:
                logger.warning(
                    "[DeveloperMinIO] Failed to list objects for %s in bucket %s: %s",
                    prefix,
                    bucket,
                    exc,
                )
                continue

            for obj in objects:
                if obj.object_name in seen_objects:
                    continue
                seen_objects.add(obj.object_name)
                content = _download_object_text(client, bucket, obj.object_name, max_bytes)
                documents.append(
                    {
                        "agent": agent,
                        "bucket": bucket,
                        "base_prefix": base_prefix,
                        "object_name": obj.object_name,
                        "size": obj.size,
                        "last_modified": getattr(obj, "last_modified", None),
                        "content": content,
                    }
                )
                logger.info(
                    "[DeveloperMinIO] Loaded object %s bytes=%s agent=%s prefix=%s",
                    obj.object_name,
                    obj.size,
                    agent,
                    base_prefix,
                )
                if sum(1 for doc in documents if doc["agent"] == agent) >= max_files_per_agent:
                    break

    return documents


def _download_object_text(client, bucket: str, object_name: str, max_bytes: int) -> str:
    """Download object content capped at max_bytes."""

    response = None
    try:
        response = client.get_object(bucket, object_name)
        data = response.read(max_bytes + 1)
        text = data.decode("utf-8", errors="ignore")
        if len(text) > max_bytes:
            text = text[:max_bytes]
        return text
    except Exception as exc:  # pragma: no cover - remote dependency
        logger.warning(
            "[DeveloperMinIO] Failed to download %s from bucket %s: %s",
            object_name,
            bucket,
            exc,
        )
        return ""
    finally:
        if response:
            response.close()
            response.release_conn()
