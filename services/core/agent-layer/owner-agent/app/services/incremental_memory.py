"""Incremental memory management for long conversations.

This module provides conversation compression and summarization to maintain
context in long conversations without exceeding token limits.
"""

import logging
from typing import TYPE_CHECKING, Awaitable, Callable, List

from ..config import CONVERSATION_COMPRESSION_THRESHOLD, SUMMARY_MAX_TOKENS, SUMMARY_MODEL

if TYPE_CHECKING:
    from ..schemas import ConversationMessage, ConversationState

logger = logging.getLogger(__name__)


async def _generate_middle_summary(
    messages: List["ConversationMessage"],
    state: "ConversationState",
    call_llm_chat: Callable[..., Awaitable[str]],
) -> str:
    """
    Generate a concise summary of middle conversation messages.

    Args:
        messages: List of messages to summarize
        state: Current conversation state
        call_llm_chat: LLM client function

    Returns:
        Concise summary text preserving key decisions and context
    """
    if not messages:
        return "Sin mensajes intermedios."

    # Build transcript of messages to summarize
    transcript_parts = []
    for msg in messages:
        role = "Usuario" if msg.role == "user" else "Asistente"
        transcript_parts.append(f"{role}: {msg.content}")

    transcript = "\n".join(transcript_parts)

    # Create summarization prompt
    summary_prompt = f"""Eres un asistente que resume conversaciones de manera concisa.

Resume la siguiente conversación entre un PM (Owner Agent) y un usuario sobre un proyecto de software.

INSTRUCCIONES:
1. Identifica DECISIONES CLAVE tomadas (tecnologías, restricciones, prioridades)
2. Identifica INFORMACIÓN CRÍTICA compartida (stakeholders, objetivos, métricas)
3. Omite saludos, confirmaciones genéricas y conversación superficial
4. Formato: 3-5 párrafos concisos en español
5. Enfócate en QUÉ se decidió, no en CÓMO se conversó

CONVERSACIÓN A RESUMIR:
{transcript}

RESUMEN CONCISO:"""

    try:
        summary = await call_llm_chat(
            [
                {"role": "system", "content": "Eres un experto en resumir conversaciones técnicas de manera concisa."},
                {"role": "user", "content": summary_prompt}
            ],
            model=SUMMARY_MODEL,
            temperature=0.3,
            max_tokens=800,
        )

        logger.info(
            "[IncrementalMemory] Generated summary | session=%s | messages=%d | summary_length=%d",
            state.session_id,
            len(messages),
            len(summary),
        )

        return summary.strip()

    except Exception as exc:
        logger.error(
            "[IncrementalMemory] Failed to generate summary | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
        # Fallback: simple concatenation
        return f"Resumen de {len(messages)} mensajes: contexto de negocio y backlog en evolución."


async def maybe_compress_conversation(
    state: "ConversationState",
    call_llm_chat: Callable[..., Awaitable[str]],
    threshold: int = None,
) -> None:
    """
    Compress old messages when conversation exceeds threshold.

    Strategy:
    - Keeps first 3 messages (initial context)
    - Keeps last 20 messages (recent context)
    - Compresses middle messages into a summary

    This ensures:
    1. The agent always remembers the initial project description
    2. The agent has full context of recent interactions
    3. Token limits are respected in long conversations

    Args:
        state: Current conversation state
        call_llm_chat: LLM client function
        threshold: Message count threshold (default from config)
    """
    if threshold is None:
        threshold = CONVERSATION_COMPRESSION_THRESHOLD

    message_count = len(state.conversation)

    if message_count <= threshold:
        logger.debug(
            "[IncrementalMemory] No compression needed | session=%s | count=%d | threshold=%d",
            state.session_id,
            message_count,
            threshold,
        )
        return

    logger.info(
        "[IncrementalMemory] Starting conversation compression | session=%s | count=%d | threshold=%d",
        state.session_id,
        message_count,
        threshold,
    )

    try:
        # Extract message segments
        first_messages = state.conversation[:3]
        middle_messages = state.conversation[3:-20]
        recent_messages = state.conversation[-20:]

        if not middle_messages:
            logger.info(
                "[IncrementalMemory] No middle messages to compress | session=%s",
                state.session_id,
            )
            return

        # Generate summary of middle section
        summary_text = await _generate_middle_summary(middle_messages, state, call_llm_chat)

        # Create synthetic summary message
        from ..schemas import ConversationMessage
        from datetime import datetime

        summary_message = ConversationMessage(
            role="system",
            content=(
                f"[RESUMEN AUTOMÁTICO DE {len(middle_messages)} MENSAJES ANTERIORES]\n\n"
                f"{summary_text}\n\n"
                f"[FIN DEL RESUMEN - Conversación reciente continúa abajo]"
            ),
            timestamp=middle_messages[0].timestamp if middle_messages else datetime.utcnow(),
        )

        # Rebuild conversation with compression
        original_count = len(state.conversation)
        state.conversation = first_messages + [summary_message] + recent_messages
        new_count = len(state.conversation)

        logger.info(
            "[IncrementalMemory] Compression complete | session=%s | "
            "original=%d | compressed=%d | saved=%d messages | summary_length=%d",
            state.session_id,
            original_count,
            new_count,
            original_count - new_count,
            len(summary_text),
        )

    except Exception as exc:
        logger.error(
            "[IncrementalMemory] Compression failed (non-critical) | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
        # Don't raise - compression failure shouldn't break the conversation
