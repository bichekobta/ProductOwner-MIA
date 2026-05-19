"""Conversation endpoint."""

import logging

from fastapi import APIRouter

from ..schemas import ConversationRequest, ConversationResponse
from ..services.orchestration import owner_reply as _owner_reply
from ..services.state_management import get_state_for as _state_for

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/v1/conversation", response_model=ConversationResponse)
async def converse(request: ConversationRequest) -> ConversationResponse:
    """
    Handle message exchange with the user via the orchestrator.
    """
    state = _state_for(request.session_id)
    logger.info(
        "[OwnerAgent] Incoming message | session=%s | step=%s",
        request.session_id,
        state.step,
    )

    # Log del project_context recibido, especialmente retrieved_context
    project_context = request.project_context or {}
    retrieved_context = project_context.get("retrieved_context", [])
    logger.info(
        "[OwnerAgent] Received project_context | session=%s | project_context_keys=%s | retrieved_context_count=%d",
        request.session_id,
        list(project_context.keys()),
        len(retrieved_context) if isinstance(retrieved_context, list) else 0,
    )

    if (
        retrieved_context
        and isinstance(retrieved_context, list)
        and len(retrieved_context) > 0
    ):
        logger.info(
            "[OwnerAgent] Retrieved context items | session=%s | items=%s",
            request.session_id,
            [
                (
                    {
                        "score": item.get("score"),
                        "source": item.get("source")
                        or item.get("source_type")
                        or (item.get("metadata", {}) or {}).get("source"),
                        "role": item.get("role"),
                        "content_preview": (
                            (
                                (
                                    item.get("content")
                                    or item.get("chunk_text")
                                    or item.get("text")
                                    or ""
                                )[:100]
                            )
                            + "..."
                            if len(
                                (
                                    item.get("content")
                                    or item.get("chunk_text")
                                    or item.get("text")
                                    or ""
                                )
                            )
                            > 100
                            else (
                                item.get("content")
                                or item.get("chunk_text")
                                or item.get("text")
                                or ""
                            )
                        ),
                    }
                    if isinstance(item, dict)
                    else {}
                )
                for item in retrieved_context[:3]
            ],
        )
    else:
        logger.debug(
            "[OwnerAgent] No retrieved_context received | session=%s | retrieved_context=%s",
            request.session_id,
            retrieved_context,
        )

    response = await _owner_reply(state, request.message, project_context)
    logger.info(
        "[OwnerAgent] Responding with %d message(s) | handoff=%s | session=%s",
        len(response.messages),
        response.handoff_ready,
        request.session_id,
    )
    return response
