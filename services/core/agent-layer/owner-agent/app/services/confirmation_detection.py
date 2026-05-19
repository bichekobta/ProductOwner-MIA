"""Confirmation detection service for identifying user confirmation after recap."""

import logging
from typing import TYPE_CHECKING, Awaitable, Callable

from ..config import CONVERSATION_MODEL

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


async def user_confirms_creation(
    state: "ConversationState",
    user_message: str,
    call_llm_chat: Callable[..., Awaitable[str]],
) -> bool:
    """
    Detect if the user confirms they want to proceed with creating artifacts.
    
    This is called AFTER showing the recap, when awaiting_confirmation=True.
    """
    if not state.awaiting_confirmation:
        return False
    
    # Build prompt for the LLM
    detection_prompt = f"""Analiza el mensaje del usuario y determina si está CONFIRMANDO que quiere proceder con la creación del backlog y artefactos.

MENSAJE DEL USUARIO:
"{user_message}"

CONTEXTO:
- El usuario acaba de recibir un RECAP completo del proyecto
- Se le preguntó si quiere proceder a crear la documentación y backlog
- El resumen incluye épicas, historias de usuario y estructura completa

INSTRUCCIONES:
Responde ÚNICAMENTE con "SI" o "NO".

Responde "SI" si el usuario:
- Confirma explícitamente: "sí", "adelante", "procede", "confirmo", "ok", "de acuerdo", "perfecto, crea todo"
- Expresa aprobación del recap y quiere continuar
- Dice que está todo correcto y puede proceder
- Da luz verde para crear los artefactos

Responde "NO" si el usuario:
- Quiere hacer cambios o correcciones
- Tiene dudas o preguntas
- Solicita modificar algo del recap
- No da una confirmación clara
- Está solo preguntando algo

RESPUESTA (solo "SI" o "NO"):"""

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
            temperature=0.0,
            max_tokens=10,
        )

        # Normalize response
        response_clean = response.strip().upper()
        confirmed = response_clean == "SI" or response_clean == "SÍ"

        logger.info(
            "[ConfirmationDetection] LLM response: %s | User confirmed: %s",
            response_clean,
            confirmed,
        )

        return confirmed

    except Exception as e:
        logger.error("[ConfirmationDetection] Error using LLM: %s", e, exc_info=True)
        return False
