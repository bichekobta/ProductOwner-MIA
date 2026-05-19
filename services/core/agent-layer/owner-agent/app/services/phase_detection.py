"""Phase transition detection services."""

import logging
from typing import TYPE_CHECKING, Awaitable, Callable

from ..config import CONVERSATION_MODEL
from ..prompts import PHASE_TRANSITION_DETECTION_PROMPT_TEMPLATE

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def should_transition_to_backlog_phase(
    state: "ConversationState",
    user_message: str,
    call_llm_chat: Callable[..., Awaitable[str]],
) -> bool:
    """
    Detect if it's time to transition from business_context phase to backlog_creation phase.

    Returns True if:
    - Currently in business_context phase
    - Has enough business context information (STRICT validation)
    - User is starting to mention functionalities or explicitly requests to move to features

    STRICT CRITERIA:
    1. business_objective must be clearly defined (not vague like "make a calculator")
    2. target_users must be identified
    3. At least ONE of: problem, stakeholders, constraints, or metrics must be defined
    4. User message must indicate readiness to advance (mentions features or requests to proceed)
    """
    # Only check transition if currently in business_context phase
    if state.current_phase != "business_context":
        return False

    # Need at least 2 turns to gather meaningful context (stricter than before)
    if state.step < 2:
        logger.info(
            "[PhaseTransition] Not enough turns for transition | session=%s | step=%d (minimum 2 required)",
            state.session_id,
            state.step,
        )
        return False

    # STRICT VALIDATION: Check if we have the MINIMUM required context
    has_objective = state.business_objective and len(state.business_objective.strip()) > 20
    has_users = state.target_users and len(state.target_users.strip()) > 5
    has_additional_context = any([
        state.stakeholders and len(state.stakeholders.strip()) > 5,
        state.constraints and len(state.constraints.strip()) > 10,
        state.success_metrics and len(state.success_metrics.strip()) > 10,
        state.risks and len(state.risks) > 0,
    ])

    if not (has_objective and has_users and has_additional_context):
        logger.info(
            "[PhaseTransition] Insufficient context for transition | session=%s | has_objective=%s | has_users=%s | has_additional_context=%s",
            state.session_id,
            has_objective,
            has_users,
            has_additional_context,
        )
        return False

    # Format context information
    business_objective = state.business_objective or "No especificado"
    target_users = state.target_users or "No especificado"
    stakeholders = state.stakeholders or "No especificado"
    constraints = state.constraints or "Ninguna"
    risks_count = len(state.risks) if state.risks else 0

    # Build detection prompt
    detection_prompt = PHASE_TRANSITION_DETECTION_PROMPT_TEMPLATE.format(
        current_phase=state.current_phase,
        business_objective=business_objective,
        target_users=target_users,
        stakeholders=stakeholders,
        constraints=constraints,
        risks_count=risks_count,
        user_message=user_message,
    )

    try:
        messages = [
            {
                "role": "system",
                "content": "Eres un clasificador de fases. Responde únicamente SI o NO.",
            },
            {"role": "user", "content": detection_prompt},
        ]

        response = await call_llm_chat(
            messages,
            model=CONVERSATION_MODEL,
            temperature=0.0,  # Deterministic response
            max_tokens=10,
        )

        # Normalize response
        response_clean = response.strip().upper()
        should_transition = response_clean == "SI" or response_clean == "SÍ"

        logger.info(
            "[PhaseTransition] LLM response: %s | Should transition: %s | Current phase: %s",
            response_clean,
            should_transition,
            state.current_phase,
        )

        return should_transition

    except Exception as e:
        logger.error("[PhaseTransition] Error using LLM: %s", e, exc_info=True)
        # Default to False if detection fails
        return False
