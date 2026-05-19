"""Message processing endpoint orchestrating multi-agent workflow."""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from ..dependencies import get_dispatch_service, get_session_manager
from ..services.dispatch_service import DispatchService
from ..services.document_vectorization_service import get_document_vectorization_service
from ..services.robust_context_service import get_robust_context_service
from ..session_manager import SessionManager
from .stream import publish_event

logger = logging.getLogger(__name__)

STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")

router = APIRouter(prefix="/v1/orchestrator", tags=["Messages"])

AGENT_ALIASES = {"owner": "pm", "architect": "architect", "developer": "developer"}
# Mapeo inverso para convertir alias (pm) a agent_key (owner)
AGENT_ALIASES_REVERSE = {v: k for k, v in AGENT_ALIASES.items()}
SWITCH_FLAG_MAP = {
    "architect": "shouldSwitchToArchitect",
    "developer": "shouldSwitchToDeveloper",
}
# Mapeo de agent_key a role válido en BD
AGENT_TO_ROLE_MAP = {
    "owner": "project_manager_agent",
    "pm": "project_manager_agent",
    "architect": "software_architect_agent",
    "developer": "system",  # o crear un nuevo role en storage-service
}


class MessageRequest(BaseModel):
    """Request to process a message from frontend."""

    session_id: str = Field(..., description="Session ID")
    message: str = Field(
        ..., description="Message content"
    )  # Changed from 'content' to 'message'
    agent: Optional[str] = Field(None, description="Target agent (optional)")
    files: Optional[list] = Field(None, description="Uploaded file references")
    metadata: Optional[dict] = Field(None, description="Additional metadata")


class MessageResponse(BaseModel):
    """Response returned once the message is processed."""

    success: bool
    session_id: str
    agent: str
    response: str
    error: Optional[str] = None


@dataclass
class PhaseResult:
    """Container used to pass processing results back to the view."""

    agent_key: str
    events: List[Dict[str, Any]] = field(default_factory=list)
    response_text: str = ""
    workflow_updates: Dict[str, Any] = field(default_factory=dict)
    context_updates: Dict[str, Any] = field(default_factory=dict)
    next_phase: Optional[str] = None
    switch_target: Optional[str] = None
    additional_events: List[Dict[str, Any]] = field(default_factory=list)
    trigger_developer: bool = False
    developer_context: Dict[str, Any] = field(default_factory=dict)


def _timestamp() -> str:
    return datetime.utcnow().isoformat()


def _agent_alias(agent_key: str) -> str:
    """Convierte agent_key interno (owner) a alias para frontend (pm)"""
    return AGENT_ALIASES.get(agent_key, agent_key)


def _agent_key_from_alias(agent_alias: str) -> str:
    """Convierte alias de frontend (pm) a agent_key interno (owner)"""
    return AGENT_ALIASES_REVERSE.get(agent_alias, agent_alias)


async def _ensure_conversation_exists(
    session_id: str, project_id: str, agent_key: str = "owner"
) -> str:
    """Asegura que exista una conversación para la sesión y agente específico."""
    # Crear conversation_id único por agente: {session_id}-{agent_alias}
    agent_alias = _agent_alias(agent_key)
    conversation_id = f"{session_id}-{agent_alias}"

    try:
        # Intentar crear la conversación con el conversation_id específico del agente
        async with httpx.AsyncClient(timeout=5.0) as client:
            create_response = await client.post(
                f"{STORAGE_SERVICE_URL}/v1/projects/{project_id}/conversations",
                json={
                    "id": conversation_id,
                    "agent": agent_alias,
                    "started_by": "00000000-0000-0000-0000-000000000000",
                },
            )
            if create_response.status_code == 200:
                conv_data = create_response.json()
                logger.info(
                    f"✅ Created conversation {conv_data.get('id')} for session {session_id} agent {agent_alias}"
                )
                return conv_data.get("id", conversation_id)
            elif create_response.status_code in (400, 404):
                # 400: conversación ya existe, 404: proyecto no existe
                logger.debug(
                    f"Conversation {conversation_id} - status {create_response.status_code}"
                )
                return conversation_id
            else:
                logger.warning(
                    f"Failed to create conversation: {create_response.status_code}"
                )
            return conversation_id
    except Exception as exc:
        logger.warning(f"Failed to ensure conversation exists: {exc}")
        return conversation_id


async def _save_message_to_storage(
    conversation_id: str, role: str, content: str
) -> None:
    """Guarda mensaje en storage-service."""
    try:
        logger.info(
            f"💾 Attempting to save message - conversation: {conversation_id}, role: {role}, content_len: {len(content)}"
        )
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{STORAGE_SERVICE_URL}/v1/conversations/{conversation_id}/messages",
                json={"role": role, "content": content},
            )
            logger.info(
                f"✅ Message saved successfully - status: {response.status_code}"
            )
    except Exception as exc:
        logger.error(f"❌ Failed to save message to storage: {exc}")


def _chat_event(
    agent_key: str,
    session_id: str,
    content: str,
    *,
    event_suffix: str = "message",
    extra: Optional[Dict[str, Any]] = None,
    role: str = "assistant",
) -> Dict[str, Any]:
    payload = {
        "type": "message",
        "targetArea": "chat",
        "content": content,
        "isUser": role == "user",
    }
    if extra:
        payload.update(extra)
    agent = _agent_alias(agent_key)
    return {
        "agent": agent,
        "event": f"{agent}.{event_suffix}",
        "session_id": session_id,
        "timestamp": _timestamp(),
        "data": payload,
    }


