"""State management services for conversation state and messages."""

import logging
from datetime import datetime
from typing import Any, Dict, List

from ..schemas import ConversationMessage, ConversationState

logger = logging.getLogger(__name__)

# Global conversation state storage
_CONVERSATIONS: Dict[str, ConversationState] = {}


def get_state_for(session_id: str) -> ConversationState:
    """Get or create conversation state for a session."""
    state = _CONVERSATIONS.get(session_id)
    if state is None:
        state = ConversationState(session_id=session_id)
        _CONVERSATIONS[session_id] = state
        logger.info("[OwnerAgent] New conversation created | session=%s", session_id)
    return state


def hydrate_state_from_project_context(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> None:
    """
    Merge owner workflow data from the orchestrator into the local state.

    This keeps the in-memory state aligned with the canonical session context,
    especially on the first interaction or after service restarts.
    """
    if not project_context:
        return

    session_ctx = project_context.get("session_context")
    if not isinstance(session_ctx, dict):
        return

    workflow = session_ctx.get("workflow")
    if not isinstance(workflow, dict):
        return

    owner_snapshot = workflow.get("owner")
    if not isinstance(owner_snapshot, dict) or not owner_snapshot:
        return

    fields_to_copy = [
        "current_phase",
        "business_objective",
        "target_users",
        "success_metrics",
        "overview",
        "key_requirements",
        "constraints",
        "stakeholders",
        "open_questions",
        "step",
        "completed",
        "awaiting_confirmation",
        "recap_shown",
        "functional_diagram",
        "conversation",  # Added to persist full conversation history
    ]

    updated_fields: List[str] = []

    for field in fields_to_copy:
        if field not in owner_snapshot:
            continue
        value = owner_snapshot[field]

        if field == "step":
            if isinstance(value, int):
                state.step = value
                updated_fields.append("step")
            continue

        if field == "current_phase":
            if isinstance(value, str) and value:
                state.current_phase = value
                updated_fields.append("current_phase")
            continue

        if field in {"completed", "awaiting_confirmation", "recap_shown"}:
            if isinstance(value, bool):
                setattr(state, field, value)
                updated_fields.append(field)
            continue

        setattr(state, field, value)
        updated_fields.append(field)

    if "risks" in owner_snapshot:
        state.risks = owner_snapshot.get("risks")
        updated_fields.append("risks")

    epics = owner_snapshot.get("epics")
    if isinstance(epics, list):
        state.epics = epics
        updated_fields.append("epics")

    # Restore conversation history from orchestrator (critical for context preservation)
    if "conversation" in owner_snapshot and isinstance(owner_snapshot["conversation"], list):
        try:
            conversation_data = owner_snapshot["conversation"]
            restored_messages = []
            for msg_data in conversation_data:
                if isinstance(msg_data, dict):
                    restored_messages.append(ConversationMessage(**msg_data))
                elif hasattr(msg_data, "role") and hasattr(msg_data, "content"):
                    # Already a ConversationMessage object
                    restored_messages.append(msg_data)

            if restored_messages:
                state.conversation = restored_messages
                updated_fields.append("conversation")
                logger.info(
                    "[OwnerAgent] Restored conversation history | session=%s | messages=%d",
                    state.session_id,
                    len(restored_messages),
                )
        except Exception as conv_error:
            logger.warning(
                "[OwnerAgent] Failed to restore conversation history | session=%s | error=%s",
                state.session_id,
                conv_error,
            )

    if updated_fields:
        logger.info(
            "[OwnerAgent] Hydrated state from orchestrator | session=%s | fields=%s",
            state.session_id,
            updated_fields,
        )


def append_message(state: ConversationState, role: str, content: str) -> None:
    """Append a message to the conversation state."""
    state.conversation.append(ConversationMessage(role=role, content=content))
    state.updated_at = datetime.utcnow()


def conversation_messages_for_llm(
    state: ConversationState, *, limit: int = None
) -> List[Dict[str, str]]:
    """
    Convert recent conversation messages to LLM format with intelligent windowing.

    Strategy:
    - If total messages <= limit, return all messages
    - If total messages > limit, return:
      * First 3 messages (initial context)
      * System summary message (if present after compression)
      * Last (limit - 3) messages (recent context)

    This ensures the LLM always has:
    1. Initial project context from the first messages
    2. Compressed middle history (if conversation was compressed)
    3. Recent conversation for immediate context

    Args:
        state: Current conversation state
        limit: Maximum number of messages (default from config: 30)

    Returns:
        List of message dicts with role and content
    """
    # Import config here to avoid circular dependency
    try:
        from ..config import CONVERSATION_WINDOW_SIZE
        if limit is None:
            limit = CONVERSATION_WINDOW_SIZE
    except ImportError:
        # Fallback if config not available
        if limit is None:
            limit = 30

    total_messages = len(state.conversation)

    # If within limit, return all messages
    if total_messages <= limit:
        return [{"role": msg.role, "content": msg.content} for msg in state.conversation]

    # Strategy for long conversations:
    # Keep first 3 (initial context) + last (limit - 3) (recent context)
    first_messages = state.conversation[:3]
    recent_messages = state.conversation[-(limit - 3):]

    # Check if there's a system summary in recent messages (from compression)
    # If so, we already have middle context compressed
    has_summary = any(
        msg.role == "system" and "[RESUMEN AUTOMÁTICO" in msg.content
        for msg in recent_messages
    )

    if has_summary:
        # Summary already in recent messages, just combine first + recent
        combined = first_messages + recent_messages
    else:
        # No summary yet, but conversation is long - add a note about missing middle
        middle_count = total_messages - len(first_messages) - len(recent_messages)

        if middle_count > 0:
            # Create a simple note about the gap (compression will handle this later)
            gap_note = ConversationMessage(
                role="system",
                content=f"[Nota: {middle_count} mensajes intermedios - contexto preservado en estado estructurado]",
                timestamp=datetime.utcnow()
            )
            combined = first_messages + [gap_note] + recent_messages
        else:
            combined = first_messages + recent_messages

    logger.debug(
        "[OwnerAgent] Prepared messages for LLM | session=%s | total=%d | limit=%d | selected=%d",
        state.session_id,
        total_messages,
        limit,
        len(combined),
    )

    return [{"role": msg.role, "content": msg.content} for msg in combined]


def conversation_as_transcript(state: ConversationState) -> str:
    """Convert conversation state to a text transcript with timestamps."""
    lines: List[str] = []
    for message in state.conversation:
        speaker = "Usuario" if message.role == "user" else "Asistente"
        timestamp = message.timestamp.isoformat()
        lines.append(f"[{timestamp}] {speaker}: {message.content}")
    return "\n".join(lines)
