"""Completion detection services for identifying conversation finalization."""

import logging
from typing import TYPE_CHECKING, Awaitable, Callable

from ..config import CONVERSATION_MODEL
from ..prompts import FINALIZATION_DETECTION_PROMPT_TEMPLATE

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def user_requests_completion(
    state: "ConversationState",
    user_message: str,
    call_llm_chat: Callable[..., Awaitable[str]],
) -> bool:
    """
    Detect if the user wants to finalize the conversation and create the backlog in Jira using LLM.

    Performs validation checks to ensure:
    1. Sufficient business context has been captured
    2. Backlog is structured with epics and stories
    3. The agent is ready to execute Jira/Confluence integration

    This prevents premature finalization and ensures quality deliverables.
    """
    # Early validation checks
    if state.completed:
        logger.debug(
            "[FinalizationDetection] Already completed | session=%s",
            state.session_id,
        )
        return False

    if state.step < 2:
        logger.debug(
            "[FinalizationDetection] Too early (step < 2) | session=%s | step=%d",
            state.session_id,
            state.step,
        )
        return False

    if not any(msg.role == "assistant" for msg in state.conversation):
        logger.debug(
            "[FinalizationDetection] No assistant messages yet | session=%s",
            state.session_id,
        )
        return False

    # CRITICAL: Verify sufficient business context captured
    has_business_context = bool(
        state.business_objective and
        state.target_users and
        state.overview
    )

    if not has_business_context:
        logger.warning(
            "[FinalizationDetection] Insufficient business context | session=%s | "
            "business_objective=%s | target_users=%s | overview=%s",
            state.session_id,
            bool(state.business_objective),
            bool(state.target_users),
            bool(state.overview),
        )
        return False

    # CRITICAL: Verify backlog is structured
    has_backlog = bool(state.epics and len(state.epics) > 0)

    if not has_backlog:
        logger.warning(
            "[FinalizationDetection] No backlog created | session=%s | epics=%d",
            state.session_id,
            len(state.epics) if state.epics else 0,
        )
        return False

    # Verify epics have user stories
    total_stories = sum(
        len(epic.get("user_stories", []))
        for epic in state.epics
        if isinstance(epic, dict)
    )

    if total_stories == 0:
        logger.warning(
            "[FinalizationDetection] Epics exist but no stories | session=%s | epics=%d | stories=%d",
            state.session_id,
            len(state.epics),
            total_stories,
        )
        return False

    logger.info(
        "[FinalizationDetection] Prerequisites check passed | session=%s | "
        "business_context=✓ | epics=%d | stories=%d",
        state.session_id,
        len(state.epics),
        total_stories,
    )

    # Build prompt for the LLM
    detection_prompt = FINALIZATION_DETECTION_PROMPT_TEMPLATE.format(
        user_message=user_message, epics_count=len(state.epics)
    )

    try:
        messages = [
            {
                "role": "system",
                "content": "Eres un clasificador de intenciones. Responde únicamente SI o NO.",
            },
            {"role": "user", "content": detection_prompt},
        ]

        response = await call_llm_chat(
            messages,
            model=CONVERSATION_MODEL,
            temperature=0.0,  # Temperature 0 for deterministic response
            max_tokens=10,
        )

        # Normalize response
        response_clean = response.strip().upper()
        should_finalize = response_clean == "SI" or response_clean == "SÍ"

        logger.info(
            "[FinalizationDetection] LLM response: %s | Should finalize: %s",
            response_clean,
            should_finalize,
        )

        return should_finalize

    except Exception as e:
        logger.error("[FinalizationDetection] Error using LLM: %s", e, exc_info=True)
        # Return False if LLM detection fails
        return False