def _status_event(
    agent_key: str,
    session_id: str,
    status: str,
    *,
    event_suffix: str = "status",
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    payload = {
        "type": "status",
        "targetArea": "status",
        "status": status,
    }
    if extra:
        payload.update(extra)
    agent = _agent_alias(agent_key)
    return {
        "agent": agent,
        "event": f"{agent}.{event_suffix}",
        "session_id": session_id,
        "timestamp": _timestamp(),
        "data": payload,
    }


def _backlog_event(
    agent_key: str,
    session_id: str,
    backlog_data: Dict[str, Any],
    *,
    event_suffix: str = "backlog_update",
) -> Dict[str, Any]:
    """
    Crea un evento SSE para actualización del backlog.

    Args:
        agent_key: Agente que genera el evento (normalmente "owner")
        session_id: ID de la sesión
        backlog_data: Datos del backlog (épicas, historias, tareas, etc.)
        event_suffix: Sufijo del evento (default: "backlog_update")

    Returns:
        Evento SSE formateado para el frontend
    """
    payload = {
        "type": "backlog_update",
        "targetArea": "backlog",  # Para que el frontend sepa dónde renderizar
        "backlog": backlog_data,
    }
    agent = _agent_alias(agent_key)
    return {
        "agent": agent,
        "event": f"{agent}.{event_suffix}",
        "session_id": session_id,
        "timestamp": _timestamp(),
        "data": payload,
    }


async def _handle_owner_message(
    session,
    workflow: Dict[str, Any],
    dispatch_service: DispatchService,
    user_message: str,
    retrieved_context: Optional[Dict[str, Any]] = None,
) -> PhaseResult:
    owner_state = workflow.get("owner", {})

    # 🔥 Calcular backlog info para timeout dinámico
    backlog_info = None
    try:
        if owner_state.get("epics"):
            epics = owner_state.get("epics", [])
            total_epics = len(epics) if isinstance(epics, list) else 0
            total_stories = sum(
                len(epic.get("user_stories", []))
                for epic in epics
                if isinstance(epic, dict)
            )
            total_tasks = sum(
                len(story.get("technical_tasks", []))
                for epic in epics
                if isinstance(epic, dict)
                for story in epic.get("user_stories", [])
                if isinstance(story, dict)
            )
            backlog_info = {
                "total_epics": total_epics,
                "total_stories": total_stories,
                "total_tasks": total_tasks,
            }
    except Exception as exc:
        logger.warning(
            "Failed to calculate backlog info for timeout | session=%s | error=%s",
            session.session_id,
            exc,
        )

    response = await dispatch_service.owner_conversation(
        session.session_id,
        user_message,
        backlog_info=backlog_info,
        retrieved_context=retrieved_context,
    )

    owner_state.update(response.get("state", {}))
    workflow_updates = {"owner": owner_state}

    messages = response.get("messages", [])
    events = [_chat_event("owner", session.session_id, msg) for msg in messages]
    response_text = messages[-1] if messages else ""

    # 🔥 CONSOLIDADO: Detectar diagrama funcional SIEMPRE (tanto en estado como en deliverables)
    # Esto resuelve el bug donde el diagrama se perdía al hacer handoff
    functional_diagram = None
    diagrams_to_send = None

    # 1. Primero buscar en el estado (generado recientemente)
    if owner_state.get("functional_diagram"):
        functional_diagram = owner_state.get("functional_diagram")
        logger.info(
            "✅ Owner functional diagram found in state | session=%s | length=%d",
            session.session_id,
            len(functional_diagram) if functional_diagram else 0,
        )

    # 2. Si no está en el estado, buscar en deliverables (para handoff)
    if not functional_diagram:
        deliverables = response.get("deliverables", {})
        if isinstance(deliverables, dict):
            # Buscar en diagrams dentro de deliverables
            deliverable_diagrams = deliverables.get("diagrams", {})
            if isinstance(deliverable_diagrams, dict) and deliverable_diagrams.get(
                "functional"
            ):
                functional_diagram = deliverable_diagrams.get("functional")
                logger.info(
                    "✅ Owner functional diagram found in deliverables | session=%s | length=%d",
                    session.session_id,
                    len(functional_diagram) if functional_diagram else 0,
                )

    # 3. Si encontramos diagrama, procesarlo SIEMPRE (independiente de handoff_ready)
    if (
        functional_diagram
        and isinstance(functional_diagram, str)
        and functional_diagram.strip()
    ):
        diagrams_to_send = {
            "functional": functional_diagram,
            "metadata": {
                "generated_at": _timestamp(),
                "type": "functional_flow",
            },
        }

        # Guardar en el estado del workflow
        owner_state["diagrams"] = diagrams_to_send
        owner_state["functional_diagram"] = (
            functional_diagram  # Mantener ambos para compatibilidad
        )
        workflow_updates["owner"] = owner_state

        logger.info(
            "✅ Owner functional diagram stored in workflow | session=%s | length=%d",
            session.session_id,
            len(functional_diagram),
        )

        # 📊 Emitir evento para mostrar en el frontend (SIEMPRE)
        diagram_ready_event = {
            "agent": "pm",
            "event": "owner.diagram_ready",
            "session_id": session.session_id,
            "timestamp": _timestamp(),
            "data": {
                "type": "diagrams",
                "targetArea": "diagrams",
                "diagrams": diagrams_to_send,
            },
        }
        events.append(diagram_ready_event)
        logger.info(
            "📊 Owner diagram ready event sent | session=%s",
            session.session_id,
        )

        # 💾 Guardar diagrama en storage-service (a nivel de proyecto para persistencia)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                save_response = await client.put(
                    f"{STORAGE_SERVICE_URL}/v1/projects/{session.project_id}/diagrams",
                    json={"diagrams": diagrams_to_send},
                )
                if save_response.status_code == 200:
                    logger.info(
                        "✅ Functional diagram saved to project storage | project_id=%s | session=%s",
                        session.project_id,
                        session.session_id,
                    )
                else:
                    logger.warning(
                        "⚠️ Failed to save functional diagram | project_id=%s | session=%s | status=%d",
                        session.project_id,
                        session.session_id,
                        save_response.status_code,
                    )
        except Exception as save_exc:
            logger.error(
                "❌ Error saving functional diagram to storage | project_id=%s | session=%s | error=%s",
                session.project_id,
                session.session_id,
                save_exc,
            )

    # 🆕 Verificar si hay actualización del backlog
    backlog_update = response.get("backlog_update")
    if backlog_update:
        # Agregar evento de backlog update al stream
        backlog_event = _backlog_event("owner", session.session_id, backlog_update)
        events.append(backlog_event)
        logger.info(
            "[Orchestrator] 📋 Backlog update received | session=%s | epics=%d | stories=%d | tasks=%d",
            session.session_id,
            backlog_update.get("total_epics", 0),
            backlog_update.get("total_stories", 0),
            backlog_update.get("total_tasks", 0),
        )
        # 💾 Guardar backlog en storage-service (a nivel de proyecto para persistencia)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                save_response = await client.put(
                    f"{STORAGE_SERVICE_URL}/v1/projects/{session.project_id}/backlog",
                    json={"backlog": backlog_update},
                )
                if save_response.status_code == 200:
                    logger.info(
                        "✅ Backlog saved to project storage | project_id=%s | session=%s",
                        session.project_id,
                        session.session_id,
                    )
                else:
                    logger.warning(
                        "⚠️ Failed to save backlog | project_id=%s | session=%s | status=%d",
                        session.project_id,
                        session.session_id,
                        save_response.status_code,
                    )
        except Exception as exc:
            logger.error(
                "❌ Failed to save backlog to storage | project_id=%s | session=%s | error=%s",
                session.project_id,
                session.session_id,
                exc,
            )

    context_updates: Dict[str, Any] = {}
    switch_target = None
    additional_events: List[Dict[str, Any]] = []
    next_phase: Optional[str] = None

    if response.get("handoff_ready"):
        deliverables = response.get("deliverables", {})
        owner_state["status"] = "completed"
        owner_state["deliverables"] = deliverables
        context_updates["owner_deliverables"] = deliverables

        # El diagrama funcional ya se manejó en el bloque consolidado arriba
        # No necesitamos procesarlo de nuevo aquí

        # Vectorizar backlog completo cuando se hace handoff al arquitecto
        backlog_update = response.get("backlog_update")
        if backlog_update:
            try:
                vectorization_service = get_document_vectorization_service()
                # Generar conversation_id para el owner agent
                conversation_id = await _ensure_conversation_exists(
                    session.session_id, session.project_id, "owner"
                )
                # Ejecutar en background (fire-and-forget)
                asyncio.create_task(
                    vectorization_service.process_backlog_async(
                        project_id=session.project_id,
                        conversation_id=conversation_id,
                        session_id=session.session_id,
                        backlog=backlog_update,
                        metadata={
                            "handoff_timestamp": datetime.utcnow().isoformat(),
                            "handoff_to": response.get("next_agent", "architect"),
                        },
                    )
                )
                logger.info(
                    "Backlog vectorization task created | session=%s | project=%s | conversation=%s | epics=%d",
                    session.session_id,
                    session.project_id,
                    conversation_id,
                    len(backlog_update.get("epics", [])),
                )
            except Exception as exc:
                logger.error(
                    "Failed to create backlog vectorization task | session=%s | error=%s",
                    session.session_id,
                    exc,
                    exc_info=True,
                )

        switch_target = response.get("next_agent", "architect")
        next_phase = switch_target
        logger.info(
            "Owner phase completed | session=%s | next=%s",
            session.session_id,
            next_phase,
        )
        workflow.setdefault("architect", {"status": "pending"})
        workflow_updates["architect"] = workflow["architect"]
        requirements_doc = deliverables.get("requirements_doc", {})
        overview = requirements_doc.get("summary") or owner_state.get("overview")
        requirements = requirements_doc.get("requirements") or owner_state.get(
            "requirements"
        )
        constraints = requirements_doc.get("constraints") or owner_state.get(
            "constraints"
        )
        stakeholders = requirements_doc.get("stakeholders") or owner_state.get(
            "stakeholders"
        )

        summary_lines = ["Resumen del Owner recibido por el Arquitecto:\n"]
        if overview:
            summary_lines.append(f"**• Visión general:**\n{overview}\n")
        if requirements:
            summary_lines.append("**• Requerimientos clave:**\n" + requirements + "\n")
        if constraints:
            # Parse constraints and format as sub-bullets
            summary_lines.append("**• Restricciones y supuestos:**\n")
            constraints_text = constraints.strip()
            if '\n' in constraints_text:
                # Already has multiple lines, format each as sub-bullet
                for line in constraints_text.split('\n'):
                    line = line.strip()
                    if line and not line.startswith('-') and not line.startswith('•'):
                        summary_lines.append(f"  - {line}")
                    elif line:
                        summary_lines.append(f"  {line}")
            else:
                summary_lines.append(f"  - {constraints_text}")
            summary_lines.append("")
        if stakeholders:
            # Parse stakeholders and format as sub-bullets
            summary_lines.append("**• Stakeholders principales:**\n")
            stakeholders_text = stakeholders.strip()
            if '\n' in stakeholders_text:
                # Already has multiple lines, format each as sub-bullet
                for line in stakeholders_text.split('\n'):
                    line = line.strip()
                    if line and not line.startswith('-') and not line.startswith('•'):
                        summary_lines.append(f"  - {line}")
                    elif line:
                        summary_lines.append(f"  {line}")
            else:
                summary_lines.append(f"  - {stakeholders_text}")
            summary_lines.append("")

        summary_lines.append(
            "Cuando quieras, comparte preferencias tecnológicas, restricciones adicionales o contexto operativo."
        )

        additional_events.append(
            _chat_event("architect", session.session_id, "\n".join(summary_lines))
        )
    else:
        owner_state["status"] = "collecting"

    return PhaseResult(
        agent_key="owner",
        events=events,
        response_text=response_text,
        workflow_updates=workflow_updates,
        context_updates=context_updates,
        next_phase=next_phase,
        switch_target=switch_target,
        additional_events=additional_events,
    )


