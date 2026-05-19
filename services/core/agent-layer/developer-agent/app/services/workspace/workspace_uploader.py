"""MinIO upload helpers for developer agent."""

from __future__ import annotations

import io
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from .minio_utils import ensure_bucket, get_minio_client

logger = logging.getLogger(__name__)


def upload_workspace_tree(
    *,
    base_dir: str,
    bucket: str,
    project_id: Optional[str],
    session_id: Optional[str],
    thread_id: Optional[str],
    ignore_dirs: List[str],
    ignore_files: List[str],
) -> Dict[str, Any]:
    client = get_minio_client()
    if client is None:
        raise RuntimeError("MinIO client unavailable")
    ensure_bucket(client, bucket)

    prefix = f"{project_id}/Developer" if project_id else "Developer"
    uploaded = 0
    errors: List[str] = []
    base_path = Path(base_dir)
    if not base_path.exists():
        return {"uploaded_count": 0, "errors": ["workspace not found"]}

    for dirpath, dirs, files in os.walk(base_path):
        dirs[:] = [d for d in dirs if d not in set(ignore_dirs)]
        for file in files:
            if file in ignore_files:
                continue
            file_path = Path(dirpath) / file
            rel_path = file_path.relative_to(base_path).as_posix()
            object_name = f"{prefix}/{rel_path}"
            try:
                data = file_path.read_bytes()
                client.put_object(
                    bucket,
                    object_name,
                    io.BytesIO(data),
                    length=len(data),
                    content_type="application/octet-stream",
                )
                uploaded += 1
            except Exception as exc:
                errors.append(f"{rel_path}: {exc}")

    return {
        "uploaded_count": uploaded,
        "errors": errors[:10],
        "bucket": bucket,
        "prefix": prefix,
        "session_id": session_id,
        "thread_id": thread_id,
    }


def upload_files_from_memory(
    *,
    files: List[Dict[str, str]],
    bucket: str,
    prefix: str,
) -> Dict[str, Any]:
    client = get_minio_client()
    if client is None:
        raise RuntimeError("MinIO client unavailable")
    ensure_bucket(client, bucket)

    uploaded = 0
    errors: List[str] = []
    for file_info in files:
        path = file_info.get("path", "")
        content = file_info.get("content", "")
        if not path:
            continue
        object_name = f"{prefix.rstrip('/')}/{path}"
        data = content.encode("utf-8")
        try:
            client.put_object(
                bucket,
                object_name,
                io.BytesIO(data),
                length=len(data),
                content_type="text/plain",
            )
            uploaded += 1
        except Exception as exc:
            errors.append(f"{path}: {exc}")

    return {
        "uploaded_count": uploaded,
        "errors": errors[:10],
        "bucket": bucket,
        "prefix": prefix,
    }
