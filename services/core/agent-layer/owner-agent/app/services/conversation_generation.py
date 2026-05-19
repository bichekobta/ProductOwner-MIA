"""Conversation generation services for PMO follow-up responses."""

import json
import logging
import re
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List

from ..config import (
    DEFAULT_CONVERSATION_MAX_TOKENS,
    DEFAULT_CONVERSATION_MODEL,
    DEFAULT_CONVERSATION_TEMPERATURE,
)
from ..prompts import DEFAULT_FIRST_TURN_MESSAGE, PMO_REMINDER_PROMPT
from .prompt_building import build_system_prompt
from .state_management import conversation_messages_for_llm

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


def _clean_json_response(text: str) -> str:
    """
    Limpia respuestas del LLM que vienen en formato JSON.

    Si el LLM devuelve algo como:
    {"respuesta": "texto aquí"}

    Extrae solo el texto.
    """
    text = text.strip()

    # Intentar parsear como JSON
    try:
        # Si empieza con { o [, intentar parsear
        if text.startswith("{") or text.startswith("["):
            parsed = json.loads(text)

            # Si es un dict con "respuesta", extraer ese campo
            if isinstance(parsed, dict):
                if "respuesta" in parsed:
                    logger.info("[OwnerAgent] Extracted text from JSON response with 'respuesta' field")
                    return str(parsed["respuesta"])
                elif "response" in parsed:
                    logger.info("[OwnerAgent] Extracted text from JSON response with 'response' field")
                    return str(parsed["response"])
                elif "message" in parsed:
                    logger.info("[OwnerAgent] Extracted text from JSON response with 'message' field")
                    return str(parsed["message"])
                elif "text" in parsed:
                    logger.info("[OwnerAgent] Extracted text from JSON response with 'text' field")
                    return str(parsed["text"])

            # Si es una lista, tomar el primer elemento
            if isinstance(parsed, list) and len(parsed) > 0:
                logger.info("[OwnerAgent] Extracted first element from JSON array")
                return str(parsed[0])

    except (json.JSONDecodeError, ValueError):
        # No es JSON válido, devolver el texto original
        pass

    return text


async def generate_owner_followup(
    state: "ConversationState",
    project_context: Dict[str, Any] | None,
    call_llm_chat: Callable[..., Awaitable[str]],
) -> str:
    """Generate next question/response from the PMO. Handles first turn, builds system prompt, phase-aware."""
    first_turn = not any(msg.role == "assistant" for msg in state.conversation)

    logger.info(
        "[OwnerAgent] First turn check | session=%s | first_turn=%s | current_phase=%s | conversation_length=%d",
        state.session_id,
        first_turn,
        state.current_phase,
        len(state.conversation),
    )

    if first_turn:
        # Verificar si hay contexto recuperado de Qdrant (documentos + mensajes previos)
        retrieved_context = (
            project_context.get("retrieved_context", []) if project_context else []
        )

        if (
            retrieved_context
            and isinstance(retrieved_context, list)
            and len(retrieved_context) > 0
        ):
            logger.info(
                "[OwnerAgent] First turn WITH context from Qdrant | session=%s | context_items=%d",
                state.session_id,
                len(retrieved_context),
            )

            # Generar recap inteligente basado en el contexto recuperado
            from .first_turn_recap import generate_first_turn_recap

            return await generate_first_turn_recap(
                state, project_context, retrieved_context, call_llm_chat
            )
        else:
            logger.info(
                "[OwnerAgent] First turn WITHOUT context (using default message) | session=%s",
                state.session_id,
            )
            return DEFAULT_FIRST_TURN_MESSAGE

    # Build system prompt with phase awareness
    system_prompt = build_system_prompt(
        project_context,
        first_turn=first_turn,
        current_phase=state.current_phase,
        state=state,
    )
    conversation_messages = conversation_messages_for_llm(state)

    llm_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    llm_messages.extend(conversation_messages)

    # Reminder reinforcing the PMO role and proactivity (phase-aware)
    phase_reminder = PMO_REMINDER_PROMPT

    # Add context reminder if available
    retrieved_context = (
        project_context.get("retrieved_context", []) if project_context else []
    )
    if retrieved_context and len(retrieved_context) > 0:
        phase_reminder += (
            "\n\nRECORDATORIO CRÍTICO SOBRE EL CONTEXTO:"
            "\nHay contexto de documentos disponible en el system prompt."
            "\nDEBES usarlo como base de tu respuesta."
            "\nSi el usuario pregunta sobre el proyecto/documento, USA ese contexto para responder."
            "\nNO hagas preguntas genéricas si la respuesta está en el contexto."
        )

    if state.current_phase == "business_context":
        phase_reminder += (
            "\n\nFASE ACTUAL: Contexto de Negocio. "
            "Enfócate en entender el negocio, objetivos, stakeholders y restricciones. "
            "NO preguntes sobre funcionalidades técnicas todavía."
        )
    else:  # backlog_creation
        phase_reminder += (
            "\n\nFASE ACTUAL: Estructuración Técnica. "
            "Enfócate en identificar épicas, historias de usuario y tareas técnicas. "
            "Usa el contexto de negocio ya capturado para guiar tus preguntas."
        )

    llm_messages.append(
        {
            "role": "system",
            "content": phase_reminder,
        }
    )

    # CRITICAL: Add final responsibility reminder to prevent hallucinations
    # This ensures the LLM never forgets its automation responsibilities
    responsibility_reminder = """
RECORDATORIO CRÍTICO DE TUS RESPONSABILIDADES FINALES:

Cuando el usuario solicite finalizar o estés listo para completar el proyecto:
1. TÚ crearás automáticamente la documentación en Confluence
2. TÚ crearás automáticamente el backlog completo en Jira (épicas, historias, subtareas)
3. TÚ realizarás el handoff automático al Agente Arquitecto

NUNCA le digas al usuario frases como:
- "Te daré instrucciones para que subas a Jira"
- "Debes crear manualmente las épicas en Jira"
- "Sube esto a Confluence"
- "Ahora el arquitecto puede continuar" (sin hacer el handoff)

Es TU responsabilidad ejecutar estas integraciones de forma AUTOMÁTICA.
El usuario solo debe validar y confirmar, NO hacer trabajo manual.
"""

    llm_messages.append(
        {
            "role": "system",
            "content": responsibility_reminder,
        }
    )

    logger.debug(
        "[OwnerAgent] Calling LLM for follow-up | session=%s | phase=%s | messages=%s",
        state.session_id,
        state.current_phase,
        len(llm_messages),
    )

    reply = await call_llm_chat(
        llm_messages,
        model=DEFAULT_CONVERSATION_MODEL,
        temperature=DEFAULT_CONVERSATION_TEMPERATURE,
        max_tokens=DEFAULT_CONVERSATION_MAX_TOKENS,
    )

    # Limpiar respuesta: si el LLM devolvió JSON, extraer el texto
    cleaned_reply = _clean_json_response(reply.strip())
    return cleaned_reply