async def _handle_architect_message(
    session,
    workflow: Dict[str, Any],
    dispatch_service: DispatchService,
    user_message: str,
    retrieved_context: Optional[Dict[str, Any]] = None,
) -> PhaseResult:
    architect_state = workflow.setdefault("architect", {})

    if architect_state.get("status") == "completed":
        message = "Ya finalicé la propuesta de arquitectura. Puedes revisar a continuación los resultados y continuar con Desarrollo."
        event = _chat_event("architect", session.session_id, message)
        return PhaseResult(
            agent_key="architect",
            events=[event],
            response_text=message,
            workflow_updates={"architect": architect_state},
            switch_target="developer",
        )

    def _coerce_to_list(value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            items = []
            for line in value.splitlines():
                cleaned = line.strip().lstrip("-•*").strip()
                if cleaned:
                    items.append(cleaned)
            return items
        return [str(value).strip()]

    logger.info(
        "🔄 [Orchestrator] Calling architect-agent | session=%s | user_message_length=%s",
        session.session_id,
        len(user_message),
    )
    response = await dispatch_service.architect_conversation(
        session.session_id, user_message, retrieved_context=retrieved_context
    )
    logger.info(
        "✅ [Orchestrator] Architect-agent responded | session=%s | response_type=%s | has_state=%s | has_messages=%s | has_deliverables=%s",
        session.session_id,
        type(response).__name__,
        "state" in response if isinstance(response, dict) else False,
        "messages" in response if isinstance(response, dict) else False,
        "deliverables" in response if isinstance(response, dict) else False,
    )

    # Validar que la respuesta tenga el formato esperado
    if not isinstance(response, dict):
        logger.error(
            "Invalid response format from architect agent | session=%s | response_type=%s",
            session.session_id,
            type(response).__name__,
        )
        raise RuntimeError("Architect agent returned invalid response format")

    # Obtener el estado anterior del flag ANTES de actualizar el state
    # Esto nos permite detectar cuando el flag cambia de True a False
    previous_is_generating = architect_state.get("is_generating_diagrams", False)
    logger.info(
        "🔍 [Orchestrator] Before state update | session=%s | previous_flag=%s | state_keys=%s",
        session.session_id,
        previous_is_generating,
        list(architect_state.keys()),
    )

    # Actualizar el state con la respuesta del architect-agent
    response_state = response.get("state", {})
    logger.info(
        "🔍 [Orchestrator] Response state keys | session=%s | response_state_keys=%s | is_generating_in_response=%s | full_response_state=%s",
        session.session_id,
        list(response_state.keys()) if isinstance(response_state, dict) else "not_dict",
        response_state.get("is_generating_diagrams", False)
        if isinstance(response_state, dict)
        else False,
        response_state if isinstance(response_state, dict) else "not_dict",
    )
    architect_state.update(response_state)
    workflow_updates = {"architect": architect_state}

    messages = response.get("messages", [])
    # Asegurar que messages sea una lista
    if not isinstance(messages, list):
        logger.warning(
            "Messages field is not a list, converting | session=%s | messages_type=%s",
            session.session_id,
            type(messages).__name__,
        )
        messages = [str(messages)] if messages else []

    flag_is_generating = bool(architect_state.get("is_generating_diagrams", False))
    is_generating_diagrams = flag_is_generating
    spinner_started = (not previous_is_generating) and is_generating_diagrams

    logger.info(
        "🔍 [Orchestrator] Diagram generation detection | session=%s | flag=%s | spinner_started=%s | messages_count=%s | previous_flag=%s",
        session.session_id,
        is_generating_diagrams,
        spinner_started,
        len(messages),
        previous_is_generating,
    )

    diagrams_just_completed = previous_is_generating and not is_generating_diagrams

    events: List[Dict[str, Any]] = []

    if spinner_started:
        generating_event = _status_event(
            "architect",
            session.session_id,
            "generating_diagrams",
            extra={"is_spinner_diagrams": True},
        )
        events.append(generating_event)
        logger.info(
            "🔄 [Orchestrator] Spinner activated from agent state | session=%s",
            session.session_id,
        )
    # Agregar mensajes después del evento de status (si existe)
    for idx, msg in enumerate(messages):
        extra = None
        if response.get("handoff_ready") and idx == len(messages) - 1:
            extra = {"shouldSwitchToDeveloper": True}
        events.append(_chat_event("architect", session.session_id, msg, extra=extra))

    logger.info(
        "🔍 [Orchestrator] Checking diagram completion conditions | session=%s | diagrams_just_completed=%s | previous_is_generating=%s | current_is_generating=%s | diagrams_generated=%s",
        session.session_id,
        diagrams_just_completed,
        previous_is_generating,
        is_generating_diagrams,
        architect_state.get("diagrams_generated", False),
    )
    if diagrams_just_completed:
        # Los diagramas se generaron, enviar bandera is_spinner_diagrams=False para ocultar spinner
        completed_event = _status_event(
            "architect",
            session.session_id,
            "connected",
            extra={
                "message": "Diagramas generados",
                "is_spinner_diagrams": False,  # Bandera explícita para ocultar el spinner
            },
        )
        events.append(completed_event)
        # CRÍTICO: Establecer el flag en False después de detectar que se completaron
        # Esto evita que se detecte como "generating" en la próxima respuesta
        architect_state["is_generating_diagrams"] = False
        logger.info(
            "✅ [Orchestrator] Diagram generation completed, emitting completed status | session=%s | previous_flag=%s | current_flag=%s | diagrams_generated=%s | event_appended=True | completed_event=%s",
            session.session_id,
            previous_is_generating,
            is_generating_diagrams,
            architect_state.get("diagrams_generated", False),
            completed_event,
        )
        logger.info(
            "🔍 [Orchestrator] Completed event details | session=%s | event=%s | agent=%s | status=%s | is_spinner_diagrams=%s | message=%s",
            session.session_id,
            completed_event.get("event"),
            completed_event.get("agent"),
            completed_event.get("data", {}).get("status"),
            completed_event.get("data", {}).get("is_spinner_diagrams"),
            completed_event.get("data", {}).get("message"),
        )
    # Solo agregar status final si NO estamos generando diagramas (ya lo agregamos antes)
    # CRÍTICO: NO agregar "designing" si ya agregamos "generating" o se envió el evento de confirmación - esto sobrescribiría el evento
    elif not is_generating_diagrams:
        status_value = "completed" if response.get("handoff_ready") else "designing"
        # Solo insertar si no hay eventos de status ya agregados
        # Verificar si ya hay un evento de status "generating" o "completed"
        # O si se envió el evento de confirmación (que activa el spinner)
        has_status_event = any(
            evt.get("event") == "architect.status"
            and evt.get("data", {}).get("status")
            in ["generating", "completed", "generating_diagrams"]
            for evt in events
        )
        if not has_status_event:
            events.insert(
                0, _status_event("architect", session.session_id, status_value)
            )
            logger.info(
                "📊 [Orchestrator] Adding default status event | session=%s | status=%s | has_status_event=%s",
                session.session_id,
                status_value,
                has_status_event,
            )
        else:
            logger.info(
                "⏭️ [Orchestrator] Skipping default status event - already has status | session=%s | existing_status=generating",
                session.session_id,
            )

    response_text = messages[-1] if messages else ""
    workflow_updates = {"architect": architect_state}
    context_updates: Dict[str, Any] = {}
    next_phase: Optional[str] = None
    switch_target: Optional[str] = None
    developer_context: Dict[str, Any] = {}
    trigger_developer = False

    # Extraer deliverables siempre, asegurando que sea un diccionario
    deliverables = response.get("deliverables") or {}
    if not isinstance(deliverables, dict):
        deliverables = {}

    architecture_info = deliverables.get("architecture_summary") or {}
    if not isinstance(architecture_info, dict):
        architecture_info = {}

    diagrams = deliverables.get("diagrams") or {}
    if not isinstance(diagrams, dict):
        diagrams = {}

    summary = (
        architecture_info.get("summary") or architecture_info.get("content")
        if architecture_info
        else None
    )

    if response.get("handoff_ready"):
        architect_state["status"] = "completed"
        architect_state["deliverables"] = deliverables
        # Guardar diagramas en el estado del workflow para que el frontend pueda accederlos
        if diagrams:
            architect_state["diagrams"] = diagrams
            logger.info(
                "✅ Architect diagrams stored in workflow | session=%s | diagrams=%s",
                session.session_id,
                list(diagrams.keys()) if isinstance(diagrams, dict) else "present",
            )
            # 💾 Guardar diagramas en storage-service (a nivel de proyecto para persistencia)
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    save_response = await client.put(
                        f"{STORAGE_SERVICE_URL}/v1/projects/{session.project_id}/diagrams",
                        json={"diagrams": diagrams},
                    )
                    if save_response.status_code == 200:
                        logger.info(
                            "✅ Diagrams saved to project storage | project_id=%s | session=%s",
                            session.project_id,
                            session.session_id,
                        )
                    else:
                        logger.warning(
                            "⚠️ Failed to save diagrams | project_id=%s | session=%s | status=%d",
                            session.project_id,
                            session.session_id,
                            save_response.status_code,
                        )
            except Exception as exc:
                logger.error(
                    "❌ Failed to save diagrams to storage | project_id=%s | session=%s | error=%s",
                    session.project_id,
                    session.session_id,
                    exc,
                )

        if summary:
            architect_state["summary"] = summary
        architect_state["document"] = architecture_info.get("document")
        architect_state["actions"] = _coerce_to_list(architecture_info.get("actions"))
        architect_state["next_steps"] = _coerce_to_list(
            architecture_info.get("next_steps")
        )
        architect_state["risks"] = _coerce_to_list(architecture_info.get("risks"))
        architect_state["recommended_stack"] = _coerce_to_list(
            architecture_info.get("recommended_stack")
        )

        context_updates["architect_result"] = architecture_info
        # Incluir diagramas en context_updates para que estén disponibles en el frontend
        if diagrams:
            context_updates["architect_diagrams"] = diagrams
        workflow_updates["architect"] = architect_state

        # Cuando handoff_ready es True, preparar para activar developer
        owner_deliverables = workflow.get("owner", {}).get("deliverables", {})
        developer_context = {
            "owner_deliverables": owner_deliverables,
            "architecture_summary": summary or "",
            "architect_actions": architect_state.get("actions", []),
            "architect_document": architecture_info.get("document")
            if architecture_info
            else None,
            "architecture_details": architecture_info or {},
        }
        trigger_developer = True
        next_phase = "developer"
        switch_target = response.get("next_agent", "developer")
    else:
        # Aunque no esté listo para handoff, guardar diagramas si están disponibles
        if diagrams:
            architect_state["diagrams"] = diagrams
            context_updates["architect_diagrams"] = diagrams
            logger.info(
                "✅ Architect diagrams stored (pending confirmation) | session=%s | diagrams=%s",
                session.session_id,
                list(diagrams.keys()) if isinstance(diagrams, dict) else "present",
            )
            # 💾 Guardar diagramas en storage-service (a nivel de proyecto para persistencia)
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    save_response = await client.put(
                        f"{STORAGE_SERVICE_URL}/v1/projects/{session.project_id}/diagrams",
                        json={"diagrams": diagrams},
                    )
                    if save_response.status_code == 200:
                        logger.info(
                            "✅ Diagrams saved to project storage (pending confirmation) | project_id=%s | session=%s",
                            session.project_id,
                            session.session_id,
                        )
                    else:
                        logger.warning(
                            "⚠️ Failed to save diagrams | project_id=%s | session=%s | status=%d",
                            session.project_id,
                            session.session_id,
                            save_response.status_code,
                        )
            except Exception as exc:
                logger.error(
                    "❌ Failed to save diagrams to storage | project_id=%s | session=%s | error=%s",
                    session.project_id,
                    session.session_id,
                    exc,
                )

            # Enviar evento especial cuando los diagramas están listos
            # Esto permite que el frontend los muestre inmediatamente
            # Verificar si hay diagramas con contenido (no vacíos)
            has_diagrams = diagrams.get("metadata") or any(
                diagrams.get(k) and str(diagrams.get(k)).strip()
                for k in ["architecture", "database", "sequence", "components"]
            )

            if has_diagrams:
                diagram_ready_event = {
                    "agent": "architect",
                    "event": "architect.diagrams_ready",
                    "session_id": session.session_id,
                    "timestamp": _timestamp(),
                    "data": {
                        "type": "diagrams",
                        "targetArea": "diagrams",
                        "diagrams": diagrams,
                    },
                }
                events.append(diagram_ready_event)
                logger.info(
                    "📊 Diagrams ready event sent | session=%s | diagrams_keys=%s",
                    session.session_id,
                    [
                        k
                        for k in ["architecture", "database", "sequence", "components"]
                        if diagrams.get(k)
                    ],
                )
            else:
                logger.warning(
                    "⚠️ Diagrams dict is empty or has no content | session=%s | diagrams_keys=%s",
                    session.session_id,
                    list(diagrams.keys())
                    if isinstance(diagrams, dict)
                    else "not_a_dict",
                )

        # Preparar contexto para developer solo si realmente se necesita (cuando handoff_ready)
        # Pero NO activar el developer aquí - eso solo debe pasar cuando handoff_ready es True
        owner_deliverables = workflow.get("owner", {}).get("deliverables", {})
        developer_context = {
            "owner_deliverables": owner_deliverables,
            "architecture_summary": summary or "",
            "architect_actions": architect_state.get("actions", []),
            "architect_document": architecture_info.get("document")
            if architecture_info
            else None,
            "architecture_details": architecture_info or {},
        }

        # NO activar developer aquí - solo cuando handoff_ready es True
        architect_state["status"] = "designing"

    return PhaseResult(
        agent_key="architect",
        events=events,
        response_text=response_text,
        workflow_updates=workflow_updates,
        context_updates=context_updates,
        next_phase=next_phase,
        switch_target=switch_target,
        trigger_developer=trigger_developer,
        developer_context=developer_context,
    )


async def _execute_developer_in_background(
    session_id: str,
    workflow: Dict[str, Any],
    dispatch_service: DispatchService,
    session_manager: SessionManager,
    developer_context: Dict[str, Any],
) -> None:
    """Execute developer phase in background and notify via SSE."""
    try:
        logger.info(
            "🚀 Starting developer phase in background | session=%s", session_id
        )

        # Get fresh session
        session = await session_manager.get_session(session_id)

        # Inject notification email from session context (if available).
        # Allow a short grace period in case the email is persisted after handoff.
        notification_email = None
        try:
            notification_email = (session.context or {}).get("notification_email")
        except Exception:
            notification_email = None

        if not notification_email:
            for _ in range(6):  # up to ~12s
                await asyncio.sleep(2)
                try:
                    session = await session_manager.get_session(session_id)
                    notification_email = (session.context or {}).get("notification_email")
                except Exception:
                    notification_email = None
                if notification_email:
                    break

        logger.info(
            "[Orchestrator] developer context notification_email=%s | session=%s",
            notification_email,
            session_id,
        )

        if notification_email:
            developer_context["notification_email"] = notification_email

        # Execute developer phase
        developer_result = await _run_developer_phase(
            session, workflow, dispatch_service, developer_context
        )

        # Merge results
        _merge_workflow(workflow, developer_result.workflow_updates)
        developer_context_updates = developer_result.context_updates
        developer_context_updates["workflow"] = workflow
        developer_context_updates["latest_agent"] = _agent_alias("developer")
        developer_context_updates["latest_response"] = developer_result.response_text

        # Publish events via SSE
        _apply_switch_flag(developer_result.events, "developer")
        for event in developer_result.events:
            publish_event(session_id, event)

        # Update session to completed
        try:
            workflow["current_phase"] = "completed"
            await session_manager.update_session(
                session_id,
                current_phase="completed",
                context_update=developer_context_updates,
                status="completed",
            )
            logger.info("✅ Developer phase completed | session=%s", session_id)
        except Exception as exc:
            logger.error(
                "Failed to persist developer results | session=%s | %s",
                session_id,
                exc,
            )
            error_event = _chat_event(
                "developer",
                session_id,
                f"Error al guardar resultados: {str(exc)}",
            )
            publish_event(session_id, error_event)

    except Exception as exc:
        logger.exception("Developer background task failed | session=%s", session_id)
        error_message = f"Error en fase de desarrollo: {str(exc)}"
        error_event = _chat_event("developer", session_id, error_message)
        publish_event(session_id, error_event)

        # Update session with error status
        try:
            await session_manager.update_session(
                session_id,
                current_phase="developer",
                status="error",
            )
        except Exception:
            logger.exception("Failed to update session with error status")


async def _run_developer_phase(
    session,
    workflow: Dict[str, Any],
    dispatch_service: DispatchService,
    developer_context: Dict[str, Any],
) -> PhaseResult:
    developer_state = workflow.setdefault("developer", {})
    developer_state["status"] = "processing"

    # Extract information from developer context
    owner_info = developer_context.get("owner_deliverables", {})
    requirements_doc = owner_info.get("requirements_doc", {})
    overview = requirements_doc.get("summary", "")
    requirements = requirements_doc.get("requirements", "")
    notification_email = developer_context.get("notification_email")
    architecture_summary = developer_context.get("architecture_summary", "")
    architect_actions = developer_context.get("architect_actions", [])

    # Extract constraints from multiple sources
    constraints_list = []

    # From owner requirements
    owner_constraints = requirements_doc.get("constraints")
    if owner_constraints:
        if isinstance(owner_constraints, list):
            constraints_list.extend(owner_constraints)
        elif isinstance(owner_constraints, str):
            constraints_list.append(owner_constraints)

    # From architecture
    architecture_details = developer_context.get("architecture_details", {})
    arch_constraints = architecture_details.get("constraints", [])
    if isinstance(arch_constraints, list):
        constraints_list.extend(arch_constraints)
    elif arch_constraints:
        constraints_list.append(str(arch_constraints))

    # 🔥 FASE 1: Inyectar stack tecnológico como constraint prioritaria
    # Solución al bug: El Developer no recibía información sobre el lenguaje/stack
    # Ref: ANALISIS-DEVELOPER-LENGUAJE.md - Solución 1
    recommended_stack = architecture_details.get("recommended_stack", [])

    # ⚡ VALIDACIÓN: usar stack solo si fue definido explícitamente
    stack_source = "architect"
    if not recommended_stack or recommended_stack == []:
        workflow_stack = (workflow.get("architect") or {}).get("recommended_stack")
        if workflow_stack:
            recommended_stack = workflow_stack
            stack_source = "workflow"

    if isinstance(recommended_stack, list) and recommended_stack:
        stack_str = ", ".join(recommended_stack)
    elif isinstance(recommended_stack, str) and recommended_stack.strip():
        stack_str = recommended_stack
    else:
        stack_str = None

    if stack_str:
        # Insertar al INICIO para máxima prioridad
        constraints_list.insert(
            0, f"🎯 STACK TECNOLÓGICO OBLIGATORIO: {stack_str}"
        )
        constraints_list.insert(
            1,
            "⚠️ TODOS los archivos de código deben generarse usando el stack tecnológico especificado arriba. "
            "Python se usa SOLO para scripts de creación de archivos, NO para código de negocio.",
        )
        logger.info(
            "✅ Stack tecnológico inyectado en constraints | session=%s | stack=%s | source=%s",
            session.session_id,
            stack_str,
            stack_source,
        )

    # Build comprehensive goal
    goal_parts = [
        f"Implementar el proyecto: {session.project_name}",
    ]

    if overview:
        goal_parts.append(f"Visión: {overview}")

    if requirements:
        goal_parts.append(f"Requerimientos: {requirements}")

    if architecture_summary:
        goal_parts.append(f"Arquitectura: {architecture_summary}")

    if architect_actions:
        actions_str = (
            ", ".join(architect_actions[:3])
            if isinstance(architect_actions, list)
            else str(architect_actions)
        )
        goal_parts.append(f"Acciones prioritarias: {actions_str}")

    goal_parts.append(
        "Generar código completo con pruebas, siguiendo la arquitectura definida y los requerimientos especificados."
    )

    goal = " | ".join(goal_parts)

    # Add instruction as constraint if no constraints exist
    if not constraints_list:
        constraints_list.append("Seguir las mejores prácticas de desarrollo")
        constraints_list.append("Incluir pruebas unitarias")
        constraints_list.append("Documentar el código")

    status_event = _status_event("developer", session.session_id, "processing")
    events = [status_event]

    workflow_updates = {"developer": developer_state}
    context_updates: Dict[str, Any] = {}

    try:
        # Get mcp_provider from developer_context, default to "codex" (fast & accurate code generation)
        mcp_provider = developer_context.get("mcp_provider", "codex")
        result = await dispatch_service.dispatch_task(
            task_type="developer",
            payload={
                "prompt": goal,
                "constraints": constraints_list,
                "mcp_provider": mcp_provider,  # 🔥 Pass mcp_provider to developer
                # 🔥 FASE 2: Pasar architecture_details completo al Developer
                # Solución al bug: Propagar toda la información de arquitectura
                # Ref: ANALISIS-DEVELOPER-LENGUAJE.md - Solución 2
                "architecture_details": architecture_details,
                # Correo de notificaciones capturado en frontend
                "notification_email": notification_email,
            },
            session_id=session.session_id,
        )
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.exception("Developer agent failed | session=%s", session.session_id)
        error_message = f"No se pudo ejecutar la fase de desarrollo: {exc}"
        events.append(_chat_event("developer", session.session_id, error_message))
        developer_state["status"] = "failed"
        return PhaseResult(
            agent_key="developer",
            events=events,
            response_text=error_message,
            workflow_updates=workflow_updates,
        )

    if not result.get("success"):
        error_message = result.get("error", "La fase de desarrollo no se completó.")
        events.append(_chat_event("developer", session.session_id, error_message))
        developer_state["status"] = "failed"
        return PhaseResult(
            agent_key="developer",
            events=events,
            response_text=error_message,
            workflow_updates=workflow_updates,
        )

    payload = result.get("result", {})
    summary = (
        payload.get("summary") or "El desarrollador generó los entregables iniciales."
    )
    metadata = {
        "success": payload.get("success", True),
        "artifacts": payload.get("artifacts", {}),
        "logs": payload.get("logs", {}),
    }
    events.append(
        _chat_event(
            "developer",
            session.session_id,
            summary,
            extra={"metadata": metadata},
        )
    )

    artifacts = payload.get("artifacts", {}) or {}
    workspace_snapshot = artifacts.get("workspace_snapshot")
    if workspace_snapshot:
        # Extraer información de GitHub de los artifacts si está disponible
        github_info = None
        if artifacts.get("github_repository") or artifacts.get("github_branch"):
            github_info = {
                "repository": artifacts.get("github_repository"),
                "branch": artifacts.get("github_branch"),
                "branch_url": artifacts.get("github_branch_url"),
                "commit_sha": artifacts.get("github_commit_sha"),
                "pr_url": artifacts.get("github_pr_url"),
                "pr_number": artifacts.get("github_pr_number"),
                "files_count": len(artifacts.get("files_changed", [])),
            }
            # Filtrar valores None para mantener el objeto limpio
            github_info = {k: v for k, v in github_info.items() if v is not None}
            if not github_info:
                github_info = None

        # 💾 Guardar workspace en storage-service (a nivel de proyecto para persistencia)
        workspace_data = {
            "snapshot": workspace_snapshot,
            "upload": artifacts.get("workspace_upload"),
            "files_changed": artifacts.get("files_changed", []),
            "diff_patch": artifacts.get("diff_patch"),
            "github": github_info,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                save_response = await client.put(
                    f"{STORAGE_SERVICE_URL}/v1/projects/{session.project_id}/workspace",
                    json={"workspace": workspace_data},
                )
                if save_response.status_code == 200:
                    logger.info(
                        "✅ Developer workspace saved to project storage | project_id=%s | session=%s | files=%d",
                        session.project_id,
                        session.session_id,
                        workspace_snapshot.get("stats", {}).get("total_files", 0),
                    )
                else:
                    logger.warning(
                        "⚠️ Failed to save workspace | project_id=%s | session=%s | status=%d",
                        session.project_id,
                        session.session_id,
                        save_response.status_code,
                    )
        except Exception as exc:
            logger.error(
                "❌ Error saving workspace to storage | project_id=%s | session=%s | error=%s",
                session.project_id,
                session.session_id,
                exc,
            )

        workspace_event = {
            "agent": "developer",
            "event": "developer.workspace_update",
            "session_id": session.session_id,
            "timestamp": _timestamp(),
            "data": {
                "type": "workspace_update",
                "targetArea": "visual",
                "status": "connected",
                "workspace_snapshot": workspace_snapshot,
                "workspace_upload": artifacts.get("workspace_upload"),
                "files_changed": artifacts.get("files_changed", []),
                "diff_patch": artifacts.get("diff_patch"),
                "github": github_info,  # Incluir información de GitHub si está disponible
            },
        }
        events.append(workspace_event)

    logger.info(
        "Developer phase completed | session=%s",
        session.session_id,
    )

    developer_state.update(
        {
            "status": "completed",
            "summary": summary,
            "artifacts": payload.get("artifacts", {}),
            "logs": payload.get("logs", {}),
        }
    )
    workflow_updates["developer"] = developer_state
    context_updates["developer_result"] = payload

    return PhaseResult(
        agent_key="developer",
        events=events,
        response_text=summary,
        workflow_updates=workflow_updates,
        context_updates=context_updates,
    )


def _ensure_workflow(session) -> Dict[str, Any]:
    context = session.context or {}
    workflow = context.get("workflow") or {}
    if "current_phase" not in workflow:
        workflow["current_phase"] = session.current_phase or "owner"
    workflow.setdefault("owner", workflow.get("owner", {}))
    context["workflow"] = workflow
    session.context = context
    return workflow


def _apply_switch_flag(
    events: List[Dict[str, Any]], switch_target: Optional[str]
) -> None:
    if not switch_target:
        return
    flag_key = SWITCH_FLAG_MAP.get(switch_target)
    if not flag_key:
        return
    if not events:
        return
    # Try to attach the flag to the latest chat message so the frontend
    # receives it with the actual agent reply (backlog/status events are ignored)
    target_event = None
    for event in reversed(events):
        data = event.get("data") or {}
        if data.get("type") == "message":
            target_event = event
            break
    if target_event is None:
        target_event = events[-1]
    target_event.setdefault("data", {})
    target_event["data"][flag_key] = True


def _merge_workflow(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key].update(value)
        else:
            base[key] = value
    return base


@router.post("/message/upload")
async def process_message_with_upload(
    session_id: str = Form(...),
    content: str = Form(...),  # Requerido - el frontend siempre debe enviar contenido
    agent: Optional[str] = Form(None),
    files: List[UploadFile] = File([]),
    session_manager: SessionManager = Depends(get_session_manager),
    dispatch_service: DispatchService = Depends(get_dispatch_service),
) -> MessageResponse:
    """
    Procesa un mensaje con archivos adjuntos.
    Los archivos se suben a MinIO antes de procesar el mensaje.
    """
    uploaded_files = []
    session = None

    # Si hay archivos, subirlos a MinIO primero
    if files:
        try:
            # Obtener sesión para obtener project_id y conversation_id
            session = await session_manager.get_session(session_id)
            project_id = str(session.project_id)

            # Determinar el agente para obtener conversation_id
            requested_agent = _agent_key_from_alias(agent) if agent else None
            current_phase = session.current_phase or "owner"
            agent_key = (
                requested_agent
                if requested_agent
                else (current_phase if current_phase != "completed" else "owner")
            )

            # Asegurar que existe la conversación
            conversation_id = await _ensure_conversation_exists(
                session_id, project_id, agent_key
            )

            # Subir cada archivo a MinIO
            async with httpx.AsyncClient(timeout=300.0) as client:
                for file in files:
                    if not file.filename:
                        continue

                    # Leer el contenido del archivo
                    file_content = await file.read()
                    await file.seek(0)  # Resetear para que pueda leerse de nuevo

                    # Subir a storage-service
                    try:
                        response = await client.post(
                            f"{STORAGE_SERVICE_URL}/v1/conversations/{conversation_id}/attachments",
                            files={
                                "file": (file.filename, file_content, file.content_type)
                            },
                            data={"project_id": project_id},
                        )
                        response.raise_for_status()
                        upload_result = response.json()

                        uploaded_files.append(
                            {
                                "filename": file.filename,
                                "content_type": file.content_type,
                                "storage_key": upload_result.get("storage_key"),
                                "size_bytes": upload_result.get("size_bytes"),
                            }
                        )

                        logger.info(
                            "Uploaded file to MinIO | session=%s | conversation=%s | file=%s | key=%s",
                            session_id,
                            conversation_id,
                            file.filename,
                            upload_result.get("storage_key"),
                        )

                        # 🚀 Disparar proceso asíncrono de vectorización (fire-and-forget)
                        # Este proceso no bloquea el endpoint, se ejecuta en background
                        storage_key = upload_result.get("storage_key")
                        if storage_key:
                            vectorization_service = get_document_vectorization_service()
                            asyncio.create_task(
                                vectorization_service.process_document_async(
                                    project_id=project_id,
                                    conversation_id=conversation_id,
                                    storage_key=storage_key,
                                    filename=file.filename,
                                    content_type=file.content_type
                                    or "application/octet-stream",
                                    metadata={
                                        "session_id": session_id,
                                        "uploaded_by": "user",
                                    },
                                )
                            )
                            logger.info(
                                "🚀 Async vectorization task launched | file=%s | key=%s",
                                file.filename,
                                storage_key,
                            )

                    except httpx.HTTPStatusError as exc:
                        logger.error(
                            "Failed to upload file to MinIO | session=%s | file=%s | error=%s",
                            session_id,
                            file.filename,
                            exc,
                        )
                        # Continuar con otros archivos aunque uno falle
                        continue
        except Exception as exc:
            logger.error(
                "Error uploading files to MinIO | session=%s | error=%s",
                session_id,
                exc,
                exc_info=True,
            )
            # Continuar procesando el mensaje aunque falle la subida de archivos

    if uploaded_files:
        try:
            session_context = session.context if session and session.context else {}
            recent_docs = (
                session_context.get("recent_user_documents")
                if isinstance(session_context, dict)
                else []
            )
            if not isinstance(recent_docs, list):
                recent_docs = []
            timestamp = datetime.utcnow().isoformat()
            for uploaded in uploaded_files:
                recent_docs.append(
                    {
                        "filename": uploaded.get("filename"),
                        "storage_key": uploaded.get("storage_key"),
                        "content_type": uploaded.get("content_type"),
                        "uploaded_at": timestamp,
                        "consumed": False,
                    }
                )
            # Conservar solo los últimos 10 documentos subidos para evitar crecimiento infinito
            recent_docs = recent_docs[-10:]
            await session_manager.update_context(
                session_id,
                {"recent_user_documents": recent_docs},
            )
        except Exception as exc:
            logger.warning(
                "⚠️ Failed to record recent document uploads | session=%s | error=%s",
                session_id,
                exc,
            )

    # Crear request con información de archivos subidos
    request = MessageRequest(
        session_id=session_id,
        message=content,  # El frontend ya se encarga de enviar un mensaje por defecto si está vacío
        agent=agent,
        files=uploaded_files if uploaded_files else None,
    )
    return await process_message(request, session_manager, dispatch_service)


@router.post("/message", response_model=MessageResponse)
async def process_message(
    request: MessageRequest,
    session_manager: SessionManager = Depends(get_session_manager),
    dispatch_service: DispatchService = Depends(get_dispatch_service),
) -> MessageResponse:
    """Process a user message and coordinate the appropriate agent pipeline."""

    try:
        session = await session_manager.get_session(request.session_id)
    except Exception as exc:
        error_msg = str(exc).lower()
        # Session not found - return 404
        if "not found" in error_msg:
            logger.warning("Session not found | session=%s", request.session_id)
            raise HTTPException(status_code=404, detail="Session not found") from exc
        # Other errors - return 500
        logger.error("Session lookup failed | session=%s | %s", request.session_id, exc)
        raise HTTPException(
            status_code=500, detail=f"Session lookup failed: {str(exc)}"
        ) from exc

    workflow = _ensure_workflow(session)
    current_phase = workflow.get("current_phase", session.current_phase or "owner")
    user_message = request.message.strip()
    logger.info(
        "Processing message | session=%s | phase=%s | length=%s",
        request.session_id,
        current_phase,
        len(user_message),
    )

    # Obtener project_id de la sesión (ahora siempre debe estar disponible)
    project_id = str(session.project_id)

    # Obtener servicio de vectorización para uso en todo el método
    vectorization_service = get_document_vectorization_service()

    # Determinar el agente actual: usar el especificado en request o current_phase
    # Esto permite que el usuario hable con cualquier agente sin cambiar el flujo
    # Convertir alias de frontend (pm) a agent_key interno (owner)
    requested_agent = _agent_key_from_alias(request.agent) if request.agent else None
    agent_key = (
        requested_agent
        if requested_agent
        else (current_phase if current_phase != "completed" else "owner")
    )

    # Asegurar que existe la conversación para este agente específico y guardar mensaje del usuario
    conversation_id = await _ensure_conversation_exists(
        request.session_id, project_id, agent_key
    )
    await _save_message_to_storage(conversation_id, "user", user_message)

    # NOTA: NO enviamos el mensaje del usuario por SSE porque el frontend ya lo muestra
    # de forma optimista. Si el frontend no hace optimistic update, descomentar esto:
    # user_message_event = _chat_event(_agent_alias(agent_key), request.session_id, user_message, role="user")
    # publish_event(request.session_id, user_message_event)

    # 🚀 Disparar proceso asíncrono de vectorización del mensaje del usuario (fire-and-forget)
    asyncio.create_task(
        vectorization_service.process_message_async(
            project_id=project_id,
            conversation_id=conversation_id,
            message_content=user_message,
            role="user",
            session_id=request.session_id,
            agent=_agent_alias(agent_key),
            metadata={
                "source": "user_message",
            },
        )
    )
    logger.info(
        "🚀 Async message vectorization task launched | conversation=%s | role=user | length=%d",
        conversation_id,
        len(user_message),
    )

    # 🔥 Obtener contexto robusto ANTES de invocar al agente
    robust_context_service = get_robust_context_service()
    retrieved_context = None

    try:
        retrieved_context = await robust_context_service.get_robust_context(
            user_query=user_message,
            project_id=project_id,
            session_id=request.session_id,
            conversation_id=conversation_id,
            session_context=session.context,
            current_agent=agent_key,
        )

        logger.info(
            "[Orchestrator] ✅ Robust context retrieved | items=%d | chars=%d | intent=%s | elapsed=%.2fs",
            retrieved_context.get("total_items", 0),
            retrieved_context.get("total_chars", 0),
            retrieved_context.get("intent", "unknown"),
            retrieved_context.get("timing", {}).get("elapsed_seconds", 0),
        )
    except Exception as exc:
        logger.error(
            "[Orchestrator] ❌ Error getting robust context | error=%s",
            exc,
            exc_info=True,
        )
        # Fallback: contexto vacío
        retrieved_context = {
            "intent": "GENERIC_QA",
            "retrieved_context": [],
            "by_source": {},
            "total_items": 0,
            "is_fallback": True,
        }

    if current_phase == "completed":
        completion_msg = "El flujo ya finalizó. Puedes revisar los entregables generados en cada pestaña."
        event = _chat_event("developer", session.session_id, completion_msg)
        publish_event(session.session_id, event)
        return MessageResponse(
            success=True,
            session_id=request.session_id,
            agent=_agent_alias("developer"),
            response=completion_msg,
        )

    # Usar agent_key (que puede ser distinto a current_phase si el usuario seleccionó otro agente)
    try:
        if agent_key == "owner":
            phase_result = await _handle_owner_message(
                session, workflow, dispatch_service, user_message, retrieved_context
            )
        elif agent_key == "architect":
            phase_result = await _handle_architect_message(
                session, workflow, dispatch_service, user_message, retrieved_context
            )
        elif agent_key == "developer":
            message = "El desarrollador está trabajando automáticamente con la última información."
            event = _chat_event("developer", session.session_id, message)
            publish_event(session.session_id, event)
            return MessageResponse(
                success=True,
                session_id=request.session_id,
                agent=_agent_alias("developer"),
                response=message,
            )
        else:
            logger.warning(
                "Unknown phase encountered | session=%s | phase=%s",
                request.session_id,
                current_phase,
            )
            phase_result = PhaseResult(
                agent_key=current_phase,
                events=[
                    _chat_event(
                        current_phase,
                        request.session_id,
                        "Fase no reconocida. No se pudo procesar el mensaje.",
                    )
                ],
                response_text="Fase no reconocida",
            )
    except Exception as exc:
        logger.error(
            "Error processing message with agent | session=%s | agent=%s | error=%s",
            request.session_id,
            agent_key,
            exc,
            exc_info=True,
        )
        # Enviar mensaje de error al usuario vía SSE
        error_message = (
            f"Ocurrió un error al procesar tu mensaje con el agente {agent_key}. "
            "Por favor, intenta nuevamente o contacta al soporte si el problema persiste."
        )
        error_event = _chat_event(agent_key, request.session_id, error_message)
        publish_event(session.session_id, error_event)

        # Devolver respuesta de error
        raise HTTPException(
            status_code=500,
            detail=f"Error processing message with {agent_key} agent: {str(exc)}",
        ) from exc

    _merge_workflow(workflow, phase_result.workflow_updates)
    context_updates = phase_result.context_updates
    context_updates["workflow"] = workflow
    context_updates["latest_agent"] = _agent_alias(phase_result.agent_key)
    context_updates["latest_message"] = user_message
    if phase_result.response_text:
        context_updates["latest_response"] = phase_result.response_text

    # Log explícito para verificar que los diagramas estén en el workflow
    owner_diagrams = workflow.get("owner", {}).get("diagrams")
    if owner_diagrams:
        logger.info(
            "✅ Owner diagrams in workflow before persist | session=%s | functional=%s",
            request.session_id,
            "functional" in owner_diagrams,
        )

    _apply_switch_flag(phase_result.events, phase_result.switch_target)
    logger.info(
        "📤 [Orchestrator] Publishing phase result events | session=%s | agent=%s | events_count=%s | events=%s",
        request.session_id,
        phase_result.agent_key,
        len(phase_result.events),
        [
            {
                "event": e.get("event"),
                "agent": e.get("agent"),
                "has_is_spinner_diagrams": "is_spinner_diagrams"
                in (e.get("data", {}) or {}),
            }
            for e in phase_result.events
        ],
    )
    for idx, event in enumerate(phase_result.events):
        logger.info(
            "📤 [Orchestrator] Publishing event %s/%s | session=%s | event=%s | agent=%s | data_keys=%s | is_spinner_diagrams=%s",
            idx + 1,
            len(phase_result.events),
            request.session_id,
            event.get("event"),
            event.get("agent"),
            list(event.get("data", {}).keys()) if event.get("data") else [],
            event.get("data", {}).get("is_spinner_diagrams")
            if event.get("data")
            else None,
        )
        # 🔧 CRITICAL FIX: Use session.session_id instead of request.session_id
        # request.session_id may not be reliable, session.session_id is the source of truth
        publish_event(session.session_id, event)
        logger.info(
            "✅ [Orchestrator] Event published | session=%s | event=%s | agent=%s",
            session.session_id,
            event.get("event"),
            event.get("agent"),
        )

    if phase_result.additional_events:
        if phase_result.switch_target and not phase_result.events:
            _apply_switch_flag(
                phase_result.additional_events, phase_result.switch_target
            )
        for event in phase_result.additional_events:
            publish_event(session.session_id, event)

    next_phase = phase_result.next_phase
    updated_session = None
    if next_phase:
        workflow["current_phase"] = next_phase
        try:
            updated_session = await session_manager.update_session(
                request.session_id,
                current_phase=next_phase,
                context_update=context_updates,
            )
        except Exception as exc:
            logger.error(
                "Failed to persist phase transition | session=%s | %s",
                request.session_id,
                exc,
            )
            raise HTTPException(
                status_code=500, detail="Failed to persist session state"
            )
    else:
        try:
            await session_manager.update_context(request.session_id, context_updates)
        except Exception as exc:
            logger.error(
                "Failed to persist session context | session=%s | %s",
                request.session_id,
                exc,
            )
            raise HTTPException(
                status_code=500, detail="Failed to persist session state"
            )

    # Trigger developer phase automatically when requested (in background)
    if phase_result.trigger_developer:
        workflow["current_phase"] = "developer"

        # Update session to developer phase immediately
        try:
            await session_manager.update_session(
                request.session_id,
                current_phase="developer",
                context_update=context_updates,
            )
        except Exception as exc:
            logger.error(
                "Failed to transition to developer phase | session=%s | %s",
                request.session_id,
                exc,
            )
            raise HTTPException(
                status_code=500, detail="Failed to persist session state"
            )

        # Send immediate notification that developer is starting
        developer_starting_event = _status_event(
            "developer", request.session_id, "starting"
        )
        publish_event(session.session_id, developer_starting_event)

        developer_message = "El Desarrollador ha recibido la arquitectura y comenzará a implementar el proyecto. Esto puede tomar unos minutos..."
        developer_chat_event = _chat_event(
            "developer", request.session_id, developer_message
        )
        publish_event(session.session_id, developer_chat_event)

        # Launch developer phase in background
        asyncio.create_task(
            _execute_developer_in_background(
                request.session_id,
                workflow,
                dispatch_service,
                session_manager,
                phase_result.developer_context,
            )
        )

        # Return immediately with the architect's response
        phase_result.response_text = (
            phase_result.response_text + "\n\n" + developer_message
        )

    response_agent_key = phase_result.agent_key
    if phase_result.trigger_developer:
        response_agent_key = "developer"

    response_text = phase_result.response_text or ""

    # Guardar respuesta del agente en BD (usando el mismo conversation_id)
    agent_role = AGENT_TO_ROLE_MAP.get(response_agent_key, "system")
    logger.info(
        f"🔍 Saving agent message - agent_key: {response_agent_key}, role: {agent_role}, conversation: {conversation_id}, text_len: {len(response_text)}"
    )
    await _save_message_to_storage(conversation_id, agent_role, response_text)

    # 🚀 Disparar proceso asíncrono de vectorización de la respuesta del agente (fire-and-forget)
    if (
        response_text and len(response_text.strip()) >= 10
    ):  # Solo vectorizar si hay contenido suficiente
        asyncio.create_task(
            vectorization_service.process_message_async(
                project_id=project_id,
                conversation_id=conversation_id,
                message_content=response_text,
                role=agent_role,
                session_id=request.session_id,
                agent=_agent_alias(response_agent_key),
                metadata={
                    "source": "agent_response",
                },
            )
        )
        logger.info(
            "🚀 Async message vectorization task launched | conversation=%s | role=%s | length=%d",
            conversation_id,
            agent_role,
            len(response_text),
        )

    # El frontend consume la respuesta real vía SSE; aquí solo confirmamos recepción.
    return MessageResponse(
        success=True,
        session_id=request.session_id,
        agent=_agent_alias(response_agent_key),
        response="",
    )
