"""Persistence services for storing artifacts and documents."""

import logging
from typing import Any, Dict, Optional

import httpx

from ..config import STORAGE_SERVICE_URL
from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def upload_owner_requirements_artifact(
    project_id: str,
    filename: str,
    document_content: str,
    state: ConversationState,
    project_name: str,
) -> Optional[Dict[str, Any]]:
    """Sube documento a MinIO vía storage-service (async, manejo de errores)."""
    if not project_id or not document_content:
        return None

    payload = {
        "agent": "Owner",
        "filename": filename,
        "content": document_content,
        "content_type": "text/markdown",
        "metadata": {
            "session_id": state.session_id,
            "turn": state.step,
            "project_name": project_name,
            "completed": state.completed,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{STORAGE_SERVICE_URL}/v1/projects/{project_id}/artifacts",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            logger.info(
                "[OwnerAgent] Uploaded requirements document to MinIO | session=%s | object=%s",
                state.session_id,
                data.get("object_name"),
            )
            return data
    except Exception as exc:
        logger.error(
            "Failed to upload requirements document to MinIO | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
    return None
