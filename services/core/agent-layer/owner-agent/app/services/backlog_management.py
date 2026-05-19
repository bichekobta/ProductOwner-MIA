"""Backlog management services for incremental backlog updates."""

import json
import logging
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, Optional

from ..config import (
    BACKLOG_UPDATE_MAX_TOKENS,
    BACKLOG_UPDATE_TEMPERATURE,
    DEFAULT_STORY_POINTS,
    DEFAULT_STORY_TITLE,
    DEFAULT_TASK_ESTIMATE_HOURS,
    DEFAULT_TASK_TITLE,
    SUMMARY_MODEL,
)
from ..json_schemas import BACKLOG_UPDATE_SCHEMA
from ..prompts import BACKLOG_UPDATE_PROMPT_TEMPLATE
from ..schemas import BacklogUpdate
from .context_utils import format_section
from .risk_utils import normalize_risk_entries

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def update_backlog_incrementally(
    state: "ConversationState",
    project_context: Dict[str, Any] | None,
    call_llm_chat: Callable[..., Awaitable[str]],
    extract_json_block: Callable[[str], Dict[str, Any]],
    conversation_as_transcript: Callable[["ConversationState"], str],
    document_context: Optional[str] = None,
) -> Optional[BacklogUpdate]:
    """
    Actualiza el backlog de manera incremental usando structured outputs.

    Esta función se llama después de cada mensaje del usuario para:
    1. Analizar si hay nueva información relevante para el backlog
    2. Actualizar épicas, historias y tareas de manera coherente
    3. Mantener consistencia con actualizaciones previas

    Returns:
        BacklogUpdate si hay cambios, None si no hay suficiente contexto
    """
    # No actualizar en el primer turno (solo saludo)
    if state.step < 1:
        return None

    # No actualizar si ya se completó (se hará resumen final)
    if state.completed:
        return None

    # Construir contexto para el LLM
    transcript = conversation_as_transcript(state)

    # Obtener estado actual (contexto + backlog) según la fase
    current_backlog = {
        "current_phase": state.current_phase,
        # Business Context fields (Phase 1)
        "business_objective": state.business_objective or "",
        "target_users": state.target_users or "",
        "success_metrics": state.success_metrics or "",
        # Shared fields
        "overview": state.overview or "",
        "stakeholders": state.stakeholders or "",
        "constraints": state.constraints or "",
        "risks": [
            risk.model_dump() for risk in normalize_risk_entries(state.risks or [])
        ],
        # Backlog fields (Phase 2)
        "epics": state.epics or [],
        "open_questions": state.open_questions or "",
    }

    # Construir prompt para actualización incremental (con fase actual)
    context_block = document_context.strip() if document_context else "Sin documentos relevantes disponibles."

    update_prompt = BACKLOG_UPDATE_PROMPT_TEMPLATE.format(
        current_phase=state.current_phase,
        current_backlog=json.dumps(current_backlog, indent=2, ensure_ascii=False),
        document_context=context_block,
        transcript=transcript,
    )

    # Mensaje del sistema (el schema se aplica mediante structured outputs)
    system_content = (
        "Eres un PM senior especializado en gestión ágil. "
        "Actualiza el backlog de forma incremental siguiendo el schema indicado por el sistema."
    )

    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": update_prompt},
    ]

    try:
        logger.info(
            "[BacklogUpdate] Requesting incremental update | session=%s | step=%d",
            state.session_id,
            state.step,
        )

        raw_response = await call_llm_chat(
            messages,
            model=SUMMARY_MODEL,
            temperature=BACKLOG_UPDATE_TEMPERATURE,
            max_tokens=BACKLOG_UPDATE_MAX_TOKENS,
            response_mime_type="application/json",
            response_json_schema=BACKLOG_UPDATE_SCHEMA,
        )

        logger.info(
            "[BacklogUpdate] Raw response received | session=%s | length=%d | preview=%s",
            state.session_id,
            len(raw_response),
            raw_response[:500] if raw_response else "EMPTY",
        )

        # Validar que la respuesta no esté vacía
        if not raw_response or not raw_response.strip():
            logger.warning(
                "[BacklogUpdate] Empty response from LLM | session=%s",
                state.session_id,
            )
            return None

        # Parsear respuesta JSON usando el extractor existente
        try:
            backlog_data = extract_json_block(raw_response)
        except json.JSONDecodeError as parse_error:
            # Si el JSON está incompleto/truncado, loguearlo y retornar None
            logger.warning(
                "[BacklogUpdate] JSON truncated or malformed | session=%s | error=%s | response_length=%d",
                state.session_id,
                str(parse_error),
                len(raw_response),
            )
            # Re-raise para que sea capturado por el handler general
            raise

        logger.info(
            "[BacklogUpdate] Parsed JSON | session=%s | keys=%s | epics_count=%d",
            state.session_id,
            list(backlog_data.keys()),
            len(backlog_data.get("epics", [])),
        )

        logger.info(
            "[BacklogUpdate] Received update | session=%s | should_update=%s | reason=%s",
            state.session_id,
            backlog_data.get("should_update", False),
            backlog_data.get("update_reason", "N/A"),
        )
        # This allows the frontend to see the evolution of business context and backlog
        should_update = backlog_data.get("should_update", False)
        if not should_update:
            logger.info(
                "[BacklogUpdate] No changes detected by LLM, but sending current state to frontend | session=%s | reason=%s",
                state.session_id,
                backlog_data.get("update_reason", "N/A"),
            )

        # Normalization: The LLM sometimes returns {"should_update": true, "updated_backlog": {...}}
        # en lugar de poner los campos al nivel superior
        if "updated_backlog" in backlog_data:
            logger.info(
                "[BacklogUpdate] Unwrapping 'updated_backlog' structure | session=%s",
                state.session_id,
            )
            updated = backlog_data["updated_backlog"]
            # Keep should_update and update_reason at the top level
            updated["should_update"] = backlog_data.get("should_update", True)
            if "update_reason" not in updated and "update_reason" in backlog_data:
                updated["update_reason"] = backlog_data["update_reason"]
            backlog_data = updated

        # Normalizar datos: convertir strings a arrays donde sea necesario
        # El LLM a veces devuelve strings en lugar de arrays
        if isinstance(backlog_data.get("stakeholders"), str):
            stakeholders_str = backlog_data["stakeholders"].strip()
            if stakeholders_str:
                # Dividir por comas y limpiar espacios
                backlog_data["stakeholders"] = [
                    s.strip() for s in stakeholders_str.split(",") if s.strip()
                ]
            else:
                backlog_data["stakeholders"] = []

        if isinstance(backlog_data.get("constraints"), str):
            constraints_str = backlog_data["constraints"].strip()
            if constraints_str:
                backlog_data["constraints"] = [
                    c.strip() for c in constraints_str.split(",") if c.strip()
                ]
            else:
                backlog_data["constraints"] = []

        if isinstance(backlog_data.get("open_questions"), str):
            questions_str = backlog_data["open_questions"].strip()
            if questions_str:
                backlog_data["open_questions"] = [
                    q.strip() for q in questions_str.split(",") if q.strip()
                ]
            else:
                backlog_data["open_questions"] = []

        # Normalizar estructura de riesgos
        backlog_data["risks"] = normalize_risk_entries(backlog_data.get("risks", []))

        # Normalizar nombres de campos: el LLM usa nombres diferentes
        # Mapear campos de epics, stories y tasks a los nombres que espera Pydantic
        for epic in backlog_data.get("epics", []):
            epic.pop("id", None)  # Remover IDs si existen

            epic_stories = epic.get("user_stories") or []
            epic["user_stories"] = epic_stories

            for story in epic_stories:
                story.pop("id", None)  # Remover IDs

                # Mapear "name" -> "title" para user stories
                if "name" in story and "title" not in story:
                    story["title"] = story.pop("name")

                # Mapear "story_points" -> "estimate_story_points"
                if "story_points" in story and "estimate_story_points" not in story:
                    story["estimate_story_points"] = story.pop("story_points")

                story["title"] = story.get("title") or DEFAULT_STORY_TITLE
                story["description"] = story.get("description") or ""
                story["acceptance_criteria"] = story.get("acceptance_criteria") or []
                story["priority"] = story.get("priority") or "Media"

                estimate_points = story.get("estimate_story_points")
                if not isinstance(estimate_points, int) or estimate_points < 1:
                    story["estimate_story_points"] = DEFAULT_STORY_POINTS

                story_tasks = story.get("technical_tasks") or []
                story["technical_tasks"] = story_tasks

                for task in story_tasks:
                    task.pop("id", None)  # Remover IDs

                    # Mapear "name" -> "title" para technical tasks
                    if "name" in task and "title" not in task:
                        task["title"] = task.pop("name")

                    # Mapear "estimated_hours" -> "estimate_hours"
                    if "estimated_hours" in task and "estimate_hours" not in task:
                        task["estimate_hours"] = task.pop("estimated_hours")

                    task["title"] = task.get("title") or DEFAULT_TASK_TITLE
                    task["description"] = task.get("description") or ""
                    task["type"] = task.get("type") or "General"

                    estimate_hours = task.get("estimate_hours")
                    if not isinstance(estimate_hours, int) or estimate_hours < 1:
                        task["estimate_hours"] = DEFAULT_TASK_ESTIMATE_HOURS

        # Validar y construir BacklogUpdate
        backlog_update = BacklogUpdate(**backlog_data)

        # Actualizar estado con la nueva información (contexto de negocio + backlog)
        # Business Context fields
        state.business_objective = (
            backlog_update.business_objective or state.business_objective
        )
        state.target_users = backlog_update.target_users or state.target_users
        state.success_metrics = backlog_update.success_metrics or state.success_metrics

        # Shared fields
        state.overview = backlog_update.overview or state.overview
        state.stakeholders = format_section(backlog_update.stakeholders)
        state.constraints = format_section(backlog_update.constraints)
        state.risks = backlog_update.risks

        # Backlog fields
        state.epics = [epic.model_dump() for epic in backlog_update.epics]
        state.open_questions = format_section(backlog_update.open_questions)

        # Update phase from backlog response (should remain the same as it was passed in)
        state.current_phase = backlog_update.current_phase

        logger.info(
            "[BacklogUpdate] State updated | session=%s | phase=%s | epics=%d | stories=%d",
            state.session_id,
            state.current_phase,
            len(backlog_update.epics),
            sum(len(epic.user_stories) for epic in backlog_update.epics),
        )

        return backlog_update

    except json.JSONDecodeError as exc:
        logger.error(
            "[BacklogUpdate] Failed to parse JSON response | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
        return None
    except Exception as exc:
        logger.error(
            "[BacklogUpdate] Error generating update | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
        return None
