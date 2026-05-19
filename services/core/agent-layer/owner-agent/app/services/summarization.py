"""Summarization services for generating structured conversation summaries."""

import json
import logging
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict

from ..config import (
    SUMMARY_JSON_REMINDER,
    SUMMARY_MAX_RETRIES,
    SUMMARY_MAX_TOKENS,
    SUMMARY_MODEL,
    SUMMARY_TEMPERATURE,
)
from ..json_schemas import SUMMARY_RESPONSE_SCHEMA
from ..prompts import (
    CONVERSATION_SUMMARY_PROMPT_PARTS,
    CONVERSATION_SUMMARY_SYSTEM_PROMPT,
)
from .json_parsing import extract_json_block
from .state_management import conversation_as_transcript

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def summarize_conversation(
    state: "ConversationState",
    project_context: Dict[str, Any] | None,
    call_llm_chat: Callable[..., Awaitable[str]],
) -> Dict[str, Any]:
    """Generate structured final summary with LLM (epics, stories, stakeholders, etc.). Use SUMMARY_MODEL."""
    transcript = conversation_as_transcript(state)
    project_name = project_context.get("project_name") if project_context else None

    summary_prompt_parts = CONVERSATION_SUMMARY_PROMPT_PARTS.copy()

    if project_name:
        summary_prompt_parts.append(f"\nNombre del proyecto: {project_name}")

    summary_prompt_parts.append("\nTranscripción de la conversación:\n")
    summary_prompt_parts.append(transcript if transcript else "Sin mensajes previos.")

    base_messages = [
        {
            "role": "system",
            "content": CONVERSATION_SUMMARY_SYSTEM_PROMPT,
        },
        {
            "role": "system",
            "content": SUMMARY_JSON_REMINDER,
        },
        {"role": "user", "content": "\n".join(summary_prompt_parts)},
    ]

    logger.info(
        "[OwnerAgent/PMO] Generating structured project breakdown | session=%s | turns=%s",
        state.session_id,
        len(state.conversation),
    )

    last_error: json.JSONDecodeError | None = None
    raw_summary: str | None = None

    for attempt in range(1, SUMMARY_MAX_RETRIES + 1):
        summary_messages = list(base_messages)
        if attempt > 1:
            summary_messages.append(
                {
                    "role": "system",
                    "content": "El intento anterior devolvió un JSON inválido. "
                    "Responde solo con un objeto JSON válido y completo.",
                }
            )

        raw_summary = await call_llm_chat(
            summary_messages,
            model=SUMMARY_MODEL,
            temperature=SUMMARY_TEMPERATURE,
            max_tokens=SUMMARY_MAX_TOKENS,
            response_mime_type="application/json",
            response_json_schema=SUMMARY_RESPONSE_SCHEMA,
        )

        try:
            return extract_json_block(raw_summary)
        except json.JSONDecodeError as exc:
            last_error = exc
            logger.warning(
                "Failed to parse summary JSON (attempt %s/%s) | session=%s | error=%s",
                attempt,
                SUMMARY_MAX_RETRIES,
                state.session_id,
                exc,
            )

    # Exhausted retries
    logger.error(
        "Failed to parse summary JSON after %s attempts | session=%s | error=%s | raw=%s",
        SUMMARY_MAX_RETRIES,
        state.session_id,
        last_error,
        raw_summary,
    )
    raise last_error
