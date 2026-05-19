"""First turn recap generation when context is available from Qdrant."""

import logging
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List

from ..config import (
    DEFAULT_CONVERSATION_MAX_TOKENS,
    DEFAULT_CONVERSATION_MODEL,
    DEFAULT_CONVERSATION_TEMPERATURE,
)
from ..prompts import FIRST_TURN_RECAP_SYSTEM_PROMPT

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def generate_first_turn_recap(
    state: "ConversationState",
    project_context: Dict[str, Any],
    retrieved_context: List[Dict[str, Any]],
    call_llm_chat: Callable[..., Awaitable[str]],
) -> str:
    """
    Genera un recap inteligente para el primer turno cuando hay contexto disponible.

    Args:
        state: Estado de la conversación
        project_context: Contexto del proyecto (incluye project_name, etc.)
        retrieved_context: Contexto recuperado de Qdrant (documentos + mensajes)
        call_llm_chat: Función para llamar al LLM

    Returns:
        Mensaje de recap generado por el LLM
    """
    try:
        logger.info(
            "[FirstTurnRecap] Generating intelligent recap | session=%s | context_items=%d",
            state.session_id,
            len(retrieved_context),
        )

        # Construir el contexto para el LLM
        logger.info(
            "[FirstTurnRecap] Retrieved context structure | session=%s | items=%s",
            state.session_id,
            retrieved_context[:1] if retrieved_context else [],  # Log first item structure
        )
        context_text = _build_context_text(retrieved_context)
        logger.info(
            "[FirstTurnRecap] Built context text | session=%s | length=%d | preview=%s",
            state.session_id,
            len(context_text),
            context_text[:200] if context_text else "",
        )

        # Obtener nombre del proyecto
        project_name = project_context.get("project_name", "el proyecto")

        # Construir el prompt del usuario
        user_prompt = f"""Proyecto: {project_name}

CONTEXTO DISPONIBLE (DEBES USARLO):
---
{context_text}
---

INSTRUCCIÓN CRÍTICA:
Acabas de leer el contexto del proyecto. El usuario espera que DEMUESTRES que lo leíste.
Tu respuesta DEBE incluir detalles específicos del contexto (nombres, fechas, fases, funcionalidades, etc.)

Inicia una conversación natural con el usuario demostrando que revisaste el material.

Estructura OBLIGATORIA:
1. Saludo + "he revisado la documentación/material de {project_name}"
2. Resume brevemente lo que entendiste mencionando DATOS CONCRETOS del contexto:
   - Si hay fechas o plazos → MENCIÓNALOS
   - Si hay fases o etapas → MENCIÓNALAS
   - Si hay nombres de funcionalidades → MENCIÓNALAS
   - Si hay tecnologías específicas → MENCIÓNALAS
3. Menciona naturalmente qué información te falta para completar el panorama
4. Pregunta conversacional específica basada en lo que YA sabes

Tono: Cercano pero profesional. Como un colega experimentado que YA LEYÓ el material y quiere profundizar."""

        # Construir mensajes para el LLM
        llm_messages = [
            {"role": "system", "content": FIRST_TURN_RECAP_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        logger.debug(
            "[FirstTurnRecap] Calling LLM | session=%s | context_length=%d chars",
            state.session_id,
            len(context_text),
        )

        # Llamar al LLM
        recap = await call_llm_chat(
            llm_messages,
            model=DEFAULT_CONVERSATION_MODEL,
            temperature=DEFAULT_CONVERSATION_TEMPERATURE,
            max_tokens=DEFAULT_CONVERSATION_MAX_TOKENS,
        )

        logger.info(
            "[FirstTurnRecap] Generated recap | session=%s | recap_length=%d chars",
            state.session_id,
            len(recap),
        )

        return recap.strip()

    except Exception as exc:
        logger.error(
            "[FirstTurnRecap] Error generating recap | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )

        # Fallback: retornar mensaje genérico si falla la generación
        from ..prompts import DEFAULT_FIRST_TURN_MESSAGE

        logger.warning(
            "[FirstTurnRecap] Falling back to default message | session=%s",
            state.session_id,
        )
        return DEFAULT_FIRST_TURN_MESSAGE


def _build_context_text(retrieved_context: List[Dict[str, Any]]) -> str:
    """
    Construye el texto de contexto a partir de los items recuperados.

    La información ya viene priorizada desde el Orchestrator, así que aquí
    únicamente debemos asegurarnos de volcarla tal cual sin descartar chunks.
    """
    if not retrieved_context:
        return "No se encontró información relevante en la base de conocimiento."

    normalized_items: List[Dict[str, Any]] = []
    for raw in retrieved_context:
        if not isinstance(raw, dict):
            continue

        metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
        content = (
            raw.get("chunk_text")
            or raw.get("content")
            or raw.get("text")
            or ""
        ).strip()
        if not content:
            continue

        source_type = (
            raw.get("source_type")
            or raw.get("source")
            or metadata.get("source_type")
            or "UNKNOWN"
        )
        filename = raw.get("filename") or metadata.get("filename")
        score_raw = raw.get("score")
        score = score_raw if isinstance(score_raw, (int, float)) else 0.0

        normalized_items.append(
            {
                "content": content,
                "source_type": source_type,
                "score": score,
                "label": filename or metadata.get("doc_type") or source_type,
            }
        )

    if not normalized_items:
        return "No se encontró información relevante en la base de conocimiento."

    source_priority = {
        "PROJECT_DESCRIPTION": 0,
        "PROJECT_DOCS": 1,
        "CONVERSATION_ATTACHMENT": 2,
        "CONVERSATION_HISTORY": 3,
    }

    normalized_items.sort(
        key=lambda item: (
            source_priority.get(item["source_type"], 99),
            -(item["score"] or 0.0),
        )
    )

    MAX_CHARS = 6000
    context_parts: List[str] = []
    consumed = 0

    for idx, item in enumerate(normalized_items, start=1):
        remaining = MAX_CHARS - consumed
        if remaining <= 0:
            break

        text = item["content"]
        if len(text) > remaining:
            text = text[:remaining]

        header = f"[{item['source_type']}] {item['label']}"
        context_parts.append(f"{header}\n{text}\n")
        consumed += len(text)

    if not context_parts:
        return "No se encontró información relevante en la base de conocimiento."

    return "\n".join(context_parts)
