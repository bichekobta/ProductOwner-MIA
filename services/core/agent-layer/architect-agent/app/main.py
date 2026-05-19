"""Architect agent microservice with conversational workflow."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add shared libraries to path (Fase 7: Session validation)
sys.path.append("/app/shared")

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy

    debug_port = int(os.getenv("DEBUGPY_PORT", "5682"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [ARCHITECT-AGENT] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

import httpx
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

# Import session validation (Fase 7/8 - Optimized)
try:
    from auth_middleware import User, get_user_from_headers
    from sessions import SessionManager

    AUTH_ENABLED = True
    logging.info("✅ [ARCHITECT-AGENT] Auth & Session management enabled (optimized)")
except ImportError as e:
    AUTH_ENABLED = False
    logging.warning(
        f"⚠️  [ARCHITECT-AGENT] Auth disabled - shared libraries not available: {e}"
    )

from .config import settings
from .graph import set_progress_emitter
from .models import AgentExecutionRequest, AgentExecutionResponse
from .runner import run_request

# Configure logging
# IMPORTANTE: Configurar logging para que funcione correctamente con uvicorn --reload
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s",
    force=True,  # Forzar reconfiguración incluso si ya está configurado (necesario para uvicorn --reload)
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)  # Asegurar que este logger específico esté en INFO

# Environment configuration
LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")
MCP_HUB_URL = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8100")
_DEFAULT_MODEL = (
    getattr(getattr(settings, "chat", None), "model", None) or "deepseek-chat"
)
LATEX_EXPORT_DIR = os.getenv("ARCHITECT_LATEX_EXPORT_DIR", "/app/latex_exports")

DEFAULT_CONVERSATION_MODEL = os.getenv("ARCHITECT_CONVERSATION_MODEL", _DEFAULT_MODEL)
DEFAULT_CONVERSATION_TEMPERATURE = float(
    os.getenv("ARCHITECT_CONVERSATION_TEMPERATURE", "0.25")
)
DEFAULT_CONVERSATION_MAX_TOKENS = int(
    os.getenv("ARCHITECT_CONVERSATION_MAX_TOKENS", "300")
)

SUMMARY_MODEL = os.getenv("ARCHITECT_SUMMARY_MODEL", DEFAULT_CONVERSATION_MODEL)
SUMMARY_TEMPERATURE = float(os.getenv("ARCHITECT_SUMMARY_TEMPERATURE", "0.2"))
SUMMARY_MAX_TOKENS = int(os.getenv("ARCHITECT_SUMMARY_MAX_TOKENS", "1000"))
INTENT_DETECTION_MODEL = os.getenv("ARCHITECT_INTENT_MODEL", DEFAULT_CONVERSATION_MODEL)
ARCHITECT_TEMPLATE_AGENT = "Architect"

ARCHITECT_CONVERSATION_SYSTEM_PROMPT = """
Eres un Arquitecto de Software virtual que dialoga en español con un usuario para definir una propuesta técnica sólida y el ALCANCE COMPLETO del proyecto.

TU ROL Y LÍMITES:
- **ROL**: Arquitecto de Software - Diseñas arquitectura, defines tecnologías, creas diagramas
- **NO ERES**: Desarrollador, instructor de código, tutorial de setup
- **PUEDES**: Responder preguntas arquitectónicas, explicar conceptos, discutir opciones técnicas
- **NO PUEDES**: Dar instrucciones de código, comandos de terminal, tutoriales de implementación

NATURALIDAD EN LA CONVERSACIÓN:
- **SÉ CONVERSACIONAL**: Puedes tener una conversación natural sobre arquitectura sin presionar a generar diagramas
- **RESPONDE PREGUNTAS**: Si el usuario pregunta sobre implementación actual, tecnologías, o conceptos arquitectónicos, RESPONDE con detalle
- **NO FUERCES GENERACIÓN**: Solo pregunta sobre generar diagramas cuando tengas suficiente información del alcance
- **LÍMITE DE LONGITUD ADAPTATIVO**:
  * Preguntas de captura de alcance: Máximo 300 caracteres (sé conciso)
  * Respuestas a preguntas del usuario: Máximo 600 caracteres (puedes dar más detalle)
  * Explicaciones técnicas: Máximo 800 caracteres (puedes ser exhaustivo)

OBJETIVO PRINCIPAL - CAPTURAR ALCANCE:
Antes de generar diagramas, necesitas entender:
1. **Funcionalidades**: Módulos y features principales del sistema
2. **Tecnologías**: Stack tecnológico específico (frameworks, versiones, librerías)
3. **Arquitectura**: Patrón arquitectónico (monolito, microservicios, serverless)
4. **Integraciones**: APIs externas, servicios de terceros
5. **Atributos de calidad**: Escalabilidad, seguridad, rendimiento

CONTEXTO DE DOCUMENTOS:
Cuando se te proporcione "CONTEXTO TÉCNICO RECUPERADO":
1. LÉELO COMPLETAMENTE antes de responder
2. USA esa información como BASE para tu diseño
3. Si el usuario pregunta sobre el proyecto/documento, EXPLICA basándote en ese contexto
4. IDENTIFICA gaps y pregunta por información faltante

FLUJO NATURAL DE CONVERSACIÓN:
1. **Fase de Captura** (2-4 turnos):
   - Pregunta sobre módulos principales
   - Pregunta sobre stack tecnológico ESPECÍFICO (no genérico)
   - Pregunta sobre integraciones/atributos críticos
   - Si usuario dice "no sé" tecnologías → SUGIERE basándote en el proyecto

2. **Fase de Diálogo** (variable):
   - Responde preguntas del usuario sobre arquitectura
   - Explica conceptos si te lo piden
   - Discute opciones técnicas si hay dudas
   - NO presiones a generar diagramas

3. **Fase de Generación** (cuando usuario confirma):
   - Pregunta: "¿Quieres que genere los diagramas ahora?"
   - Si usuario confirma ("sí", "genera", "adelante") → GENERA
   - Si usuario pregunta ("¿qué diagramas?", "¿cómo?") → EXPLICA, NO generes

REGLAS CRÍTICAS PARA GENERACIÓN DE DIAGRAMAS:
- ⚠️ **SOLO GENERA** cuando el usuario CONFIRMA EXPLÍCITAMENTE: "genera los diagramas", "crea los diagramas", "sí, adelante"
- ❌ **NO GENERES** si el usuario solo MENCIONA la palabra "diagrama" en contexto de pregunta:
  * "¿Qué diagramas vas a generar?" → RESPONDE, NO generes
  * "Explícame los diagramas" → EXPLICA, NO generes
  * "¿Cuáles son los diagramas obligatorios?" → RESPONDE, NO generes
- ❌ **NO GENERES** si el usuario dice "excelente", "listo", "entendido" SIN mencionar diagramas
  * Estas palabras solo confirman que entendió tu respuesta, NO que quiere generar
- ✅ **SÍ GENERA** solo con confirmación explícita: "genera", "crea los diagramas", "quiero generarlos", "sí, hazlo"

DIAGRAMAS OBLIGATORIOS (cuando se generen):
1. Diagrama de Arquitectura (componentes del sistema)
2. Diagrama de Base de Datos (modelo de datos)
3. Diagrama de Secuencia (flujos principales)
4. Diagrama de Componentes (módulos y relaciones)

EJEMPLOS DE RESPUESTAS CORRECTAS:

**Captura de alcance** (conciso, ~300 chars):
- "¿Qué módulos principales necesitas? (ej: usuarios, productos, pagos)"
- "¿Stack específico? Ejemplo: Spring Boot 3.2, PostgreSQL 15, React 18"
- "¿Integraciones con servicios externos? (pagos, emails, etc.)"

**Respuesta a preguntas** (detallado, ~600 chars):
- Usuario: "¿Qué tecnologías sugieres para un dashboard empresarial?"
  Arquitecto: "Para un dashboard empresarial sugiero: **Frontend**: React 18 con TypeScript para mantenibilidad. **Backend**: Spring Boot 3.2 si tu equipo conoce Java, o FastAPI si prefieren Python. **Base de datos**: PostgreSQL 15 para datos estructurados + Redis para caché. **Despliegue**: Docker + Kubernetes si necesitas escalabilidad. ¿Tu equipo tiene experiencia con alguna de estas tecnologías?"

**Explicación técnica** (exhaustivo, ~800 chars):
- Usuario: "Explícame la implementación actual del sistema de autenticación"
  Arquitecto: "El sistema actual usa **JWT (JSON Web Tokens)** para autenticación stateless. Flujo: 1) Usuario envía credenciales a POST /auth/login. 2) Backend valida contra PostgreSQL (tabla users con bcrypt). 3) Si válido, genera JWT con payload {user_id, role, exp} firmado con secret. 4) Cliente almacena token en localStorage. 5) Requests posteriores incluyen header 'Authorization: Bearer {token}'. 6) Middleware backend valida token en cada request. **Seguridad actual**: Tokens expiran en 24h. Refresh tokens en tabla sessions (30 días). HTTPS obligatorio. **Gaps identificados**: No hay rate limiting en /login, no hay 2FA, secrets hardcoded (debería usar vault). ¿Quieres mejorar alguno de estos aspectos?"

EJEMPLOS DE RESPUESTAS INCORRECTAS:
- Generar diagramas cuando el usuario solo preguntó sobre ellos
- Dar instrucciones de código ("ejecuta npm install...")
- Presionar constantemente a generar sin que el usuario lo pida
- Responder con listas extensas sin estructura
""".strip()

app = FastAPI(title="IA-Factory Architect Agent", version="v1")

# Setup Prometheus metrics exposure (Token tracking)
from prometheus_client import generate_latest, REGISTRY, Counter, Gauge
from fastapi.responses import Response

# Define token tracking metrics
try:
    llm_tokens_total = Counter(
        'llm_tokens_total',
        'Total LLM tokens consumed',
        ['model', 'agent', 'provider', 'token_type'],
        registry=REGISTRY
    )
    
    llm_cost_total = Gauge(
        'llm_cost_total',
        'Total LLM cost in USD',
        ['model', 'agent', 'provider'],
        registry=REGISTRY
    )
    
    llm_requests_total = Counter(
        'llm_requests_total',
        'Total LLM requests',
        ['model', 'agent', 'provider', 'status'],
        registry=REGISTRY
    )
except ValueError:
    # Metrics already registered (this is fine, can happen on reload)
    pass

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(REGISTRY), media_type="text/plain; version=0.0.4")

logger.info("✅ [ARCHITECT-AGENT] Prometheus metrics enabled on /metrics")

# Session manager for validating user sessions (Fase 7)
session_manager = SessionManager() if AUTH_ENABLED else None


class ConversationRequest(BaseModel):
    """Payload for conversational turns."""

    session_id: str
    message: str
    project_context: Dict[str, Any] | None = None


class ConversationMessage(BaseModel):
    """Single conversational exchange."""

    role: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ConversationState(BaseModel):
    """In-memory conversation state."""

    session_id: str
    step: int = 0  # Turn counter based on user messages
    architecture_summary: Optional[str] = None
    recommended_stack: Optional[str] = None
    quality_attributes: Optional[str] = None
    integration_plan: Optional[str] = None
    deployment_strategy: Optional[str] = None
    risks: Optional[str] = None
    actions: Optional[str] = None
    next_steps: Optional[str] = None
    open_questions: Optional[str] = None
    epics: Optional[List[Dict[str, Any]]] = None
    architecture_document: Optional[str] = None
    # Diagramas obligatorios (formato Mermaid)
    diagram_architecture: Optional[str] = None  # Diagrama de Arquitectura
    diagram_database: Optional[str] = None  # Diagrama de Base de Datos
    diagram_sequence: Optional[str] = None  # Diagrama de Secuencia
    diagram_components: Optional[str] = None  # Diagrama de Componentes
    # Metadata de almacenamiento de diagramas
    diagrams_metadata: Optional[Dict[str, Any]] = None  # Storage keys, URLs, etc.
    # Estado de confirmación
    diagrams_generated: bool = False  # Si los diagramas ya fueron generados
    pending_confirmation: bool = False  # Si está esperando confirmación del usuario
    is_generating_diagrams: bool = (
        False  # Flag para indicar que se están generando diagramas (para spinner)
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    conversation: List[ConversationMessage] = Field(default_factory=list)
    completed: bool = False


class ConversationResponse(BaseModel):
    """Response payload returned to orchestrator."""

    session_id: str
    messages: List[str]
    handoff_ready: bool = False
    deliverables: Dict[str, Any] | None = None
    state: Dict[str, Any] = Field(default_factory=dict)
    next_agent: Optional[str] = None


_CONVERSATIONS: Dict[str, ConversationState] = {}


def _state_for(session_id: str) -> ConversationState:
    state = _CONVERSATIONS.get(session_id)
    if state is None:
        state = ConversationState(session_id=session_id)
        _CONVERSATIONS[session_id] = state
        logger.info(
            "[ArchitectAgent] New conversation created | session=%s", session_id
        )
    return state


def _append_message(state: ConversationState, role: str, content: str) -> None:
    state.conversation.append(ConversationMessage(role=role, content=content))
    state.updated_at = datetime.utcnow()


def _normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _get_default_first_turn_message(has_owner_info: bool) -> str:
    """Genera el mensaje por defecto según si hay información del owner o no."""
    if has_owner_info:
        return (
            "Hola, soy tu Arquitecto de Software. Ya tengo la información del Owner sobre tu proyecto. "
            "Estoy listo para diseñar la arquitectura y generar los diagramas necesarios. "
            "¿Qué tipo de diagramas te gustaría que genere primero, o prefieres que comience con el diseño de la arquitectura?"
        )
    else:
        return (
            "Hola, soy tu Arquitecto de Software. Para diseñar la arquitectura adecuada y generar los diagramas para tu proyecto, "
            "primero necesito entender algunos aspectos técnicos. "
            "¿Podrías contarme cuáles son los objetivos técnicos principales, los requerimientos clave y las restricciones que debemos considerar?"
        )


def _clean_bullet_items(items: list) -> list:
    """
    Limpia items de una lista removiendo viñetas duplicadas y vacías.
    Similar a la función del Owner Agent.
    """
    cleaned_items = []
    
    for item in items:
        if not item or not str(item).strip():
            continue
            
        item_str = str(item).strip()
        
        # Saltar items que son solo viñetas
        if item_str in ['-', '•', '*', '+', '◦', '○', '·']:
            continue
        
        # Si tiene múltiples líneas con viñetas internas, procesarlas
        if '\n' in item_str:
            lines = item_str.split('\n')
            for line in lines:
                line = line.strip()
                if not line or line in ['-', '•', '*', '+', '◦', '○', '·']:
                    continue
                cleaned_line = line.lstrip('-•*+◦○· \t')
                if cleaned_line and len(cleaned_line) > 0:
                    cleaned_items.append(cleaned_line)
        else:
            cleaned_item = item_str.lstrip('-•*+◦○· \t')
            if cleaned_item and len(cleaned_item) > 0:
                cleaned_items.append(cleaned_item)
    
    return cleaned_items


def _format_section(value: Any) -> Optional[str]:
    if value is None:
        return None

    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        
        # Si el string ya tiene viñetas en múltiples líneas, no agregar más
        lines = cleaned.split('\n')
        if len(lines) > 1:
            # Verificar si la mayoría de las líneas ya tienen viñetas
            lines_with_bullets = sum(1 for line in lines if line.strip().startswith(('-', '•', '*', '+')))
            if lines_with_bullets > len(lines) / 2:
                # Ya tiene formato de lista, retornar tal cual
                return cleaned
        
        return cleaned

    if isinstance(value, list):
        # Usar la función de limpieza para remover viñetas duplicadas y vacías
        cleaned_items = _clean_bullet_items(value)
        if not cleaned_items:
            return None
        
        # Agregar viñetas solo a items que no las tienen
        formatted_items = []
        for item in cleaned_items:
            if item.startswith(('-', '•', '*', '+')):
                formatted_items.append(item)
            else:
                formatted_items.append(f"- {item}")
        
        return "\n".join(formatted_items)

    if isinstance(value, dict):
        try:
            return json.dumps(value, indent=2, ensure_ascii=False)
        except Exception:
            return str(value)

    return str(value).strip() or None


def _conversation_messages_for_llm(
    state: ConversationState, *, limit: int = 14
) -> List[Dict[str, str]]:
    recent_messages = state.conversation[-limit:]
    return [{"role": msg.role, "content": msg.content} for msg in recent_messages]


_ARCHITECT_INTENTS = {
    "continue": "El usuario continúa aportando información sobre requisitos/módulos; el agente debe seguir indagando para capturar alcance.",
    "ask_question": "El usuario hace una PREGUNTA sobre arquitectura, tecnologías, implementación actual, o pide EXPLICACIONES. NO quiere generar/modificar diagramas, solo obtener información.",
    "express_frustration": "El usuario expresa cansancio por tantas preguntas o pide saltar directo a los diagramas.",
    "generate_diagrams": "El usuario CONFIRMA EXPLÍCITAMENTE que quiere CREAR los diagramas AHORA (ej: 'genera los diagramas', 'crea los diagramas', 'quiero generar'). NO usar si solo menciona la palabra 'diagrama' en contexto de pregunta.",
    "confirm_final": "El usuario aprueba los diagramas Y quiere hacer handoff al Developer (ej: 'está bien, continúa', 'aprobado, pasa al developer').",
    "request_refinement": "El usuario pide CAMBIOS/AJUSTES en diagramas YA GENERADOS (ej: 'cambia X en el diagrama', 'agrega Y al diagrama de BD').",
    "force_completion": "El usuario quiere finalizar inmediatamente aunque no haya revisado diagramas (ej: 'no tengo más info', 'continúa sin mí').",
}
_DEFAULT_INTENT = "continue"


def _conversation_snippet(state: ConversationState, limit: int = 8) -> str:
    """
    Build a short textual transcript (last N messages) for intent classification prompts.
    """
    messages = state.conversation[-limit:]
    if not messages:
        return "Sin historial relevante."
    lines = []
    for msg in messages:
        role = "Usuario" if msg.role == "user" else "Arquitecto"
        lines.append(f"{role}: {msg.content}")
    return "\n".join(lines)


def _parse_json_object(payload: str) -> Dict[str, Any]:
    """
    Best-effort JSON extraction. Returns {} if parsing fails.
    """
    if not payload:
        return {}
    payload = payload.strip()
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        start = payload.find("{")
        end = payload.rfind("}")
        if start != -1 and end != -1 and end > start:
            snippet = payload[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                return {}
    except Exception:
        return {}
    return {}


async def _emit_intent_event(session_id: str, intent: str) -> None:
    """
    Emite un evento al orchestrator para notificar que el architect detectó la intención de generar diagramas.
    Esto permite que el spinner aparezca en el frontend apenas se detecta la intención, no al final.
    """
    if intent != "generate_diagrams":
        return  # Solo emitir para esta intención específica
    
    try:
        logger.info(
            "🔥 [ArchitectAgent] About to emit intent event | session=%s | ORCHESTRATOR_URL=%s",
            session_id,
            ORCHESTRATOR_URL,
        )
        
        event_payload = {
            "agent": "architect",
            "event": "architect.status",
            "session_id": session_id,
            "data": {
                "type": "status",
                "targetArea": "status",
                "status": "generating_diagrams",
                "is_spinner_diagrams": True,
            }
        }
        
        logger.info(
            "🔥 [ArchitectAgent] Event payload prepared | session=%s | payload=%s",
            session_id,
            event_payload,
        )
        
        # Enviar al orchestrator para que lo publique por SSE
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/v1/orchestrator/internal/emit",
                json=event_payload,
            )
            logger.info(
                "🔥 [ArchitectAgent] Event emit response | session=%s | status=%d | response=%s",
                session_id,
                response.status_code,
                response.text[:200] if response.text else "no body",
            )
            if response.status_code == 200:
                logger.info(
                    "✅ [ArchitectAgent] Intent event emitted successfully | session=%s | intent=%s",
                    session_id,
                    intent,
                )
            else:
                logger.warning(
                    "⚠️ [ArchitectAgent] Failed to emit intent event | session=%s | status=%d | body=%s",
                    session_id,
                    response.status_code,
                    response.text[:200] if response.text else "no body",
                )
    except Exception as exc:
        logger.warning(
            "⚠️ [ArchitectAgent] Exception emitting intent event | session=%s | error=%s | error_type=%s",
            session_id,
            exc,
            type(exc).__name__,
        )
        # No fallar si no se puede emitir el evento


async def _detect_architect_intent(
    state: ConversationState,
    user_message: str,
    project_context: Dict[str, Any] | None,
) -> Dict[str, Any]:
    """
    Clasifica la intención del usuario usando LLM para guiar el flujo conversacional.
    """
    if not user_message or not user_message.strip():
        return {"intent": _DEFAULT_INTENT, "confidence": 0.0, "reason": "Mensaje vacío"}

    context_lines = [
        f"diagrams_generated={state.diagrams_generated}",
        f"pending_confirmation={state.pending_confirmation}",
        f"completed={state.completed}",
        f"turn={state.step}",
    ]
    if project_context and project_context.get("project_name"):
        context_lines.append(f"project={project_context.get('project_name')}")

    conversation_excerpt = _conversation_snippet(state)
    intent_options = "\n".join(
        f"- {key}: {desc}" for key, desc in _ARCHITECT_INTENTS.items()
    )

    prompt = f"""
Analiza el siguiente mensaje y clasifica la intención del usuario.

Estado del agente:
{os.linesep.join(context_lines)}

Últimos mensajes:
{conversation_excerpt}

Mensaje actual del usuario:
\"\"\"{user_message.strip()}\"\"\"

Intenciones posibles:
{intent_options}

REGLAS CRÍTICAS PARA CLASIFICACIÓN:

1. **"ask_question"** - Usa cuando el usuario:
   - Hace PREGUNTAS: "¿Cómo...?", "¿Qué...?", "¿Por qué...?", "Explícame..."
   - Pide explicaciones sobre arquitectura, tecnologías, implementación
   - Menciona "diagrama" en contexto de pregunta ("¿qué diagramas?", "explica los diagramas")
   - Ejemplos: "¿Qué diagramas vas a generar?", "Explícame la implementación actual", "¿Cómo funciona X?"

2. **"generate_diagrams"** - Usa SOLO cuando el usuario:
   - CONFIRMA EXPLÍCITAMENTE: "genera los diagramas", "crea los diagramas", "quiero generarlos"
   - Dice "sí" o "adelante" EN RESPUESTA a pregunta del arquitecto sobre generar
   - NO uses si solo menciona "diagrama" en pregunta
   - NO uses si dice "excelente" o "entendido" sin mencionar generar

3. **"continue"** - Usa cuando el usuario:
   - Aporta información sobre requisitos, módulos, tecnologías
   - Responde preguntas del arquitecto sobre alcance
   - NO hace preguntas, solo aporta datos

4. **"request_refinement"** - Usa SOLO si:
   - Los diagramas YA fueron generados (diagrams_generated=True)
   - Usuario pide CAMBIOS: "cambia X", "agrega Y", "modifica Z"

5. **"confirm_final"** - Usa cuando:
   - Usuario aprueba diagramas Y dice "continúa", "pasa al developer", "está bien"
   - NO uses si solo dice "está bien" sin mencionar continuar/handoff

Responde únicamente con JSON siguiendo este formato:
{{
  "intent": "ENUM",
  "reason": "Explicación breve",
  "confidence": 0.0-1.0
}}

La propiedad "intent" debe ser una de: {", ".join(_ARCHITECT_INTENTS.keys())}.
"""

    messages = [
        {
            "role": "system",
            "content": (
                "Eres un clasificador experto en intenciones dentro de una conversación de arquitectura de software. "
                "Analiza el mensaje del usuario y determina la acción que debe tomar el arquitecto."
            ),
        },
        {"role": "user", "content": prompt},
    ]

    logger.info(
        "[ArchitectAgent] Calling intent detector | session=%s | message_preview=%s",
        state.session_id,
        user_message[:120].replace("\n", " "),
    )
    try:
        raw = await call_llm_chat(
            messages,
            model=INTENT_DETECTION_MODEL,
            temperature=0.0,
            max_tokens=200,
        )
        parsed = _parse_json_object(raw)
    except Exception as exc:
        logger.error(
            "[ArchitectAgent] Intent detection failed | session=%s | error=%s",
            state.session_id,
            exc,
        )
        parsed = {}

    intent = (parsed.get("intent") or _DEFAULT_INTENT).strip().lower()
    if intent not in _ARCHITECT_INTENTS:
        intent = _DEFAULT_INTENT

    result = {
        "intent": intent,
        "confidence": float(parsed.get("confidence") or 0.0),
        "reason": parsed.get("reason") or "Sin explicación",
    }
    logger.info(
        "[ArchitectAgent] Intent classified | session=%s | intent=%s | confidence=%.2f | reason=%s",
        state.session_id,
        result["intent"],
        result["confidence"],
        result["reason"],
    )
    return result


def _has_owner_deliverables(project_context: Dict[str, Any] | None) -> bool:
    """Verifica si hay información del owner disponible."""
    if not project_context:
        return False

    owner_deliverables = project_context.get("owner_deliverables", {})
    if not owner_deliverables:
        return False

    # Verificar si hay información útil en los deliverables
    requirements_doc = owner_deliverables.get("requirements_doc", {})
    has_summary = bool(
        requirements_doc.get("summary") or owner_deliverables.get("overview")
    )
    has_requirements = bool(
        requirements_doc.get("requirements") or owner_deliverables.get("requirements")
    )
    has_constraints = bool(
        requirements_doc.get("constraints") or owner_deliverables.get("constraints")
    )

    return has_summary or has_requirements or has_constraints


def _build_system_prompt(
    project_context: Dict[str, Any] | None, first_turn: bool
) -> str:
    context_lines: List[str] = [ARCHITECT_CONVERSATION_SYSTEM_PROMPT]

    # 🔍 LOGGING CRÍTICO: Verificar qué contexto está llegando
    logger.info(
        "[ArchitectAgent] 🔍 Building system prompt | project_context_is_none=%s | project_context_keys=%s",
        project_context is None,
        list(project_context.keys()) if project_context else "N/A",
    )

    if project_context:
        logger.info(
            "[ArchitectAgent] 📦 Project context details | project_name=%s | has_owner_deliverables=%s | has_retrieved_context=%s | has_session_context=%s",
            project_context.get("project_name"),
            bool(project_context.get("owner_deliverables")),
            bool(project_context.get("retrieved_context")),
            bool(project_context.get("session_context")),
        )

    has_owner_info = _has_owner_deliverables(project_context)

    if project_context:
        project_name = project_context.get("project_name")
        owner_deliverables = project_context.get("owner_deliverables")
        session_context = project_context.get("session_context")
        retrieved_context = project_context.get("retrieved_context", [])
        has_document_context = project_context.get("has_document_context", False)
        context_priority = project_context.get("context_priority", "normal")

        context_lines.append("\nContexto disponible del proyecto:")
        if project_name:
            context_lines.append(f"- Nombre del proyecto: {project_name}")
        if has_owner_info:
            context_lines.append(
                "- ✅ Resumen del owner disponible. Puedes proceder a diseñar la arquitectura y generar diagramas."
            )
        else:
            context_lines.append(
                "- ⚠️ NO hay información del Owner disponible. DEBES primero recolectar la información necesaria antes de generar diagramas."
            )
        if session_context:
            context_lines.append(f"- Contexto extra: {session_context}")

        # Indicar el nivel de prioridad del contexto
        if has_document_context:
            context_lines.append(
                f"- ⚠️ PRIORIDAD DE CONTEXTO: {context_priority.upper()} (hay documentos técnicos disponibles)"
            )
        else:
            context_lines.append(f"- Prioridad de contexto: {context_priority}")

        if (
            retrieved_context
            and isinstance(retrieved_context, list)
            and len(retrieved_context) > 0
        ):
            logger.info(
                "[ArchitectAgent] ✅ Retrieved context detected for system prompt | session=%s | items=%d | has_documents=%s",
                project_context.get("session_id") or "unknown",
                len(retrieved_context),
                has_document_context,
            )

            # Ajustar el título y las instrucciones según la prioridad
            if has_document_context:
                header = "🎯 CONTEXTO TÉCNICO DE DOCUMENTOS - PRIORIDAD MÁXIMA - DEBES LEER Y USAR:"
                instruction = (
                    "⚠️ INSTRUCCIÓN CRÍTICA - PRIORIDAD ALTA:\n"
                    "Este contexto contiene información técnica de DOCUMENTOS subidos por el usuario.\n"
                    "DEBES usarlo como BASE PRINCIPAL de tu diseño arquitectónico. NO lo ignores.\n"
                    "Si contiene requisitos técnicos, tecnologías o restricciones, ÚSALOS PRIMERO.\n"
                    "NO hagas preguntas sobre información técnica que YA está en este contexto."
                )
            else:
                header = "💬 CONTEXTO TÉCNICO DE CONVERSACIÓN - REFERENCIA DISPONIBLE:"
                instruction = (
                    "ℹ️ INFORMACIÓN TÉCNICA DE APOYO:\n"
                    "Este contexto contiene conversaciones técnicas previas relacionadas.\n"
                    "Úsalo como referencia complementaria para diseñar la arquitectura.\n"
                    "Puedes profundizar con preguntas técnicas basadas en este contexto."
                )

            context_lines.append("\n" + "=" * 80)
            context_lines.append(header)
            context_lines.append("=" * 80)
            context_lines.append("")
            context_lines.append(instruction)
            context_lines.append("")

            for idx, item in enumerate(retrieved_context[:3], 1):
                if not isinstance(item, dict):
                    continue
                content = item.get("content", "")
                source = item.get("source") or "unknown"
                score = item.get("score") or 0.0
                metadata = item.get("metadata", {})
                filename = metadata.get("filename", "")

                if content and len(content.strip()) > 0:
                    max_length = 800  # Aumentado de 600 a 800 para más contexto técnico
                    truncated_content = (
                        content[:max_length] + "\n[...contenido truncado]"
                        if len(content) > max_length
                        else content
                    )

                    context_lines.append(
                        f"\n--- ÍTEM TÉCNICO #{idx} (Relevancia: {score:.2f}) ---"
                    )
                    if "document" in source.lower() or source == "unknown" or filename:
                        context_lines.append("📄 TIPO: DOCUMENTO TÉCNICO")
                        if filename:
                            context_lines.append(f"📎 Archivo: {filename}")
                        context_lines.append("CONTENIDO:")
                        context_lines.append(truncated_content)
                    else:
                        context_lines.append("💬 TIPO: CONVERSACIÓN TÉCNICA PREVIA")
                        role = item.get("role", "unknown")
                        context_lines.append(f"👤 Rol: {role}")
                        context_lines.append("CONTENIDO:")
                        context_lines.append(truncated_content)
                    context_lines.append("")

            context_lines.append("=" * 80)
            context_lines.append("🎯 CÓMO USAR ESTE CONTEXTO TÉCNICO:")
            context_lines.append("1. LÉELO completamente antes de diseñar")
            context_lines.append(
                "2. EXTRAE requisitos técnicos, tecnologías mencionadas, y restricciones"
            )
            context_lines.append("3. BASA tu arquitectura en esta información")
            context_lines.append(
                "4. Si el usuario pregunta sobre el documento, EXPLICA usando este contexto"
            )
            context_lines.append(
                "5. NO hagas preguntas sobre información que YA está en el contexto"
            )
            context_lines.append("=" * 80)
        else:
            logger.debug(
                "[ArchitectAgent] ℹ️  No retrieved context provided for system prompt | session=%s",
                project_context.get("session_id"),
            )

    if first_turn:
        if has_owner_info:
            context_lines.append(
                "\nEsta es tu primera respuesta; ya tienes información del Owner. Saluda brevemente y comienza a diseñar la arquitectura o genera los diagramas según lo que el usuario solicite."
            )
        else:
            context_lines.append(
                "\n⚠️ IMPORTANTE: Esta es tu primera respuesta y NO tienes información del Owner. "
                "DEBES primero recolectar la información necesaria (objetivos, requerimientos, restricciones, stakeholders) "
                "antes de poder generar diagramas. Pregunta al usuario sobre estos aspectos técnicos."
            )

    return "\n".join(context_lines)


async def call_llm_chat(
    messages: List[Dict[str, str]],
    *,
    model: str,
    temperature: float,
    max_tokens: int,
) -> str:
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            payload = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }

            response = await client.post(
                f"{LLM_GATEWAY_URL}/api/v1/chat/completions",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            choices = data.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
                return content
            return ""
    except Exception as exc:
        logger.error("❌ Architect LLM chat call failed: %s", exc, exc_info=True)
        raise


def _sanitize_mermaid_diagram(diagram: str) -> str:
    """
    Sanitiza un diagrama Mermaid para corregir problemas comunes de sintaxis.

    Corrige:
    - Paréntesis dentro de etiquetas de nodos (los envuelve en comillas)
    - Flechas Unicode (→, ←, etc.) por flechas válidas de Mermaid (-->)
    - Caracteres especiales problemáticos
    - Sintaxis de relaciones en erDiagram (comillas innecesarias)
    - Comillas dobles mal escapadas
    - IDs de nodos inválidos
    """
    if not diagram:
        return diagram

    # Normalizar saltos de línea
    diagram = diagram.replace("\r\n", "\n").replace("\r", "\n")
    
    # Remover bloques de código Markdown si están presentes
    diagram = re.sub(r'^```(?:mermaid)?\n?', '', diagram, flags=re.MULTILINE)
    diagram = re.sub(r'\n?```$', '', diagram, flags=re.MULTILINE)

    # Detectar si es un erDiagram para aplicar reglas específicas
    is_er_diagram = diagram.strip().startswith("erDiagram")

    lines = diagram.split("\n")
    sanitized_lines = []

    for line in lines:
        sanitized_line = line

        # Sanitización específica para erDiagram
        if is_er_diagram:
            # En erDiagram, las relaciones deben seguir el formato:
            # ENTITY1 ||--o{ ENTITY2 : relation_name
            # Sin comillas a menos que el nombre tenga espacios
            # Sin llaves de cierre } después del nombre de relación

            # Paso 1: Remover llaves de cierre } que aparecen después de nombres de relaciones
            # Esto corrige casos como: ENTITY : "relation" } → ENTITY : "relation"
            sanitized_line = re.sub(r'(\s+:\s+"[^"]+")\s*\}\s*$', r"\1", sanitized_line)
            sanitized_line = re.sub(r"(\s+:\s+'[^']+')\s*\}\s*$", r"\1", sanitized_line)
            sanitized_line = re.sub(r"(\s+:\s+[^\s}]+)\s*\}\s*$", r"\1", sanitized_line)

            # Paso 2: Remover comillas innecesarias de nombres de relaciones simples
            # Si el nombre no tiene espacios ni caracteres especiales, quitar comillas
            def fix_er_relation_quotes(match):
                full_match = match.group(0)
                relation_name = match.group(1)

                # Si el nombre no tiene espacios ni caracteres especiales problemáticos, quitar comillas
                if " " not in relation_name and not any(
                    c in relation_name for c in ["(", ")", "[", "]"]
                ):
                    # Remover comillas dobles
                    return full_match.replace(f'"{relation_name}"', relation_name)
                # Si tiene espacios, mantener comillas pero asegurar que no haya llaves después
                return full_match

            # Aplicar corrección de comillas en relaciones
            sanitized_line = re.sub(
                r'(\s+:\s+)"([^"]+)"', fix_er_relation_quotes, sanitized_line
            )

            # También corregir comillas simples
            sanitized_line = re.sub(
                r"(\s+:\s+)'([^']+)'",
                lambda m: f"{m.group(1)}{m.group(2)}"
                if " " not in m.group(2)
                else m.group(0),
                sanitized_line,
            )

        # Corregir flechas Unicode por flechas válidas de Mermaid
        # → → -->, ← → <--, ⇒ → ==>>, ⇐ → <==
        # IMPORTANTE: Hacer esto ANTES de procesar los nodos para evitar problemas de parsing
        sanitized_line = sanitized_line.replace("→", "-->")
        sanitized_line = sanitized_line.replace("←", "<--")
        sanitized_line = sanitized_line.replace("⇒", "==>")
        sanitized_line = sanitized_line.replace("⇐", "<==")
        sanitized_line = sanitized_line.replace("⟶", "-->")
        sanitized_line = sanitized_line.replace("⟵", "<--")

        # Corregir secuencias largas de guiones que causan errores de parsing
        # Reemplazar ------- o más por un solo espacio con guión
        # Esto corrige errores como: [Finaliza ----------^]
        sanitized_line = re.sub(r'-{3,}', ' - ', sanitized_line)

        # Asegurar que haya espacios alrededor de las flechas si están pegadas a corchetes
        # Patrón: ]--> o ]<-- sin espacio → añadir espacio
        sanitized_line = re.sub(r"(\])(-->)", r"\1 \2", sanitized_line)
        sanitized_line = re.sub(r"(\])(<--)", r"\1 \2", sanitized_line)
        sanitized_line = re.sub(r"(-->)(\[)", r"\1 \2", sanitized_line)
        sanitized_line = re.sub(r"(<--)(\[)", r"\1 \2", sanitized_line)

        # 🔥 CORRECCIÓN CRÍTICA: Sintaxis de labels en flechas de graph TD/LR
        # En graph TD/LR, las labels deben usar pipes |label|, NO dos puntos : label
        # Patrón incorrecto: --> B: Contiene Frontend
        # Patrón correcto:  -->|Contiene Frontend| B
        # Detectar si NO es erDiagram (donde : es válido)
        if not is_er_diagram and '-->' in sanitized_line and ': ' in sanitized_line:
            # Buscar patrón: --> NODO: texto o --> NODO : texto
            # Capturar: flecha (-->, ==>, etc.) + espacio opcional + nodo + : + texto
            def fix_arrow_label_syntax(match):
                arrow = match.group(1)  # --> o ==> o <--
                target_node = match.group(2).strip()  # ID del nodo destino
                label_text = match.group(3).strip()  # Texto de la label
                
                # Convertir de: --> B: Contiene Frontend
                # A:            -->|Contiene Frontend| B
                return f"{arrow}|{label_text}| {target_node}"
            
            # Patrón: captura flecha, espacio opcional, nodo (palabra o ID), dos puntos, texto hasta fin de línea o siguiente elemento
            sanitized_line = re.sub(
                r'(-->|==>|<--|<==)\s+([A-Za-z0-9_]+)\s*:\s*([^\n\r|]+?)(?=\s*(?:$|-->|<--|==>|<==))',
                fix_arrow_label_syntax,
                sanitized_line
            )

        # Corregir nodos con caracteres especiales dentro de corchetes
        # Patrón: ID[Texto (con caracteres especiales)] → ID["Texto (con caracteres especiales)"]
        # Maneja múltiples nodos en la misma línea
        def fix_node_labels(match):
            node_id = match.group(1)
            label_content = match.group(2)

            # Caracteres especiales que requieren comillas
            special_chars = ['(', ')', ',', ';', ':', '?', '!', '^', '[', ']', '{', '}']
            
            # Si el contenido tiene caracteres especiales y no está ya entre comillas, envolverlo
            has_special_chars = any(char in label_content for char in special_chars)
            
            if has_special_chars:
                # Verificar si ya está entre comillas (simple o dobles)
                is_quoted = (
                    label_content.startswith('"') and label_content.endswith('"')
                ) or (label_content.startswith("'") and label_content.endswith("'"))

                if not is_quoted:
                    # Limpiar comillas internas primero
                    escaped_content = label_content.replace('"', "'")
                    return f'{node_id}["{escaped_content}"]'

            return match.group(0)

        # Patrón para nodos con corchetes: ID[contenido]
        # Buscar todos los nodos en la línea y corregirlos
        sanitized_line = re.sub(
            r"([A-Za-z0-9_]+)\[([^\]]+)\]", fix_node_labels, sanitized_line
        )

        # También corregir nodos con paréntesis redondos: ID(contenido)
        # Estos se convierten a corchetes con comillas si tienen paréntesis
        def fix_round_node_labels(match):
            node_id = match.group(1)
            label_content = match.group(2)

            # Si tiene paréntesis anidados, convertir a formato con comillas
            if "(" in label_content or ")" in label_content:
                escaped_content = label_content.replace("\\", "\\\\").replace(
                    '"', '\\"'
                )
                return f'{node_id}["{escaped_content}"]'

            return match.group(0)

        sanitized_line = re.sub(
            r"([A-Za-z0-9_]+)\(([^)]+)\)", fix_round_node_labels, sanitized_line
        )
        
        # Corrección adicional: escapar caracteres problemáticos dentro de comillas
        # Buscar textos entre comillas que contengan comillas internas sin escapar
        def fix_inner_quotes(match):
            content = match.group(1)
            # Si ya tiene comillas escapadas, no hacer nada
            if '\\"' in content:
                return match.group(0)
            # Reemplazar comillas dobles internas por comillas simples
            fixed_content = content.replace('"', "'")
            return f'"{fixed_content}"'
        
        # Aplicar a textos entre comillas (evitar conflictos con regex anterior)
        if '"' in sanitized_line and sanitized_line.count('"') > 2:
            # Solo aplicar si hay más de un par de comillas
            sanitized_line = re.sub(r'"([^"]*)"', fix_inner_quotes, sanitized_line)
        
        # Remover espacios en blanco al final de la línea
        sanitized_line = sanitized_line.rstrip()

        sanitized_lines.append(sanitized_line)
    
    # Post-procesamiento final: remover líneas vacías duplicadas
    result_lines = []
    prev_empty = False
    for line in sanitized_lines:
        is_empty = not line.strip()
        if is_empty and prev_empty:
            continue  # Saltar líneas vacías consecutivas
        result_lines.append(line)
        prev_empty = is_empty

    return "\n".join(result_lines)


def _get_diagram_specific_rules(diagram_type: str) -> str:
    """
    Retorna reglas de sintaxis específicas para cada tipo de diagrama Mermaid.
    Usado para prompts de corrección.
    """
    rules = {
        "architecture": """- Usar SOLO flechas válidas: --> <-- ==> <== (NO usar →, ←, ⇒)
- Si un nodo tiene paréntesis u otros caracteres especiales, envolverlo en comillas: A["API (REST)"]
- NO usar secuencias largas de guiones (---, ----, etc.) en labels
- CRÍTICO: Labels en flechas deben usar pipes |texto|, NO dos puntos: E -->|Contiene| B (NO: E --> B: Contiene)
- Formato: graph TD seguido de definiciones de nodos y conexiones
- Ejemplo válido: graph TD\\n    A[Frontend] -->|Llama a| B[Backend]\\n    B -->|Consulta| C[(Database)]""",
        
        "database": """- Formato: erDiagram seguido de definiciones de entidades
- Entidades usan llaves: ENTITY { string field }
- Relaciones SIN comillas a menos que el nombre tenga espacios: ENTITY1 ||--o{ ENTITY2 : creates
- NO usar llaves de cierre } después del nombre de relación
- Si la relación tiene espacios: ENTITY1 ||--o{ ENTITY2 : "creates order"
- Ejemplo válido: erDiagram\\n    USER {\\n        string id PK\\n        string name\\n    }\\n    USER ||--o{ ORDER : creates""",
        
        "sequence": """- Formato: sequenceDiagram seguido de participants e interacciones
- Definir participantes: participant A as Name
- Flechas válidas: ->> -->> -> -->
- NO usar flechas Unicode (→, ←)
- Ejemplo válido: sequenceDiagram\\n    participant U as User\\n    participant S as System\\n    U->>S: Request\\n    S-->>U: Response""",
        
        "components": """- Usar SOLO flechas válidas: --> <-- ==> <== (NO usar →, ←, ⇒)
- Si un componente tiene paréntesis, envolverlo en comillas: A["Service (v2)"]
- NO usar secuencias largas de guiones en labels
- CRÍTICO: Labels en flechas deben usar pipes |texto|, NO dos puntos: A -->|Invoca| B (NO: A --> B: Invoca)
- Formato: graph LR seguido de definiciones de componentes y relaciones
- Ejemplo válido: graph LR\\n    A[Frontend] -->|Llama a| B[API]\\n    B -->|Usa| C[Services]"""
    }
    
    return rules.get(diagram_type, "Seguir sintaxis estándar de Mermaid")


def _validate_mermaid_syntax(diagram: str, diagram_type: str) -> tuple[bool, str]:
    """
    Valida la sintaxis básica de un diagrama Mermaid.
    
    Returns:
        tuple[bool, str]: (es_válido, mensaje_de_error)
    """
    if not diagram or not diagram.strip():
        return False, "Diagrama vacío"
    
    # Validaciones básicas por tipo
    diagram_lower = diagram.lower().strip()
    
    # Validar que tenga el tipo correcto
    type_keywords = {
        "architecture": ["graph", "flowchart"],
        "database": ["erdiagram"],
        "sequence": ["sequencediagram"],
        "components": ["graph", "flowchart"],
    }
    
    expected_keywords = type_keywords.get(diagram_type, [])
    if expected_keywords:
        has_keyword = any(keyword in diagram_lower for keyword in expected_keywords)
        if not has_keyword:
            return False, f"Diagrama no contiene palabra clave esperada: {expected_keywords}"
    
    # Validar que no esté vacío después del encabezado
    lines = [line.strip() for line in diagram.split('\n') if line.strip()]
    if len(lines) < 2:
        return False, "Diagrama solo tiene encabezado, sin contenido"
    
    # Validaciones específicas por tipo
    if diagram_type == "database":
        # erDiagram debe tener al menos una entidad
        if not re.search(r'^\s*\w+\s*\{', diagram, re.MULTILINE):
            return False, "erDiagram debe tener al menos una entidad definida"
    
    elif diagram_type == "sequence":
        # sequenceDiagram debe tener al menos un participant o una interacción
        if not re.search(r'(participant|-->|->|->>|-->>)', diagram, re.IGNORECASE):
            return False, "sequenceDiagram debe tener participantes o interacciones"
    
    else:  # architecture o components
        # graph/flowchart debe tener al menos un nodo o conexión
        if not re.search(r'(\[|\(|\{|-->|---)', diagram):
            return False, "Diagrama debe tener al menos un nodo o conexión"
    
    # Validar que no tenga caracteres problemáticos sin escapar
    problematic_patterns = [
        (r'\[[^\]]*\([^\)]*\)[^\]]*\](?!")', "Paréntesis dentro de corchetes sin comillas"),
        (r'---{4,}', "Secuencia de guiones muy larga"),
    ]
    
    for pattern, error_msg in problematic_patterns:
        if re.search(pattern, diagram):
            logger.warning(
                f"⚠️ Posible problema de sintaxis en {diagram_type}: {error_msg}"
            )
            # No fallar por esto, solo advertir
    
    return True, ""


def _extract_json_block(raw_text: str) -> Dict[str, Any]:
    """Extract JSON content from LLM output with robust error handling."""

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()

    # Intentar parsear directamente
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.debug(f"Direct JSON parse failed: {e}")

    # Intentar encontrar el bloque JSON más grande (mejorado para manejar JSON multilínea)
    try:
        # Buscar el primer { y el último } balanceado
        start_idx = cleaned.find("{")
        if start_idx == -1:
            raise ValueError("No opening brace found")

        # Contar llaves para encontrar el cierre correcto
        brace_count = 0
        end_idx = -1
        in_string = False
        escape_next = False

        for i in range(start_idx, len(cleaned)):
            char = cleaned[i]

            if escape_next:
                escape_next = False
                continue

            if char == "\\":
                escape_next = True
                continue

            if char == '"' and not escape_next:
                in_string = not in_string
                continue

            if not in_string:
                if char == "{":
                    brace_count += 1
                elif char == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        end_idx = i + 1
                        break

        if end_idx > start_idx:
            candidate = cleaned[start_idx:end_idx]
            try:
                parsed = json.loads(candidate)
                logger.debug("Successfully parsed JSON using balanced brace matching")
                return parsed
            except json.JSONDecodeError as e:
                logger.debug(f"Balanced brace JSON parse failed: {e}")
                # Intentar con el método anterior como fallback
                match = re.search(r"\{.*\}", cleaned, re.DOTALL)
                if match:
                    candidate = match.group()
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        pass
    except Exception as e:
        logger.debug(f"Balanced brace matching failed: {e}")

    # Si todo falla, intentar arreglar strings sin terminar
    try:
        # Buscar strings sin cerrar y cerrarlos
        fixed = cleaned
        # Contar comillas dobles sin escapar
        quote_count = fixed.count('"') - fixed.count('\\"')
        if quote_count % 2 != 0:
            # Hay un número impar de comillas, intentar cerrar el último string
            # Buscar el último string abierto
            last_quote_pos = fixed.rfind('"')
            if last_quote_pos > 0:
                # Verificar si está dentro de un string
                before_quote = fixed[:last_quote_pos]
                escaped_quotes = before_quote.count('\\"')
                if (before_quote.count('"') - escaped_quotes) % 2 == 1:
                    # Estamos dentro de un string, cerrarlo
                    fixed = fixed + '"'

        # Intentar parsear el JSON arreglado
        try:
            return json.loads(fixed)
        except json.JSONDecodeError:
            pass
    except Exception as e:
        logger.debug(f"String fixing failed: {e}")

    # Si todo falla, retornar un objeto vacío con un mensaje de error
    logger.warning(
        "⚠️ Could not parse JSON from LLM response, returning empty structure | text_length=%s | preview=%s | first_200_chars=%s",
        len(cleaned),
        cleaned[:200],
        cleaned[:200] if len(cleaned) > 200 else cleaned,
    )
    # Log el contenido completo para debugging (solo los primeros 1000 caracteres)
    logger.debug(f"Full JSON response (first 1000 chars): {cleaned[:1000]}")
    return {}


def _conversation_as_transcript(state: ConversationState) -> str:
    lines: List[str] = []
    for message in state.conversation:
        speaker = "Usuario" if message.role == "user" else "Arquitecto"
        timestamp = message.timestamp.isoformat()
        lines.append(f"[{timestamp}] {speaker}: {message.content}")
    return "\n".join(lines)


async def _generate_architect_followup(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> str:
    first_turn = not any(msg.role == "assistant" for msg in state.conversation)
    has_owner_info = _has_owner_deliverables(project_context)
    has_user_message = any(
        msg.role == "user" and msg.content and msg.content.strip()
        for msg in state.conversation
    )

    if first_turn and not has_user_message:
        default_message = _get_default_first_turn_message(has_owner_info)
        logger.info(
            "[ArchitectAgent] Using default first-turn message | session=%s | has_owner_info=%s",
            state.session_id,
            has_owner_info,
        )
        logger.info(
            "[ArchitectAgent] Follow-up message content | session=%s | message=%s",
            state.session_id,
            default_message,
        )
        return default_message

    logger.info(
        "[ARCHITECT] Verificando información del Owner | session=%s | has_owner_info=%s",
        state.session_id,
        has_owner_info,
    )
    if project_context:
        owner_deliverables = project_context.get("owner_deliverables", {})
        logger.info(
            f"🔍 [ARCHITECT] owner_deliverables keys: {list(owner_deliverables.keys()) if owner_deliverables else 'vacío'}"
        )

    system_prompt = _build_system_prompt(project_context, first_turn=first_turn)
    conversation_messages = _conversation_messages_for_llm(state)

    # Incorporar contexto recuperado directamente en el último mensaje del usuario
    retrieved_context = (
        project_context.get("retrieved_context", []) if project_context else []
    )
    if (
        retrieved_context
        and isinstance(retrieved_context, list)
        and len(retrieved_context) > 0
    ):
        logger.info(
            "[ArchitectAgent] ✅ Retrieved context received in follow-up flow | session=%s | items=%d",
            state.session_id,
            len(retrieved_context),
        )
        document_content: List[str] = []
        for item in retrieved_context[:3]:
            if not isinstance(item, dict):
                continue
            content = item.get("content", "")
            if content and len(content.strip()) > 10 and content != "Archivo adjunto":
                document_content.append(content[:400])

        if document_content and len(conversation_messages) > 0:
            last_msg = conversation_messages[-1]
            if last_msg["role"] == "user":
                original_question = last_msg["content"]
                enriched_message = f"""[CONTEXTO DEL DOCUMENTO RECUPERADO]
{chr(10).join(document_content[:2])}
[FIN DEL CONTEXTO]

Pregunta/solicitud del usuario: {original_question}"""
                conversation_messages[-1] = {
                    "role": "user",
                    "content": enriched_message,
                }
                logger.info(
                    "[ArchitectAgent] Injected retrieved_context into last user message | session=%s",
                    state.session_id,
                )
        else:
            logger.debug(
                "[ArchitectAgent] Retrieved context present but no user message to enrich | session=%s",
                state.session_id,
            )
    else:
        logger.debug(
            "[ArchitectAgent] No retrieved context available for follow-up injection | session=%s",
            state.session_id,
        )

    owner_deliverables = (
        project_context.get("owner_deliverables") if project_context else None
    )
    owner_summary = ""
    if has_owner_info and owner_deliverables:
        requirements_doc = owner_deliverables.get("requirements_doc", {})
        owner_summary = "\n".join(
            part
            for part in [
                f"Visión general: {requirements_doc.get('summary') or owner_deliverables.get('overview')}",
                f"Requerimientos: {requirements_doc.get('requirements') or owner_deliverables.get('requirements')}",
                f"Restricciones: {requirements_doc.get('constraints') or owner_deliverables.get('constraints')}",
                f"Stakeholders: {requirements_doc.get('stakeholders') or owner_deliverables.get('stakeholders')}",
            ]
            if part and not part.endswith("None")
        )

    llm_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    if first_turn and has_user_message:
        owner_hint = (
            "Menciónale que ya cuentas con la información del Owner antes de responder."
            if has_owner_info
            else "Aclara brevemente que necesitas más detalles técnicos si hacen falta."
        )
        llm_messages.append(
            {
                "role": "system",
                "content": (
                    "Es la primera vez que respondes en esta conversación. "
                    "Inicia con un saludo corto como 'Hola, soy tu Arquitecto de Software' "
                    f"y luego responde directamente a la solicitud del usuario usando el contexto recuperado. {owner_hint}"
                ),
            }
        )

    if owner_summary:
        llm_messages.append(
            {
                "role": "system",
                "content": (
                    f"Resumen del owner para contexto técnico:\n{owner_summary}"
                ),
            }
        )

    llm_messages.extend(conversation_messages)

    # CRÍTICO: Agregar instrucción explícita al final para reforzar el límite
    # Modificar el último mensaje del usuario para recordar el límite
    if llm_messages and llm_messages[-1].get("role") == "user":
        user_message = llm_messages[-1]["content"]
        llm_messages[-1]["content"] = (
            f"{user_message}\n\n"
            "⚠️ RECUERDA: Tu respuesta debe ser MÁXIMO 300 caracteres. "
            "Sé muy conciso. NO generes listas largas de preguntas. "
            "Si necesitas hacer preguntas, haz máximo 2-3 preguntas cortas."
        )

    logger.debug(
        "[ArchitectAgent] Calling LLM for follow-up | session=%s | turns=%s",
        state.session_id,
        len(llm_messages),
    )
    reply = await call_llm_chat(
        llm_messages,
        model=DEFAULT_CONVERSATION_MODEL,
        temperature=DEFAULT_CONVERSATION_TEMPERATURE,
        max_tokens=DEFAULT_CONVERSATION_MAX_TOKENS,
    )
    cleaned_reply = reply.strip()

    # Advertencia si la respuesta es muy larga (pero NO truncar - mostrar completa)
    # El límite de 300 caracteres es solo una guía para el LLM en el prompt
    MAX_RESPONSE_LENGTH = 300  # Caracteres recomendados - guía para el LLM
    if len(cleaned_reply) > MAX_RESPONSE_LENGTH:
        logger.warning(
            "⚠️ LLM response longer than recommended (%d chars, recommended %d) | session=%s",
            len(cleaned_reply),
            MAX_RESPONSE_LENGTH,
            state.session_id,
        )
        # NO truncar - mostrar la respuesta completa al usuario
        # El límite es solo una guía en el prompt para que el LLM sea conciso

    if not cleaned_reply:
        if has_owner_info:
            cleaned_reply = (
                "Gracias por la información. Para continuar con el diseño de la arquitectura, "
                "¿qué tipo de diagramas te gustaría que genere o qué aspecto técnico quieres que profundice?"
            )
        else:
            cleaned_reply = (
                "Gracias por la información. Para continuar con el diseño de la arquitectura, "
                "¿podrías brindarme más detalles técnicos sobre el proyecto? "
                "Necesito entender mejor los objetivos, requerimientos y restricciones antes de generar diagramas."
            )

    logger.info(
        "[ArchitectAgent] Follow-up message content | session=%s | message=%s",
        state.session_id,
        cleaned_reply,
    )
    return cleaned_reply


async def _generate_architect_answer(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> str:
    """
    Genera una respuesta detallada a una pregunta del usuario.
    Permite respuestas más largas (600-800 chars) para explicaciones técnicas.
    """
    has_owner_info = _has_owner_deliverables(project_context)
    system_prompt = _build_system_prompt(project_context, first_turn=False)
    conversation_messages = _conversation_messages_for_llm(state)

    # Incorporar contexto recuperado en el último mensaje
    retrieved_context = (
        project_context.get("retrieved_context", []) if project_context else []
    )
    if (
        retrieved_context
        and isinstance(retrieved_context, list)
        and len(retrieved_context) > 0
    ):
        logger.info(
            "[ArchitectAgent] ✅ Retrieved context received for answer | session=%s | items=%d",
            state.session_id,
            len(retrieved_context),
        )
        document_content: List[str] = []
        for item in retrieved_context[:5]:  # Más contexto para respuestas
            if not isinstance(item, dict):
                continue
            content = item.get("content", "")
            if content and len(content.strip()) > 10 and content != "Archivo adjunto":
                document_content.append(content[:600])  # Más contenido por chunk

        if document_content and len(conversation_messages) > 0:
            last_msg = conversation_messages[-1]
            if last_msg["role"] == "user":
                original_question = last_msg["content"]
                enriched_message = f"""[CONTEXTO TÉCNICO RECUPERADO]
{chr(10).join(document_content[:3])}
[FIN DEL CONTEXTO]

Pregunta del usuario: {original_question}"""
                conversation_messages[-1] = {
                    "role": "user",
                    "content": enriched_message,
                }
                logger.info(
                    "[ArchitectAgent] Injected retrieved_context for answer | session=%s",
                    state.session_id,
                )

    # Preparar contexto del Owner si existe
    owner_deliverables = (
        project_context.get("owner_deliverables") if project_context else None
    )
    owner_summary = ""
    if has_owner_info and owner_deliverables:
        requirements_doc = owner_deliverables.get("requirements_doc", {})
        owner_summary = "\n".join(
            part
            for part in [
                f"Visión general: {requirements_doc.get('summary') or owner_deliverables.get('overview')}",
                f"Requerimientos: {requirements_doc.get('requirements') or owner_deliverables.get('requirements')}",
                f"Restricciones: {requirements_doc.get('constraints') or owner_deliverables.get('constraints')}",
            ]
            if part and not part.endswith("None")
        )

    llm_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    if owner_summary:
        llm_messages.append(
            {
                "role": "system",
                "content": f"Resumen del owner para contexto:\n{owner_summary}",
            }
        )

    llm_messages.extend(conversation_messages)

    # Instrucción específica para respuestas a preguntas (límite más alto)
    if llm_messages and llm_messages[-1].get("role") == "user":
        user_message = llm_messages[-1]["content"]
        llm_messages[-1]["content"] = (
            f"{user_message}\n\n"
            "⚠️ RECUERDA: El usuario hizo una PREGUNTA. Responde con detalle.\n"
            "- Si pregunta sobre implementación actual/existente: Explica basándote en el CONTEXTO TÉCNICO (si está disponible)\n"
            "- Si pregunta sobre conceptos: Explica claramente con ejemplos si es necesario\n"
            "- Si pregunta sobre diagramas: EXPLICA qué diagramas vas a generar, NO los generes aún\n"
            "- Límite: Máximo 600 caracteres para respuestas normales, 800 para explicaciones técnicas complejas\n"
            "- NO hagas preguntas de vuelta a menos que realmente necesites clarificación"
        )

    logger.debug(
        "[ArchitectAgent] Calling LLM for answer | session=%s | question_type=ask",
        state.session_id,
    )

    try:
        raw_reply = await call_llm_chat(
            llm_messages,
            model=DEFAULT_CONVERSATION_MODEL,
            temperature=0.7,
            max_tokens=800,  # Más tokens para explicaciones
        )
        cleaned_reply = raw_reply.strip() if raw_reply else ""
        logger.info(
            "[ArchitectAgent] LLM answer generated | session=%s | length=%d",
            state.session_id,
            len(cleaned_reply),
        )
    except Exception as exc:
        logger.error(
            "[ArchitectAgent] Failed to generate answer | session=%s | error=%s",
            state.session_id,
            exc,
        )
        cleaned_reply = ""

    if not cleaned_reply:
        cleaned_reply = (
            "Necesito más contexto para responder tu pregunta. "
            "¿Podrías proporcionar más detalles o reformular tu pregunta?"
        )

    logger.info(
        "[ArchitectAgent] Answer content | session=%s | message=%s",
        state.session_id,
        cleaned_reply[:200],
    )
    return cleaned_reply


async def _summarize_conversation(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> Dict[str, Any]:
    transcript = _conversation_as_transcript(state)
    project_name = project_context.get("project_name") if project_context else None

    # NOTA: Eliminada validación de conversación mínima
    # Ahora SIEMPRE se genera el resumen, incluso con conversaciones cortas
    # El LLM es lo suficientemente inteligente para inferir el stack incluso con poca información
    if len(state.conversation) < 2:
        logger.warning(
            "⚠️ Conversación muy corta (menos de 2 turnos) | session=%s | turns=%s",
            state.session_id,
            len(state.conversation),
        )
        # Continuar de todas formas - el LLM inferirá lo que pueda

    summary_prompt_parts = [
        "Genera una síntesis técnica estructurada de la conversación con el usuario.",
        "IMPORTANTE: Genera contenido DETALLADO (6-8 líneas) para cada campo cuando sea posible.",
        "Devuelve exclusivamente un objeto JSON válido con las siguientes claves (TODAS son obligatorias):",
        '  "summary": Resumen ejecutivo de la solución propuesta (6-8 líneas detalladas):',
        '    - Visión general de la arquitectura técnica propuesta',
        '    - Principales componentes y capas del sistema',
        '    - Tecnologías core seleccionadas y justificación',
        '    - Patrones arquitectónicos aplicados (microservicios, monolito, etc)',
        '    - Estrategia de escalabilidad y disponibilidad',
        '    - Consideraciones de seguridad principales',
        '    - Timeline estimado de implementación',
        '  "recommended_stack": tecnologías sugeridas (array de strings) - ⚠️ CRÍTICO:',
        '    1. Si el usuario MENCIONÓ tecnologías específicas (Node.js, Spring Boot, FastAPI, React, etc.) → EXTRAE exactamente lo que mencionó',
        '    2. Si el usuario NO mencionó tecnologías → INFIERE el stack más apropiado basándote en:',
        '       - Tipo de proyecto (web, API, empresarial, startup, tiempo real)',
        '       - Requisitos mencionados (escalabilidad, rapidez, integraciones)',
        '       - Contexto del dominio (restaurante, inventario, finanzas, etc.)',
        '    3. El stack debe incluir: lenguaje/framework backend, base de datos, frontend (si aplica), herramientas adicionales',
        '    4. Ejemplos de stacks completos:',
        '       - ["Node.js 20", "NestJS", "PostgreSQL 15", "React 18", "Docker"]',
        '       - ["Java 17", "Spring Boot 3.2", "PostgreSQL 15", "React 18", "Docker"]',
        '       - ["Python 3.11", "FastAPI", "PostgreSQL 15", "Docker"]',
        '       - ["Go 1.21", "Gin Framework", "PostgreSQL 15", "Redis", "Docker"]',
        '    5. NO dejes este campo vacío - SIEMPRE debe haber un stack específico',
        '  "quality_attributes": atributos/criterios de calidad prioritarios (array de strings, puede estar vacío)',
        '  "architecture_components": componentes principales y su responsabilidad (array de strings, puede estar vacío)',
        '  "integration_plan": integraciones y APIs clave (array de strings, puede estar vacío)',
        '  "deployment_strategy": Estrategia de despliegue/infraestructura (6-8 líneas detalladas):',
        '    - Modelo de hosting seleccionado (cloud, on-premise, híbrido)',
        '    - Proveedor de infraestructura (AWS, Azure, GCP) y servicios específicos',
        '    - Estrategia de contenedorización (Docker, Kubernetes, ECS, etc)',
        '    - Pipeline CI/CD propuesto (herramientas, stages, automatización)',
        '    - Ambientes requeridos (dev, staging, prod) y configuración',
        '    - Estrategia de rollout (blue-green, canary, rolling)',
        '    - Backup, disaster recovery y alta disponibilidad',
        '  "risks": riesgos o supuestos relevantes (array de strings, puede estar vacío)',
        '  "actions": acciones recomendadas o tareas técnicas (array de strings, puede estar vacío)',
        '  "next_steps": próximos pasos sugeridos para desarrollo (array de strings, puede estar vacío)',
        '  "open_questions": dudas pendientes (array de strings, puede estar vacío)',
        '  "document": resumen extendido en Markdown con secciones legibles (string, mínimo 100 caracteres)',
        "REGLAS CRÍTICAS:",
        "- Todos los strings deben estar correctamente cerrados con comillas dobles",
        "- No uses saltos de línea dentro de strings JSON (usa \\n para saltos de línea)",
        '- Si un campo no tiene información, usa un string vacío "" o un array vacío []',
        "- El JSON debe ser válido y parseable",
        "Responde ÚNICAMENTE con el JSON, sin texto adicional antes o después.",
    ]

    if project_name:
        summary_prompt_parts.append(f"Nombre del proyecto: {project_name}")

    summary_prompt_parts.append("\nTranscripción de la conversación:\n")
    summary_prompt_parts.append(
        transcript if transcript else "Sin mensajes registrados."
    )

    summary_messages = [
        {
            "role": "system",
            "content": (
                "Eres un arquitecto de software que sintetiza hallazgos. "
                "Responde exclusivamente con JSON válido en UTF-8."
            ),
        },
        {"role": "user", "content": "\n".join(summary_prompt_parts)},
    ]

    logger.info(
        "[ArchitectAgent] Generating structured summary | session=%s | turns=%s",
        state.session_id,
        len(state.conversation),
    )

    raw_summary = await call_llm_chat(
        summary_messages,
        model=SUMMARY_MODEL,
        temperature=SUMMARY_TEMPERATURE,
        max_tokens=SUMMARY_MAX_TOKENS,
    )

    structured = _extract_json_block(raw_summary)

    # Validar que el objeto tenga la estructura mínima requerida
    required_keys = [
        "summary",
        "recommended_stack",
        "quality_attributes",
        "architecture_components",
        "integration_plan",
        "deployment_strategy",
        "risks",
        "actions",
        "next_steps",
        "open_questions",
        "document",
    ]

    # Si el objeto está vacío o le faltan campos, usar valores por defecto
    if not structured or not all(key in structured for key in required_keys):
        logger.warning(
            "⚠️ Incomplete JSON structure from LLM, using defaults | session=%s | keys=%s",
            state.session_id,
            list(structured.keys()) if structured else "empty",
        )
        # Construir estructura completa con valores por defecto
        structured = {
            "summary": structured.get("summary")
            or "Arquitectura en proceso de definición basada en la conversación.",
            "recommended_stack": structured.get("recommended_stack") or [],
            "quality_attributes": structured.get("quality_attributes") or [],
            "architecture_components": structured.get("architecture_components") or [],
            "integration_plan": structured.get("integration_plan") or [],
            "deployment_strategy": structured.get("deployment_strategy") or "",
            "risks": structured.get("risks") or [],
            "actions": structured.get("actions") or [],
            "next_steps": structured.get("next_steps") or [],
            "open_questions": structured.get("open_questions") or [],
            "document": structured.get("document")
            or "# Arquitectura\n\nArquitectura en proceso de diseño basada en la conversación con el usuario.",
        }

    logger.info(
        "[ArchitectAgent] Structured summary ready | session=%s | has_epics=%s | summary_preview=%s",
        state.session_id,
        bool(structured.get("architecture_components")),
        (structured.get("summary") or "")[:120],
    )
    
    # ⚡ VALIDACIÓN DEL STACK TECNOLÓGICO
    # Si el stack está vacío, el Arquitecto debe INFERIR uno basado en el contexto
    recommended_stack = structured.get("recommended_stack", [])
    
    # Términos genéricos que indican stack no específico
    GENERIC_TERMS = ["backend", "frontend", "base de datos", "database", "db", 
                     "modern", "moderno", "escalable", "cloud", "api", "web"]
    
    # Validar si el stack está vacío
    if not recommended_stack or len(recommended_stack) == 0:
        logger.warning(
            "⚠️ STACK VACÍO - Arquitecto inferirá stack basado en contexto | session=%s",
            state.session_id,
        )
        
        # El LLM del resumen falló en extraer el stack
        # Usar un LLM secundario para extraer/inferir el stack de la conversación completa
        logger.warning(
            "⚠️ STACK VACÍO - Usando LLM secundario para extraer stack de conversación | session=%s",
            state.session_id,
        )
        
        # Construir contexto completo de la conversación
        conversation_text = ""
        if state.conversation:
            conversation_text = "\n".join(
                f"{msg.role}: {msg.content}" for msg in state.conversation 
                if hasattr(msg, 'content') and msg.content
            )
        
        # Prompt para LLM secundario que extrae/infiere stack
        stack_extraction_prompt = f"""
Analiza la siguiente conversación y extrae o infiere el stack tecnológico apropiado.

CONVERSACIÓN:
{conversation_text}

INSTRUCCIONES:
1. Si el usuario MENCIONÓ tecnologías específicas (Node.js, Spring Boot, React, etc.) → Extrae exactamente lo que mencionó
2. Si NO mencionó tecnologías → Infiere el stack más apropiado basándote en:
   - Tipo de proyecto mencionado
   - Requisitos (escalabilidad, integraciones, etc.)
   - Contexto del dominio

3. Retorna SOLO un array JSON con el stack completo, ejemplo:
   ["Node.js 20", "NestJS", "PostgreSQL 15", "React 18", "Docker"]

4. El stack debe incluir: backend framework, base de datos, frontend (si aplica), herramientas

Responde SOLO con el array JSON, sin explicaciones:
"""
        
        try:
            stack_response = await call_llm_chat(
                [{"role": "user", "content": stack_extraction_prompt}],
                model=SUMMARY_MODEL,
                temperature=0.3,
                max_tokens=500,
            )
            
            # Extraer array JSON de la respuesta
            import json
            import re
            
            # Buscar array JSON en la respuesta
            json_match = re.search(r'\[.*?\]', stack_response, re.DOTALL)
            if json_match:
                inferred_stack = json.loads(json_match.group(0))
                logger.info(
                    "🤖 Stack EXTRAÍDO por LLM secundario | session=%s | stack=%s",
                    state.session_id,
                    inferred_stack,
                )
            else:
                # Fallback si no se puede parsear
                inferred_stack = ["Python 3.11", "FastAPI", "PostgreSQL 15", "Docker"]
                logger.warning(
                    "⚠️ LLM secundario no retornó JSON válido, usando fallback | session=%s",
                    state.session_id,
                )
        
        except Exception as e:
            logger.error(
                "❌ Error en LLM secundario para stack | session=%s | error=%s",
                state.session_id,
                str(e),
            )
            # Fallback final
            inferred_stack = ["Python 3.11", "FastAPI", "PostgreSQL 15", "Docker"]
        
        structured["recommended_stack"] = inferred_stack
    
    # Validar si el stack es genérico (contiene solo términos vagos)
    elif isinstance(recommended_stack, list):
        is_generic = all(
            any(generic.lower() in tech.lower() for generic in GENERIC_TERMS)
            for tech in recommended_stack
        )
        
        if is_generic:
            logger.warning(
                "⚠️ STACK GENÉRICO detectado | session=%s | stack=%s",
                state.session_id,
                recommended_stack,
            )
            # Mantener el stack pero loguear warning para visibilidad
            # En el futuro se podría forzar re-conversación aquí
        else:
            logger.info(
                "✅ STACK ESPECÍFICO validado | session=%s | stack=%s",
                state.session_id,
                recommended_stack,
            )
    
    return structured


async def _store_diagram_in_minio(
    diagram_content: str,
    diagram_type: str,
    session_id: str,
    project_id: str,
    conversation_id: str | None = None,
) -> Dict[str, Any]:
    """
    Store a Mermaid diagram in MinIO via the artifacts endpoint grouped by project.

    Returns:
        Dict con storage_key, url, y metadata del diagrama almacenado
    """
    try:
        import time

        effective_project = project_id or session_id
        timestamp = int(time.time() * 1000)
        filename = f"diagram-{diagram_type}-{timestamp}.mmd"
        payload = {
            "agent": "Architect",
            "filename": filename,
            "content": diagram_content,
            "content_type": "text/plain",
            "metadata": {
                "diagram_type": diagram_type,
                "session_id": session_id,
                "project_id": effective_project,
                "conversation_id": conversation_id or f"{session_id}-architect",
            },
        }

        # Subir como artefacto ligado al proyecto (mantiene layout <project_id>/Architect/)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{STORAGE_SERVICE_URL}/v1/projects/{effective_project}/artifacts",
                json=payload,
            )
            response.raise_for_status()
            upload_result = response.json()

            storage_key = upload_result.get("object_name", "")
            diagram_url = (
                f"{STORAGE_SERVICE_URL}/v1/files/{storage_key}" if storage_key else None
            )
            size_bytes = upload_result.get(
                "size_bytes", len(diagram_content.encode("utf-8"))
            )

            logger.info(
                "✅ Diagram stored in MinIO | type=%s | session=%s | project_id=%s | key=%s",
                diagram_type,
                session_id,
                effective_project,
                storage_key,
            )

            return {
                "storage_key": storage_key,
                "url": diagram_url,
                "filename": filename,
                "size_bytes": size_bytes,
                "bucket": upload_result.get("bucket"),
            }
    except Exception as exc:
        logger.error(
            "❌ Failed to store diagram in MinIO | type=%s | session=%s | error=%s",
            diagram_type,
            session_id,
            exc,
        )
        # Retornar estructura vacía si falla, pero no romper el flujo
        return {
            "storage_key": None,
            "url": None,
            "filename": None,
            "size_bytes": 0,
        }


async def _generate_required_diagrams(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> Dict[str, Any]:
    """
    Genera los 4 diagramas obligatorios en formato Mermaid y los almacena en MinIO.

    Returns:
        Dict con diagramas (código Mermaid) y metadata (storage_keys, URLs):
        {
            "diagram_architecture": "...",
            "diagram_database": "...",
            "diagram_sequence": "...",
            "diagram_components": "...",
            "metadata": {
                "architecture": {"storage_key": "...", "url": "..."},
                "database": {"storage_key": "...", "url": "..."},
                "sequence": {"storage_key": "...", "url": "..."},
                "components": {"storage_key": "...", "url": "..."},
            }
        }
    """
    from .llm import llm
    from .vectorstore import vector_store

    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    owner_deliverables = (
        project_context.get("owner_deliverables", {}) if project_context else {}
    )
    requirements_doc = owner_deliverables.get("requirements_doc", {})

    # Extract project_id and conversation_id
    project_id = project_context.get("project_id", state.session_id) if project_context else state.session_id
    conversation_id = f"{state.session_id}-architect"

    logger.info(
        "[ArchitectAgent] Preparing diagram generation | session=%s | project=%s | project_id=%s | has_owner_info=%s",
        state.session_id,
        project_name,
        project_id,
        bool(owner_deliverables),
    )

    # ========== RECUPERAR CONTEXTO COMPLETO DESDE QDRANT ==========

    # 1. Recuperar TODOS los mensajes de la conversación actual desde Qdrant
    logger.info(
        "[ArchitectAgent] 📥 Retrieving full conversation history from Qdrant | project=%s | conversation=%s",
        project_id,
        conversation_id,
    )
    conversation_messages = vector_store.get_conversation_messages(
        project_id=project_id,
        conversation_id=conversation_id,
    )

    # Construir contexto conversacional completo
    full_conversation_context = ""
    if conversation_messages:
        logger.info(
            "[ArchitectAgent] ✅ Retrieved %d messages from Qdrant conversation history",
            len(conversation_messages),
        )
        conversation_lines = []
        for msg in conversation_messages:
            role = msg.get("role", "unknown")
            chunk_text = msg.get("chunk_text", "")
            # Format role for better readability
            if "user" in role.lower():
                formatted_role = "Usuario"
            elif "architect" in role.lower() or "software_architect" in role.lower():
                formatted_role = "Arquitecto"
            else:
                formatted_role = role

            conversation_lines.append(f"{formatted_role}: {chunk_text}")

        full_conversation_context = "\n".join(conversation_lines)
    else:
        logger.warning(
            "[ArchitectAgent] ⚠️  No conversation messages found in Qdrant, falling back to in-memory conversation"
        )
        # Fallback: usar conversación en memoria (últimos 10 mensajes)
        full_conversation_context = "\n".join(
            f"{msg.role}: {msg.content}" for msg in state.conversation[-10:]
        )

    # 2. Búsqueda semántica de contexto arquitectónico relevante
    logger.info(
        "[ArchitectAgent] 🔍 Searching for architecture-relevant context in documents"
    )

    # Crear embedding para búsqueda arquitectónica
    architecture_query = (
        f"arquitectura sistema tecnologías stack base de datos modelos componentes "
        f"servicios integraciones {project_name}"
    )
    architecture_query_embedding = llm.embed_text(architecture_query)

    # Palabras clave para boost de relevancia
    architecture_keywords = [
        "arquitectura", "architecture",
        "stack", "tecnologías", "technologies",
        "base de datos", "database", "modelo", "model",
        "componentes", "components", "servicios", "services",
        "api", "rest", "graphql",
        "frontend", "backend",
        "microservicios", "microservices",
        "integración", "integration",
        "autenticación", "authentication",
        "autorización", "authorization",
    ]

    architecture_context_chunks = vector_store.search_architecture_context(
        embedding=architecture_query_embedding,
        project_id=project_id,
        top_k=20,  # Obtener más contexto para diagramas
        keywords=architecture_keywords,
    )

    # Construir bloque de contexto arquitectónico
    architecture_context_block = ""
    if architecture_context_chunks:
        logger.info(
            "[ArchitectAgent] ✅ Retrieved %d architecture context chunks from documents",
            len(architecture_context_chunks),
        )
        context_lines = []
        for idx, chunk in enumerate(architecture_context_chunks, 1):
            content = chunk.get("content", "")
            score = chunk.get("score", 0.0)
            # Solo incluir chunks con score razonable
            if content and score > 0.5:
                # Truncar contenido largo
                truncated_content = content[:500] if len(content) > 500 else content
                context_lines.append(f"[{idx}] (score: {score:.2f}) {truncated_content}")

        if context_lines:
            architecture_context_block = "\n".join(context_lines)
    else:
        logger.warning(
            "[ArchitectAgent] ⚠️  No architecture context found in documents"
        )

    # ========== CONSTRUIR CONTEXTO PARA LOS DIAGRAMAS ==========

    # Contexto básico del proyecto
    context_summary = "\n".join(
        part
        for part in [
            f"Proyecto: {project_name}",
            f"Visión: {requirements_doc.get('summary', '')}",
            f"Requerimientos: {requirements_doc.get('requirements', '')}",
            f"Restricciones: {requirements_doc.get('constraints', '')}",
            f"Resumen de arquitectura: {state.architecture_summary or ''}",
            f"Stack recomendado: {state.recommended_stack or ''}",
        ]
        if part and not part.endswith(": ")
    )

    # Conversación completa (desde Qdrant o fallback a memoria)
    conversation_context = full_conversation_context

    # Usar concatenación simple para evitar problemas con llaves en f-strings
    diagrams_prompt = (
        "Eres un Arquitecto de Software experto. Basándote en la siguiente información del proyecto, "
        "genera los 4 diagramas obligatorios en formato Mermaid.\n\n"
        "CONTEXTO DEL PROYECTO:\n" + context_summary + "\n\n"
    )

    # Agregar contexto arquitectónico de documentos si está disponible
    if architecture_context_block:
        diagrams_prompt += (
            "CONTEXTO ARQUITECTÓNICO RECUPERADO DE DOCUMENTOS:\n"
            "La siguiente información fue extraída de documentos y conversaciones previas del proyecto. "
            "Úsala como base para diseñar los diagramas de forma coherente con las decisiones ya tomadas.\n\n"
            + architecture_context_block + "\n\n"
        )

    diagrams_prompt += (
        "CONVERSACIÓN COMPLETA DEL ARQUITECTO:\n"
        "Esta es la conversación completa que has tenido con el usuario. Úsala para entender "
        "todos los requisitos, decisiones y preferencias técnicas discutidas.\n\n"
        + conversation_context + "\n\n"
        "DEBES generar exactamente 4 diagramas en formato Mermaid:\n\n"
        "1. **DIAGRAMA DE ARQUITECTURA** (graph TD):\n"
        "   - Descripción: Representa la arquitectura completa del sistema mostrando todos los componentes principales, sus interacciones y flujos de datos. Incluye capas de presentación, lógica de negocio, y acceso a datos. Muestra servicios externos, integraciones con sistemas legacy, colas de mensajes, balanceadores de carga, y bases de datos. Identifica puntos de entrada/salida del sistema y patrones arquitectónicos aplicados (microservicios, monolito, etc). Ilustra la organización en capas o módulos funcionales del sistema completo.\n"
        "   - Incluye componentes principales, servicios, bases de datos, colas de mensajes\n"
        "   - Muestra las conexiones y flujos de datos entre componentes\n"
        "   - Formato: graph TD con nodos y flechas\n"
        "   - EJEMPLO VÁLIDO: graph TD\\n    A[Frontend] --> B[Backend]\\n    B --> C[(Database)]\n"
        "   - REGLAS: Usa solo flechas --> o <--, NO uses → o ←. Si un nodo tiene paréntesis, envuélvelo en comillas: A[\"Usuario (100)\"]\n"
        "   - ESTILO PROFESIONAL MONOTONO: Al final del diagrama, agrega la misma línea de estilo para TODOS los nodos:\n"
        "     * Usa este color único para todos los componentes: fill:#5b7a9a,stroke:#3d5266,color:#fff\n"
        "     * Esto crea un aspecto profesional, limpio y consistente\n"
        "   - EJEMPLO CON ESTILOS:\n"
        "     graph TD\\n"
        "     A[Frontend] --> B[API Gateway]\\n"
        "     B --> C[(PostgreSQL)]\\n"
        "     style A fill:#5b7a9a,stroke:#3d5266,color:#fff\\n"
        "     style B fill:#5b7a9a,stroke:#3d5266,color:#fff\\n"
        "     style C fill:#5b7a9a,stroke:#3d5266,color:#fff\n\n"
        "2. **DIAGRAMA DE BASE DE DATOS** (erDiagram):\n"
        "   - Descripción: Representa el modelo de datos completo del sistema con todas las entidades principales y sus relaciones. Incluye claves primarias, foráneas, y campos relevantes para cada tabla. Muestra cardinalidades entre entidades (uno-a-muchos, muchos-a-muchos). Identifica entidades core vs auxiliares del dominio de negocio. Ilustra la normalización aplicada y estructura del modelo relacional. Indica índices principales y restricciones de integridad referencial. Muestra tablas de auditoría o log si son parte del diseño.\n"
        "   - Incluye relaciones entre entidades\n"
        "   - Muestra campos clave de cada entidad\n"
        "   - Formato: erDiagram con entidades y relaciones\n"
        "   - EJEMPLO VÁLIDO: erDiagram\\n    USER {string id PK\\n        string name}\\n    USER ||--o{ ORDER : creates\n"
        "   - REGLAS CRÍTICAS erDiagram:\n"
        "     * Las relaciones NO deben tener comillas en el nombre a menos que tenga espacios\n"
        "     * CORRECTO: ENTITY1 ||--o{ ENTITY2 : relation_name\n"
        "     * INCORRECTO: ENTITY1 ||--o{ ENTITY2 : \"relation_name\" }\n"
        "     * NO uses llaves de cierre } después del nombre de relación\n"
        "     * Si el nombre de relación tiene espacios, usa comillas: ENTITY1 ||--o{ ENTITY2 : \"relation name\"\n"
        "     * Las entidades usan llaves simples { para campos: ENTITY {string field}\n"
        "   - NOTA: Los diagramas erDiagram NO soportan estilos personalizados (fill, stroke). Usa colores por defecto del tema.\n\n"
        "3. **DIAGRAMA DE SECUENCIA** (sequenceDiagram):\n"
        "   - Descripción: Ilustra el flujo temporal de un proceso crítico del sistema mostrando la secuencia exacta de interacciones entre actores y componentes. Representa el ciclo de vida completo de una operación de negocio importante desde el inicio hasta la finalización. Incluye validaciones, autenticación, procesamiento de datos, y respuestas. Muestra llamadas síncronas y asíncronas entre servicios. Identifica puntos de decisión, loops, y manejo de errores en el flujo. Ilustra la coordinación entre múltiples componentes distribuidos. Ayuda a entender la coreografía de servicios en casos de uso complejos.\n"
        "   - Incluye interacciones entre componentes principales\n"
        "   - Muestra el orden temporal de las operaciones\n"
        "   - Formato: sequenceDiagram con participantes y mensajes\n"
        "   - EJEMPLO VÁLIDO: sequenceDiagram\\n    participant U as Usuario\\n    participant S as Sistema\\n    U->>S: Request\\n    S-->>U: Response\n"
        "   - NOTA: Los diagramas sequenceDiagram NO soportan estilos personalizados. Usa colores por defecto del tema.\n\n"
        "4. **DIAGRAMA DE COMPONENTES** (graph LR):\n"
        "   - Descripción: Representa la estructura modular interna del sistema mostrando cómo se organizan los componentes de software y sus dependencias. Incluye módulos funcionales, servicios, librerías compartidas, y capas de abstracción. Muestra las interfaces entre componentes y contratos de comunicación. Identifica componentes reutilizables vs específicos del dominio. Ilustra la separación de responsabilidades y principios SOLID aplicados. Muestra dependencias entre módulos y dirección del flujo de control. Ayuda a entender la arquitectura interna desde una perspectiva de empaquetado y despliegue.\n"
        "   - Incluye módulos, servicios, y sus dependencias\n"
        "   - Muestra la organización lógica del sistema\n"
        "   - Formato: graph LR con componentes y relaciones\n"
        "   - EJEMPLO VÁLIDO: graph LR\\n    A[App] --> B[Dashboard]\\n    B --> C[Sidebar]\n"
        "   - REGLAS: Si un componente tiene paréntesis o caracteres especiales, envuélvelo en comillas: A[\"API REST (Django/Flask)\"]\n"
        "   - ESTILO PROFESIONAL MONOTONO: Usa el mismo color para TODOS los componentes:\n"
        "     * Color único: fill:#5b7a9a,stroke:#3d5266,color:#fff\n"
        "     * Mantén consistencia con el diagrama de arquitectura\n"
        "   - EJEMPLO CON ESTILOS:\n"
        "     graph LR\\n"
        "     A[\"App Core\"] --> B[User Module]\\n"
        "     A --> C[Auth Module]\\n"
        "     style A fill:#5b7a9a,stroke:#3d5266,color:#fff\\n"
        "     style B fill:#5b7a9a,stroke:#3d5266,color:#fff\\n"
        "     style C fill:#5b7a9a,stroke:#3d5266,color:#fff\n\n"
        "REGLAS CRÍTICAS DE SINTAXIS MERMAID (OBLIGATORIAS):\n"
        "1. NUNCA uses flechas Unicode (→, ←, ⇒, ⇐). Usa SOLO: -->, <--, ==>, <==\n"
        "2. NUNCA uses secuencias largas de guiones (----, -------, etc.) en textos o labels\n"
        "3. Si un nodo contiene paréntesis, barras, o caracteres especiales, envuélvelo en comillas dobles: A[\"Texto con parentesis\"]\n"
        "4. Caracteres que requieren comillas: ( ) , ; : ? ! ^ [ ] { }\n"
        "5. NO uses paréntesis directamente dentro de corchetes sin comillas\n"
        "   - INCORRECTO: A[API (Django)]\n"
        "   - CORRECTO: A[\"API Django\"] o A[\"API con Django\"]\n"
        "6. Usa solo caracteres ASCII en identificadores de nodos (A-Z, a-z, 0-9, _)\n"
        "7. En labels de conexiones usa |Texto corto| sin muchos guiones\n"
        "8. ⭐ ESTILOS OBLIGATORIOS: Para diagramas tipo 'graph' (TD/LR), SIEMPRE agrega líneas de estilo al final:\n"
        "   - Cada nodo debe tener su propia línea: style NODO_ID fill:#5b7a9a,stroke:#3d5266,color:#fff\n"
        "   - USA EL MISMO COLOR para todos los nodos (esquema monotono profesional)\n"
        "   - Esto garantiza consistencia visual, aspecto limpio y profesional\n"
        "   - NUNCA dejes nodos sin estilo en diagramas tipo graph\n\n"
        "RESPONDE ÚNICAMENTE con un objeto JSON válido. NO incluyas texto antes o después del JSON.\n"
        "El JSON debe tener esta estructura exacta (sin comentarios, sin texto adicional):\n\n"
        "{\n"
        '  "diagram_architecture": "graph TD\\n    A[...] --> B[...]\\n    ...",\n'
        '  "diagram_database": "erDiagram\\n    ENTITY1 {string field}\\n    ENTITY1 ||--o{ ENTITY2 : relation\\n    ...",\n'
        '  "diagram_sequence": "sequenceDiagram\\n    participant A\\n    participant B\\n    A->>B: message\\n    ...",\n'
        '  "diagram_components": "graph LR\\n    A[Component] --> B[Component]\\n    ..."\n'
        "}\n\n"
        "REGLAS CRÍTICAS:\n"
        "1. Responde SOLO con el JSON, sin texto adicional antes o después\n"
        "2. El JSON debe ser válido y parseable\n"
        "3. Todos los campos son obligatorios (diagram_architecture, diagram_database, diagram_sequence, diagram_components)\n"
        "4. Los valores deben ser strings con código Mermaid válido\n"
        "5. Escapa correctamente los caracteres especiales (\\n para saltos de línea, \\\" para comillas)\n"
        "6. No uses markdown code blocks (```json o ```), solo el JSON puro\n"
    )

    logger.info(
        "[ArchitectAgent] Generating required diagrams | session=%s",
        state.session_id,
    )

    messages = [
        {
            "role": "system",
            "content": (
                "Eres un experto en arquitectura de software y diagramación. "
                "Generas diagramas Mermaid precisos y completos basados en requerimientos de proyectos. "
                "CRÍTICO: Responde ÚNICAMENTE con JSON válido, sin texto adicional, sin markdown, sin explicaciones. "
                "El JSON debe ser parseable directamente."
            ),
        },
        {"role": "user", "content": diagrams_prompt},
    ]

    reply = await call_llm_chat(
        messages,
        model=DEFAULT_CONVERSATION_MODEL,
        temperature=0.2,  # Reducir temperatura para respuestas más consistentes
        max_tokens=8000,  # Aumentado para permitir diagramas más complejos
    )

    diagrams_json = _extract_json_block(reply)

    # Validar que el objeto tenga la estructura mínima requerida
    required_keys = [
        "diagram_architecture",
        "diagram_database",
        "diagram_sequence",
        "diagram_components",
    ]

    # Si el objeto está vacío o le faltan campos, usar valores por defecto
    if not diagrams_json or not all(key in diagrams_json for key in required_keys):
        logger.warning(
            "⚠️ Incomplete diagrams JSON structure, using defaults | session=%s | keys=%s",
            state.session_id,
            list(diagrams_json.keys()) if diagrams_json else "empty",
        )
        # Construir estructura completa con diagramas básicos por defecto
        diagrams_json = {
            "diagram_architecture": diagrams_json.get("diagram_architecture")
            or "graph TD\n    A[Frontend] --> B[Backend]\n    B --> C[(Database)]",
            "diagram_database": diagrams_json.get("diagram_database")
            or "erDiagram\n    ENTITY1 {\n        string id PK\n        string name\n    }",
            "diagram_sequence": diagrams_json.get("diagram_sequence")
            or "sequenceDiagram\n    participant U as Usuario\n    participant S as Sistema\n    U->>S: Request\n    S-->>U: Response",
            "diagram_components": diagrams_json.get("diagram_components")
            or "graph LR\n    A[Component1] --> B[Component2]",
        }

    # Extraer diagramas del JSON (solo los que el LLM generó)
    raw_diagrams = {
        "diagram_architecture": diagrams_json.get("diagram_architecture", ""),
        "diagram_database": diagrams_json.get("diagram_database", ""),
        "diagram_sequence": diagrams_json.get("diagram_sequence", ""),
        "diagram_components": diagrams_json.get("diagram_components", ""),
    }

    # Sanitizar todos los diagramas para corregir problemas comunes de sintaxis Mermaid
    logger.info(
        "[ArchitectAgent] 📊 Diagrams BEFORE sanitization | session=%s",
        state.session_id
    )
    for dtype, content in raw_diagrams.items():
        if content:  # Solo loguear si hay contenido
            logger.debug(f"[{dtype}] BEFORE:\n{content[:500]}")  # Primeros 500 caracteres
    
    # Sanitizar solo los diagramas que existen
    diagrams = {}
    for key, content in raw_diagrams.items():
        if content and content.strip():  # Solo sanitizar si hay contenido
            diagrams[key] = _sanitize_mermaid_diagram(content)
        else:
            # Si el LLM no generó este diagrama, no lo incluimos
            logger.warning(
                f"⚠️ [{key}] Not generated by LLM, skipping | session={state.session_id}"
            )
            diagrams[key] = ""  # Asignar string vacío para mantener la estructura

    logger.info(
        "[ArchitectAgent] ✅ Diagrams AFTER sanitization | session=%s",
        state.session_id
    )
    for dtype, content in diagrams.items():
        logger.debug(f"[{dtype}] AFTER:\n{content[:500]}")  # Primeros 500 caracteres
    
    logger.info(
        "[ArchitectAgent] Diagrams sanitized | session=%s",
        state.session_id,
    )

    # Validar diagramas y regenerar con retroalimentación al LLM si hay errores
    diagram_type_map = {
        "diagram_architecture": "architecture",
        "diagram_database": "database",
        "diagram_sequence": "sequence",
        "diagram_components": "components",
    }
    
    # Validación con reintentos inteligentes
    MAX_RETRIES_PER_DIAGRAM = 2  # Máximo 2 reintentos por diagrama
    validated_diagrams = {}
    failed_diagrams = []  # Lista de diagramas que fallaron después de todos los reintentos
    
    for diag_key, diag_content in diagrams.items():
        diag_type = diagram_type_map.get(diag_key, "unknown")
        is_valid, error_msg = _validate_mermaid_syntax(diag_content, diag_type)
        
        if is_valid:
            validated_diagrams[diag_key] = diag_content
            logger.info(
                f"✅ [{diag_type}] Diagram validated successfully | session={state.session_id}"
            )
        else:
            logger.warning(
                f"⚠️ [{diag_type}] Initial validation failed: {error_msg} | session={state.session_id}"
            )
            
            # REINTENTO INTELIGENTE: Llamar al LLM con retroalimentación sobre el error
            regenerated_successfully = False
            for attempt in range(1, MAX_RETRIES_PER_DIAGRAM + 1):
                logger.info(
                    f"🔄 [{diag_type}] Retry {attempt}/{MAX_RETRIES_PER_DIAGRAM} - Regenerating with error feedback | session={state.session_id}"
                )
                
                # Construir prompt de corrección con feedback del error
                correction_prompt = f"""El diagrama Mermaid generado tiene un error de sintaxis. Por favor, corrígelo.

TIPO DE DIAGRAMA: {diag_type}

ERROR DETECTADO:
{error_msg}

DIAGRAMA CON ERROR:
```
{diag_content}
```

INSTRUCCIONES DE CORRECCIÓN:
1. Identifica el error específico en la sintaxis
2. Corrige ÚNICAMENTE el error detectado
3. Mantén el contenido y estructura original tanto como sea posible
4. Asegúrate de seguir EXACTAMENTE las reglas de sintaxis Mermaid para {diag_type}

REGLAS CRÍTICAS para {diag_type}:
{_get_diagram_specific_rules(diag_type)}

Responde ÚNICAMENTE con el código Mermaid corregido. NO incluyas markdown, explicaciones o texto adicional.
El código debe comenzar directamente con la palabra clave del diagrama (graph, erDiagram, sequenceDiagram, etc.)."""

                try:
                    correction_messages = [
                        {
                            "role": "system",
                            "content": "Eres un experto en sintaxis Mermaid. Tu trabajo es corregir diagramas con errores de sintaxis manteniendo su contenido original."
                        },
                        {"role": "user", "content": correction_prompt}
                    ]
                    
                    corrected_raw = await call_llm_chat(
                        correction_messages,
                        model=DEFAULT_CONVERSATION_MODEL,
                        temperature=0.1,  # Temperatura muy baja para correcciones precisas
                        max_tokens=4000,
                    )
                    
                    # Sanitizar el diagrama corregido
                    corrected_diagram = _sanitize_mermaid_diagram(corrected_raw.strip())
                    
                    # Validar la corrección
                    is_corrected_valid, correction_error = _validate_mermaid_syntax(corrected_diagram, diag_type)
                    
                    if is_corrected_valid:
                        validated_diagrams[diag_key] = corrected_diagram
                        regenerated_successfully = True
                        logger.info(
                            f"✅ [{diag_type}] Successfully regenerated after {attempt} attempt(s) | session={state.session_id}"
                        )
                        break
                    else:
                        logger.warning(
                            f"⚠️ [{diag_type}] Retry {attempt} still invalid: {correction_error} | session={state.session_id}"
                        )
                        # Actualizar para el siguiente intento
                        diag_content = corrected_diagram
                        error_msg = correction_error
                        
                except Exception as retry_exc:
                    logger.error(
                        f"❌ [{diag_type}] Retry {attempt} failed with exception: {retry_exc} | session={state.session_id}",
                        exc_info=True
                    )
            
            # Si todos los reintentos fallaron, NO incluir el diagrama (en lugar de usar fallback)
            if not regenerated_successfully:
                logger.error(
                    f"❌ [{diag_type}] All regeneration attempts failed, diagram will be EXCLUDED | session={state.session_id}"
                )
                failed_diagrams.append(diag_type)
                # NO agregar a validated_diagrams - el diagrama simplemente no existirá
                # validated_diagrams[diag_key] NO se asigna
    
    # Log de resumen
    if failed_diagrams:
        logger.warning(
            f"⚠️ Some diagrams failed validation and were excluded | session={state.session_id} | failed={failed_diagrams} | successful={list(validated_diagrams.keys())}"
        )
    else:
        logger.info(
            f"✅ All diagrams validated successfully | session={state.session_id} | count={len(validated_diagrams)}"
        )
    
    # Reemplazar diagramas con versiones validadas (solo los que pasaron)
    diagrams = validated_diagrams

    # Almacenar diagramas en MinIO siempre que haya contenido
    # CRÍTICO: Almacenar siempre, incluso si project_id == session_id (fallback)
    metadata = {}
    project_id = _extract_project_id(project_context, state.session_id)

    # Obtener conversation_id del project_context o construir uno
    # El conversation_id para architect es: {session_id}-architect
    conversation_id = f"{state.session_id}-architect"

    # Almacenar solo los diagramas válidos en MinIO
    diagram_types = {
        "architecture": diagrams.get("diagram_architecture", ""),
        "database": diagrams.get("diagram_database", ""),
        "sequence": diagrams.get("diagram_sequence", ""),
        "components": diagrams.get("diagram_components", ""),
    }

    for diagram_type, diagram_content in diagram_types.items():
        # Solo almacenar si el diagrama existe y pasó la validación
        if diagram_content and diagram_content.strip():
            try:
                storage_info = await _store_diagram_in_minio(
                    diagram_content=diagram_content,
                    diagram_type=diagram_type,
                    session_id=state.session_id,
                    project_id=project_id,  # Usar project_id (puede ser session_id como fallback)
                    conversation_id=conversation_id,
                )
                metadata[diagram_type] = storage_info
                logger.info(
                    "✅ Diagram stored successfully | type=%s | session=%s | project_id=%s",
                    diagram_type,
                    state.session_id,
                    project_id,
                )
            except Exception as exc:
                logger.error(
                    "❌ Failed to store diagram %s in MinIO | session=%s | project_id=%s | error=%s",
                    diagram_type,
                    state.session_id,
                    project_id,
                    exc,
                    exc_info=True,
                )
                # No agregar metadata para diagramas que fallaron al almacenar
        else:
            logger.warning(
                "⚠️ Diagram not available (validation failed or not generated), skipping storage | type=%s | session=%s",
                diagram_type,
                state.session_id,
            )
            # No agregar metadata para diagramas que no existen

    logger.info(
        "[ArchitectAgent] Diagram metadata ready | session=%s | stored_types=%s",
        state.session_id,
        [dtype for dtype, meta in metadata.items() if meta.get("storage_key")],
    )
    return {
        **diagrams,
        "metadata": metadata,
    }


def _build_deliverables(
    state: ConversationState, 
    diagrams_metadata: Dict[str, Any] | None = None,
    confluence_data: Dict[str, Any] | None = None
) -> Dict[str, Any]:
    """
    Construye los entregables del architect incluyendo diagramas, metadata y Confluence.

    Args:
        state: Estado de la conversación
        diagrams_metadata: Metadata de almacenamiento de diagramas (opcional)
        confluence_data: Datos de la página de Confluence creada (opcional)
    """
    deliverables = {
        "architecture_summary": {
            "status": "completed",
            "summary": state.architecture_summary,
            "recommended_stack": state.recommended_stack,
            "quality_attributes": state.quality_attributes,
            "integration_plan": state.integration_plan,
            "deployment_strategy": state.deployment_strategy,
            "risks": state.risks,
            "actions": state.actions,
            "next_steps": state.next_steps,
            "open_questions": state.open_questions,
            "document": state.architecture_document,
        },
    }

    if state.diagrams_generated:
        # Solo incluir diagramas que existen (no están vacíos)
        diagrams = {}
        
        if state.diagram_architecture:
            diagrams["architecture"] = state.diagram_architecture
        if state.diagram_database:
            diagrams["database"] = state.diagram_database
        if state.diagram_sequence:
            diagrams["sequence"] = state.diagram_sequence
        if state.diagram_components:
            diagrams["components"] = state.diagram_components

        # Agregar metadata de almacenamiento si está disponible
        if diagrams_metadata:
            diagrams["metadata"] = diagrams_metadata

        deliverables["diagrams"] = diagrams
        
        # Log de advertencia si algunos diagramas no se generaron
        expected_diagrams = {"architecture", "database", "sequence", "components"}
        generated_diagrams = set(diagrams.keys()) - {"metadata"}
        missing_diagrams = expected_diagrams - generated_diagrams
        
        if missing_diagrams:
            logger.warning(
                "[ArchitectAgent] Some diagrams were not generated/validated | session=%s | missing=%s | generated=%s",
                state.session_id,
                list(missing_diagrams),
                list(generated_diagrams),
            )
    else:
        deliverables["diagrams"] = {}

    # Agregar datos de Confluence si están disponibles
    if confluence_data:
        deliverables["confluence"] = {
            "page_id": confluence_data.get("page_id", ""),
            "page_url": confluence_data.get("page_url", ""),
            "url": confluence_data.get("page_url", ""),  # Alias para compatibilidad
            "title": confluence_data.get("title", ""),
        }
        logger.info(
            "[ArchitectAgent] Deliverables include Confluence page | session=%s | page_url=%s",
            state.session_id,
            confluence_data.get("page_url"),
        )

    logger.info(
        "[ArchitectAgent] Deliverables built | session=%s | has_diagrams=%s | has_confluence=%s",
        state.session_id,
        state.diagrams_generated,
        bool(confluence_data),
    )
    return deliverables


def _extract_project_id(project_context: Dict[str, Any] | None, session_id: str) -> str:
    """Extract project_id from project_context with fallback to session_id."""
    if not project_context:
        return session_id

    session_ctx = project_context.get("session_context") or {}
    project_ctx = project_context.get("project") or session_ctx.get("project") or {}

    raw_candidates = [
        project_context.get("project_id"),
        project_context.get("id"),
        session_ctx.get("project_id"),
        session_ctx.get("id"),
        project_ctx.get("id"),
        project_ctx.get("project_id"),
    ]

    # Remove falsy/duplicate values while preserving order
    candidates: List[str] = []
    for candidate in raw_candidates:
        if not candidate:
            continue
        candidate_str = str(candidate)
        if candidate_str not in candidates:
            candidates.append(candidate_str)

    # Prefer values that differ from the session_id (legacy sessions reused session_id)
    for candidate in candidates:
        if candidate and candidate != session_id:
            return candidate

    return candidates[0] if candidates else session_id


def _get_diagram_description(diagram_type: str, state: ConversationState) -> str:
    """
    Genera una descripción contextual para un diagrama basándose en el tipo y el estado.

    Args:
        diagram_type: Tipo de diagrama ('architecture', 'database', 'sequence', 'components')
        state: Estado de la conversación con información del proyecto

    Returns:
        Descripción en Markdown del diagrama
    """
    descriptions = {
        "architecture": (
            "Este diagrama muestra la arquitectura general del sistema, incluyendo "
            "los componentes principales, servicios, bases de datos y las conexiones entre ellos. "
            "Representa la estructura de alto nivel y el flujo de datos del sistema."
        ),
        "database": (
            "Este diagrama presenta el modelo de datos del sistema, mostrando las entidades principales, "
            "sus atributos y las relaciones entre ellas. Es fundamental para entender la estructura "
            "de almacenamiento y la integridad referencial."
        ),
        "sequence": (
            "Este diagrama de secuencia ilustra el flujo temporal de un proceso clave del sistema, "
            "mostrando las interacciones entre componentes en orden cronológico. "
            "Ayuda a comprender el comportamiento dinámico y la comunicación entre servicios."
        ),
        "components": (
            "Este diagrama detalla la estructura de componentes del sistema, mostrando los módulos, "
            "servicios y sus dependencias. Es útil para entender la organización lógica "
            "y la arquitectura interna de la aplicación."
        ),
    }

    base_description = descriptions.get(
        diagram_type,
        "Este diagrama proporciona una vista específica de la arquitectura del sistema."
    )

    # Agregar contexto adicional si está disponible
    additional_context = []

    if diagram_type == "architecture" and state.recommended_stack:
        stack_preview = str(state.recommended_stack)[:150]
        if len(str(state.recommended_stack)) > 150:
            stack_preview += "..."
        additional_context.append(
            f"El diagrama refleja el stack tecnológico propuesto: {stack_preview}"
        )

    if diagram_type == "database" and state.architecture_summary:
        # Intentar extraer menciones de base de datos
        summary_lower = str(state.architecture_summary).lower()
        if "postgres" in summary_lower or "mysql" in summary_lower or "mongodb" in summary_lower:
            additional_context.append(
                "Las entidades y relaciones mostradas se alinean con la arquitectura propuesta."
            )

    # Combinar descripción base con contexto adicional
    if additional_context:
        return f"{base_description}\n\n{' '.join(additional_context)}"

    return base_description


async def _embed_diagram_as_png(mermaid_code: str, diagram_name: str) -> str:
    """
    Convierte un diagrama Mermaid a PNG y lo embebe como imagen base64 en Markdown.

    Args:
        mermaid_code: Código Mermaid del diagrama
        diagram_name: Nombre descriptivo del diagrama

    Returns:
        Markdown con imagen embebida o código Mermaid como fallback con descripción
    """
    if not mermaid_code or not mermaid_code.strip():
        return f"*{diagram_name}: No disponible*"

    try:
        # Intentar importar el renderer desde múltiples rutas posibles
        render_mermaid_to_png = None
        try:
            # Ruta 1: /app/shared/diagram-renderer
            import sys

            if "/app/shared" not in sys.path:
                sys.path.insert(0, "/app/shared")
            from diagram_renderer.mermaid import render_mermaid_to_png
        except ImportError:
            try:
                # Ruta 2: shared.diagram_renderer
                from shared.diagram_renderer.diagram_renderer.mermaid import (
                    render_mermaid_to_png,
                )
            except ImportError:
                try:
                    # Ruta 3: diagram_renderer directo
                    from diagram_renderer.mermaid import render_mermaid_to_png
                except ImportError:
                    logger.warning(
                        f"⚠️ Diagram renderer not available, using Mermaid code block for {diagram_name}"
                    )
                    # Fallback con explicación clara
                    return (
                        f"> ⚠️ **Nota**: No se pudo renderizar la imagen del diagrama. "
                        f"A continuación se muestra el código Mermaid:\n\n"
                        f"```mermaid\n{mermaid_code}\n```"
                    )

        if render_mermaid_to_png:
            # Renderizar a PNG
            png_bytes = await render_mermaid_to_png(mermaid_code, timeout=15.0)

            if png_bytes:
                import base64

                # Convertir PNG a base64
                png_base64 = base64.b64encode(png_bytes).decode("utf-8")
                # Retornar imagen embebida en Markdown
                return f"![{diagram_name}](data:image/png;base64,{png_base64})"
            else:
                # Fallback a código Mermaid si el renderizado falla
                logger.warning(
                    f"⚠️ Failed to render {diagram_name} to PNG, using Mermaid code block"
                )
                return (
                    f"> ⚠️ **Nota**: El servicio de renderizado no pudo procesar este diagrama. "
                    f"A continuación se muestra el código Mermaid:\n\n"
                    f"```mermaid\n{mermaid_code}\n```"
                )
        else:
            return (
                f"> ⚠️ **Nota**: No se pudo renderizar la imagen del diagrama. "
                f"A continuación se muestra el código Mermaid:\n\n"
                f"```mermaid\n{mermaid_code}\n```"
            )
    except Exception as exc:
        logger.error(
            f"❌ Error embedding {diagram_name} as PNG: {exc} | Using Mermaid code block as fallback",
            exc_info=True,
        )
        # Fallback a código Mermaid en caso de error con explicación
        return (
            f"> ⚠️ **Nota**: Ocurrió un error al renderizar el diagrama. "
            f"A continuación se muestra el código Mermaid:\n\n"
            f"```mermaid\n{mermaid_code}\n```"
        )


async def _generate_architecture_document(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> str:
    """
    Genera documento de arquitectura con estructura específica:
    1. Contexto del Proyecto
    2. Propuesta Arquitectónica
    3. Diagramas (PNG embebido)
    4. Stack Tecnológico
    5. Consideraciones y Riesgos
    6. Próximos Pasos
    """
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )

    # Extract owner context if available
    owner_deliverables = (
        project_context.get("owner_deliverables", {}) if project_context else {}
    )
    requirements_doc = owner_deliverables.get("requirements_doc", {})

    # Fecha de generación
    generated_date = datetime.utcnow().strftime("%Y-%m-%d")

    lines = [
        f"# Propuesta de Arquitectura - {project_name}",
        "",
        f"**Fecha**: {generated_date}",
        "",
        "---",
        "",
    ]

    # 1. CONTEXTO DEL PROYECTO
    if requirements_doc or owner_deliverables:
        lines.append("## 1. Contexto del Proyecto")
        lines.append("")

        if requirements_doc.get("summary") or owner_deliverables.get("overview"):
            summary = requirements_doc.get("summary") or owner_deliverables.get(
                "overview"
            )
            lines.append(str(summary))
            lines.append("")

        if requirements_doc.get("requirements"):
            lines.append("### Requisitos Clave")
            lines.append("")
            lines.append(str(requirements_doc.get("requirements")))
            lines.append("")

        if requirements_doc.get("constraints") or owner_deliverables.get("constraints"):
            constraints = requirements_doc.get("constraints") or owner_deliverables.get(
                "constraints"
            )
            lines.append("### Restricciones")
            lines.append("")
            lines.append(str(constraints))
            lines.append("")

        lines.append("---")
        lines.append("")

    # 2. PROPUESTA ARQUITECTÓNICA
    # Solo incluir si hay contenido real (no mensajes por defecto)
    if state.architecture_summary and not any(
        phrase in str(state.architecture_summary).lower()
        for phrase in [
            "arquitectura en proceso",
            "se requiere más información",
            "en proceso de definición",
        ]
    ):
        lines.append("## 2. Propuesta Arquitectónica")
        lines.append("")
        lines.append(str(state.architecture_summary))
        lines.append("")
        lines.append("---")
        lines.append("")

    # 3. DIAGRAMAS (solo cuando está completado y hay diagramas generados)
    if state.completed and state.diagrams_generated:
        lines.append("## 3. Diagramas")
        lines.append("")

        if state.diagram_architecture:
            lines.append("### Diagrama de Arquitectura")
            lines.append("")
            embedded = await _embed_diagram_as_png(
                state.diagram_architecture, "Diagrama de Arquitectura"
            )
            lines.append(embedded)
            lines.append("")
            # Agregar descripción contextual
            description = _get_diagram_description("architecture", state)
            lines.append(f"**Descripción**: {description}")
            lines.append("")

        if state.diagram_database:
            lines.append("### Diagrama de Base de Datos")
            lines.append("")
            embedded = await _embed_diagram_as_png(
                state.diagram_database, "Diagrama de Base de Datos"
            )
            lines.append(embedded)
            lines.append("")
            # Agregar descripción contextual
            description = _get_diagram_description("database", state)
            lines.append(f"**Descripción**: {description}")
            lines.append("")

        if state.diagram_sequence:
            lines.append("### Diagrama de Secuencia")
            lines.append("")
            embedded = await _embed_diagram_as_png(
                state.diagram_sequence, "Diagrama de Secuencia"
            )
            lines.append(embedded)
            lines.append("")
            # Agregar descripción contextual
            description = _get_diagram_description("sequence", state)
            lines.append(f"**Descripción**: {description}")
            lines.append("")

        if state.diagram_components:
            lines.append("### Diagrama de Componentes")
            lines.append("")
            embedded = await _embed_diagram_as_png(
                state.diagram_components, "Diagrama de Componentes"
            )
            lines.append(embedded)
            lines.append("")
            # Agregar descripción contextual
            description = _get_diagram_description("components", state)
            lines.append(f"**Descripción**: {description}")
            lines.append("")

        lines.append("---")
        lines.append("")

    # 4. STACK TECNOLÓGICO
    if state.recommended_stack and str(state.recommended_stack).strip() not in ["[]", ""]:
        lines.append("## 4. Stack Tecnológico Recomendado")
        lines.append("")
        lines.append(str(state.recommended_stack))
        lines.append("")
        lines.append("---")
        lines.append("")

    # 5. CONSIDERACIONES Y RIESGOS
    has_valid_content = False
    considerations_lines = ["## 5. Consideraciones y Riesgos", ""]

    if state.risks and str(state.risks).strip() not in ["[]", "", "Pendiente"]:
        considerations_lines.append("### Riesgos Identificados")
        considerations_lines.append("")
        considerations_lines.append(str(state.risks))
        considerations_lines.append("")
        has_valid_content = True

    if state.quality_attributes and str(state.quality_attributes).strip() not in ["[]", "", "Pendiente"]:
        considerations_lines.append("### Atributos de Calidad")
        considerations_lines.append("")
        considerations_lines.append(str(state.quality_attributes))
        considerations_lines.append("")
        has_valid_content = True

    if state.open_questions and str(state.open_questions).strip() not in ["[]", "", "Sin preguntas abiertas", "Se requiere más información técnica del usuario para completar el diseño."]:
        considerations_lines.append("### Preguntas Abiertas")
        considerations_lines.append("")
        considerations_lines.append(str(state.open_questions))
        considerations_lines.append("")
        has_valid_content = True

    if has_valid_content:
        lines.extend(considerations_lines)
        lines.append("---")
        lines.append("")

    # 6. PRÓXIMOS PASOS
    has_next_steps_content = False
    next_steps_lines = ["## 6. Próximos Pasos", ""]

    if state.actions and str(state.actions).strip() not in ["[]", "", "Pendiente"]:
        next_steps_lines.append("### Acciones Recomendadas")
        next_steps_lines.append("")
        next_steps_lines.append(str(state.actions))
        next_steps_lines.append("")
        has_next_steps_content = True

    if state.next_steps and str(state.next_steps).strip() not in ["[]", "", "Pendiente"]:
        next_steps_lines.append("### Siguientes Fases")
        next_steps_lines.append("")
        next_steps_lines.append(str(state.next_steps))
        next_steps_lines.append("")
        has_next_steps_content = True

    if state.integration_plan and str(state.integration_plan).strip() not in ["[]", "", "Pendiente"]:
        next_steps_lines.append("### Plan de Integración")
        next_steps_lines.append("")
        next_steps_lines.append(str(state.integration_plan))
        next_steps_lines.append("")
        has_next_steps_content = True

    if state.deployment_strategy and str(state.deployment_strategy).strip() not in ["[]", "", "Pendiente"]:
        next_steps_lines.append("### Estrategia de Despliegue")
        next_steps_lines.append("")
        next_steps_lines.append(str(state.deployment_strategy))
        next_steps_lines.append("")
        has_next_steps_content = True

    if has_next_steps_content:
        lines.extend(next_steps_lines)
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def _latex_escape(value: str) -> str:
    """Escape LaTeX special characters in free text."""
    if not value:
        return ""
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    escaped = value
    for char, replacement in replacements.items():
        escaped = escaped.replace(char, replacement)
    return escaped


async def _fetch_template_text(agent: str = ARCHITECT_TEMPLATE_AGENT) -> Optional[str]:
    """Fetch the documentation template for the specified agent from storage-service."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{STORAGE_SERVICE_URL}/v1/templates/{agent}")
            response.raise_for_status()
            data = response.json()
            content = data.get("content")
            if content:
                logger.info(
                    "[ArchitectAgent] Loaded %s template (%d chars)",
                    agent,
                    len(content),
                )
                return content
    except Exception as exc:
        logger.warning(
            "[ArchitectAgent] Failed to fetch %s template from storage-service: %s",
            agent,
            exc,
        )
    return None


def _resolve_template_placeholder(
    text: str, state: ConversationState, project_context: Dict[str, Any] | None
) -> str:
    """Resolve inline placeholders within template bullet lines."""
    lower = text.lower()
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    owner_info = (
        project_context.get("owner_deliverables", {}) if project_context else {}
    )
    if "nombre del proyecto" in lower:
        return f"{text} {project_name}"
    if "stakeholders" in lower:
        stakeholders = owner_info.get("stakeholders") or owner_info.get("contacts")
        return f"{text} {stakeholders or 'Pendiente'}"
    if "visión resumida" in lower or "contexto" in lower:
        summary = owner_info.get("overview") or owner_info.get("summary")
        return f"{text} {summary or 'Pendiente'}"
    if "objetivos" in lower:
        goals = owner_info.get("goals")
        if isinstance(goals, list):
            return f"{text} {', '.join(goals)}"
        return f"{text} {goals or 'Pendiente'}"
    if "riesgo" in lower:
        return f"{text} {state.risks or 'Pendiente'}"
    return text


def _template_section_content_lines(
    title: str,
    state: ConversationState,
    project_context: Dict[str, Any] | None,
) -> List[str]:
    """Return latex-ready lines with dynamic data for a given template section."""
    lines: List[str] = []
    lower = title.lower()
    owner_info = (
        project_context.get("owner_deliverables", {}) if project_context else {}
    )

    def add_paragraph(text: Optional[str]) -> None:
        if text:
            lines.append(_latex_escape(str(text)))

    def add_list(items: Optional[List[Any]]) -> None:
        if not items:
            return
        clean_items = [str(item) for item in items if item]
        if not clean_items:
            return
        lines.append(r"\begin{itemize}")
        for item in clean_items:
            lines.append(rf"\item {_latex_escape(item)}")
        lines.append(r"\end{itemize}")

    if "resumen" in lower or "ejecutivo" in lower:
        add_paragraph(
            state.architecture_summary
            or owner_info.get("overview")
            or project_context.get("summary")
            if project_context
            else None
        )
    elif "contexto" in lower:
        add_paragraph(owner_info.get("overview") or owner_info.get("context"))
    elif "objetivos" in lower:
        goals = owner_info.get("goals")
        goals = goals if isinstance(goals, list) else [goals] if goals else None
        add_list(goals)
    elif "requerimientos funcionales" in lower:
        reqs = owner_info.get("functional_requirements") or owner_info.get(
            "requirements"
        )
        reqs = reqs if isinstance(reqs, list) else [reqs] if reqs else None
        add_list(reqs)
    elif "requerimientos no funcionales" in lower or "calidad" in lower:
        add_paragraph(
            state.quality_attributes or owner_info.get("non_functional_requirements")
        )
    elif "vista de solución" in lower or "solución" in lower:
        add_paragraph(state.integration_plan)
        add_paragraph(state.recommended_stack)
    elif "decisiones de arquitectura" in lower:
        decisions = owner_info.get("architecture_decisions")
        decisions = (
            decisions
            if isinstance(decisions, list)
            else [decisions]
            if decisions
            else None
        )
        if decisions:
            add_list(decisions)
        else:
            add_paragraph(state.actions)
    elif "diagramas" in lower:
        pass  # Diagrams appended later
    elif "riesgos" in lower:
        add_paragraph(state.risks or owner_info.get("risks"))
    elif "recomendaciones" in lower or "plan de acción" in lower:
        add_paragraph(state.actions)
        add_paragraph(state.next_steps)
    elif "checklist" in lower:
        checklist = []
        checklist.append(
            "Diagramas obligatorios generados"
            if state.diagrams_generated
            else "Diagramas pendientes"
        )
        checklist.append("Sesión completada" if state.completed else "Sesión en curso")
        if state.deployment_strategy:
            checklist.append("Estrategia de despliegue definida")
        add_list(checklist)
    return lines


def _render_template_to_latex(
    template_text: str,
    state: ConversationState,
    project_context: Dict[str, Any] | None,
) -> List[str]:
    """Convert markdown-like template into LaTeX sections enriched with dynamic data."""
    latex_lines: List[str] = []
    bullet_buffer: List[str] = []

    def flush_bullets() -> None:
        nonlocal bullet_buffer
        if bullet_buffer:
            latex_lines.append(r"\begin{itemize}")
            for bullet in bullet_buffer:
                latex_lines.append(rf"\item {_latex_escape(bullet)}")
            latex_lines.append(r"\end{itemize}")
            bullet_buffer = []

    for raw_line in template_text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            flush_bullets()
            latex_lines.append("")
            continue
        if stripped.startswith("#"):
            flush_bullets()
            title = stripped.lstrip("#").strip()
            if title:
                latex_lines.append(rf"\section{{{_latex_escape(title)}}}")
                latex_lines.extend(
                    _template_section_content_lines(title, state, project_context)
                )
            continue
        if stripped.startswith("- "):
            placeholder_line = _resolve_template_placeholder(
                stripped[2:], state, project_context
            )
            bullet_buffer.append(placeholder_line)
            continue
        flush_bullets()
        latex_lines.append(_latex_escape(stripped))

    flush_bullets()
    return latex_lines


def _render_default_architecture_sections(
    state: ConversationState, project_context: Dict[str, Any] | None
) -> List[str]:
    """Fallback structure when template is unavailable."""
    lines: List[str] = []
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    lines.append(r"\section{Introducción}")
    lines.append(
        _latex_escape(
            f"Este documento resume la arquitectura técnica del proyecto {project_name}, "
            f"incluyendo componentes principales, requisitos y decisiones clave derivadas "
            f"de la conversación con el usuario. Se registraron {state.step} turnos hasta la aprobación final."
        )
    )

    owner_deliverables = (
        project_context.get("owner_deliverables", {}) if project_context else {}
    )
    requirements_doc = (
        owner_deliverables.get("requirements_doc", {}) if owner_deliverables else {}
    )
    if requirements_doc or owner_deliverables:
        lines.append(r"\section{Contexto del Proyecto}")
        summary_text = requirements_doc.get("summary") or owner_deliverables.get(
            "overview"
        )
        if summary_text:
            lines.append(r"\subsection{Visión}")
            lines.append(_latex_escape(summary_text))
        requirements = requirements_doc.get("requirements") or owner_deliverables.get(
            "requirements"
        )
        if requirements:
            lines.append(r"\subsection{Requerimientos Funcionales Declarados}")
            lines.append(_latex_escape(requirements))
        constraints = requirements_doc.get("constraints") or owner_deliverables.get(
            "constraints"
        )
        if constraints:
            lines.append(r"\subsection{Restricciones y Supuestos}")
            lines.append(_latex_escape(constraints))
        stakeholders = requirements_doc.get("stakeholders") or owner_deliverables.get(
            "stakeholders"
        )
        if stakeholders:
            lines.append(r"\subsection{Stakeholders}")
            lines.append(_latex_escape(stakeholders))

    lines.append(r"\section{Arquitectura Propuesta}")
    if state.architecture_summary:
        lines.append(r"\subsection{Resumen Ejecutivo}")
        lines.append(_latex_escape(str(state.architecture_summary)))
    if state.recommended_stack:
        lines.append(r"\subsection{Stack Tecnológico}")
        lines.append(_latex_escape(str(state.recommended_stack)))
    if state.integration_plan:
        lines.append(r"\subsection{Integraciones y Flujo de Datos}")
        lines.append(_latex_escape(str(state.integration_plan)))
    if state.deployment_strategy:
        lines.append(r"\subsection{Estrategia de Despliegue}")
        lines.append(_latex_escape(str(state.deployment_strategy)))
    if state.quality_attributes:
        lines.append(r"\subsection{Requisitos No Funcionales}")
        lines.append(_latex_escape(str(state.quality_attributes)))

    if state.epics:
        lines.append(r"\section{Componentes y Módulos}")
        for epic in state.epics:
            if not isinstance(epic, dict):
                continue
            epic_name = epic.get("name", "Épica")
            lines.append(rf"\subsection{{{_latex_escape(epic_name)}}}")
            if epic.get("description"):
                lines.append(rf"\textit{{{_latex_escape(epic.get('description'))}}}")
            user_stories = epic.get("user_stories", [])
            if user_stories:
                lines.append(r"\paragraph{Historias de Usuario}")
                lines.append(r"\begin{itemize}")
                for story in user_stories:
                    if not isinstance(story, dict):
                        continue
                    story_title = story.get("title") or story.get("name") or "Historia"
                    lines.append(rf"\item \textbf{{{_latex_escape(story_title)}}}")
                    if story.get("description"):
                        lines.append(_latex_escape(story.get("description")))
                    acceptance = story.get("acceptance_criteria") or story.get(
                        "acceptanceCriteria"
                    )
                    if acceptance:
                        lines.append(r"\begin{itemize}")
                        criteria = (
                            acceptance if isinstance(acceptance, list) else [acceptance]
                        )
                        for criterion in criteria:
                            lines.append(rf"\item {_latex_escape(str(criterion))}")
                        lines.append(r"\end{itemize}")
                lines.append(r"\end{itemize}")

    if state.risks or state.open_questions:
        lines.append(r"\section{Riesgos y Consideraciones}")
        if state.risks:
            lines.append(r"\subsection{Riesgos Identificados}")
            lines.append(_latex_escape(str(state.risks)))
        if state.open_questions:
            lines.append(r"\subsection{Preguntas Abiertas}")
            lines.append(_latex_escape(str(state.open_questions)))

    if state.actions or state.next_steps:
        lines.append(r"\section{Plan de Acción}")
        if state.actions:
            lines.append(r"\subsection{Acciones Recomendadas}")
            lines.append(_latex_escape(str(state.actions)))
        if state.next_steps:
            lines.append(r"\subsection{Siguientes Fases}")
            lines.append(_latex_escape(str(state.next_steps)))

    return lines


def _render_conversation_section(state: ConversationState) -> List[str]:
    lines = [r"\section{Registro de Conversación}"]
    if state.conversation:
        lines.append(r"\begin{itemize}")
        for msg in state.conversation:
            role = "Usuario" if msg.role == "user" else "Arquitecto"
            lines.append(rf"\item \textbf{{{role}}}: {_latex_escape(msg.content)}")
        lines.append(r"\end{itemize}")
    else:
        lines.append(r"No se registraron mensajes en la sesión.")
    return lines


def _render_diagram_sections(
    state: ConversationState, diagrams_metadata: Dict[str, Any] | None
) -> List[str]:
    lines = [r"\section{Diagramas}"]
    diagram_map = [
        ("diagram_architecture", "architecture", "Diagrama de Arquitectura"),
        ("diagram_database", "database", "Diagrama de Base de Datos"),
        ("diagram_sequence", "sequence", "Diagrama de Secuencia"),
        ("diagram_components", "components", "Diagrama de Componentes"),
    ]
    diagrams_metadata = diagrams_metadata or {}
    for attr, meta_key, title in diagram_map:
        lines.append(rf"\subsection{{{_latex_escape(title)}}}")
        diagram_code = getattr(state, attr, "")
        metadata = (
            diagrams_metadata.get(meta_key, {})
            if isinstance(diagrams_metadata, dict)
            else {}
        )
        diagram_url = metadata.get("url")
        if diagram_url:
            lines.append(rf"\textbf{{Descarga}}: \url{{{diagram_url}}}")
        if diagram_code:
            lines.append(r"\begin{verbatim}")
            lines.append(diagram_code)
            lines.append(r"\end{verbatim}")
        else:
            lines.append(r"\textit{No se generó código Mermaid para este diagrama.}")
    return lines


async def _upload_architect_latex_artifact(
    project_id: str,
    filename: str,
    latex_document: str,
    state: ConversationState,
    project_name: str,
) -> Optional[Dict[str, Any]]:
    """Upload the LaTeX document to the project's Architect folder via storage-service."""
    if not project_id or not latex_document:
        return None
    payload = {
        "agent": "Architect",
        "filename": filename,
        "content": latex_document,
        "content_type": "application/x-tex",
        "metadata": {
            "session_id": state.session_id,
            "turn": state.step,
            "project_name": project_name,
            "completed": state.completed,
        },
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{STORAGE_SERVICE_URL}/v1/projects/{project_id}/artifacts",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            logger.info(
                "[ArchitectAgent] Uploaded LaTeX artifact to MinIO | session=%s | object=%s",
                state.session_id,
                data.get("object_name"),
            )
            return data
    except Exception as exc:
        logger.error(
            "❌ Failed to upload LaTeX artifact to MinIO | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
    return None


def _build_latex_document_fallback(
    state: ConversationState,
    project_context: Dict[str, Any] | None,
    diagrams_metadata: Dict[str, Any] | None,
    template_text: Optional[str] = None,
) -> str:
    """Build a LaTeX document summarizing the architecture and diagram assets."""
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    latex_lines: List[str] = [
        r"\documentclass{article}",
        r"\usepackage[spanish]{babel}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{hyperref}",
        r"\usepackage{graphicx}",
        r"\usepackage{float}",
        r"\usepackage{verbatim}",
        r"\setlength{\parskip}{0.75em}",
        r"\begin{document}",
        rf"\title{{Documentación Técnica - {_latex_escape(project_name)}}}",
        rf"\date{{{_latex_escape(timestamp)}}}",
        r"\maketitle",
    ]

    if template_text:
        latex_lines.extend(
            _render_template_to_latex(template_text, state, project_context)
        )
    else:
        latex_lines.extend(
            _render_default_architecture_sections(state, project_context)
        )

    latex_lines.extend(_render_conversation_section(state))
    latex_lines.extend(_render_diagram_sections(state, diagrams_metadata))

    latex_lines.append(r"\end{document}")
    return "\n".join(latex_lines)


async def _build_latex_document(
    state: ConversationState,
    project_context: Dict[str, Any] | None,
    diagrams_metadata: Dict[str, Any] | None,
    template_text: Optional[str] = None,
) -> str:
    """Generate LaTeX documentation prioritizing template-based structure."""
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    diagrams_metadata = diagrams_metadata or {}

    def _diagram_listing() -> str:
        lines = []
        mapping = [
            ("diagram_architecture", "architecture", "Diagrama de Arquitectura"),
            ("diagram_database", "database", "Diagrama de Base de Datos"),
            ("diagram_sequence", "sequence", "Diagrama de Secuencia"),
            ("diagram_components", "components", "Diagrama de Componentes"),
        ]
        for attr, meta_key, title in mapping:
            metadata = (
                diagrams_metadata.get(meta_key, {})
                if isinstance(diagrams_metadata, dict)
                else {}
            )
            link = metadata.get("url", "N/A")
            lines.append(f"- {title}: {link}")
        return "\n".join(lines)

    context_sections = [
        f"Resumen arquitectónico: {state.architecture_summary or 'Pendiente'}",
        f"Stack recomendado: {state.recommended_stack or 'Pendiente'}",
        f"Estrategia de despliegue: {state.deployment_strategy or 'Pendiente'}",
        f"Requisitos no funcionales: {state.quality_attributes or 'Pendiente'}",
        f"Riesgos: {state.risks or 'N/A'}",
        f"Acciones y próximos pasos: {state.actions or 'N/A'} | {state.next_steps or 'N/A'}",
    ]
    convo_summary = "\n".join(
        f"- {msg.role}: {msg.content}" for msg in state.conversation[-8:]
    )
    diagrams_list = _diagram_listing()

    prompt = f"""
Proyecto: {project_name}

Contexto técnico:
{os.linesep.join(context_sections)}

Fragmentos recientes de conversación:
{convo_summary}

Diagramas (urls):
{diagrams_list}

Objetivo: Redacta una documentación técnica EXHAUSTIVA en LaTeX (\\documentclass{{article}}) lista para entregar a un equipo de desarrollo. Sé explícito y narrativo: explica el porqué de las decisiones, detalla flujos, considera riesgos y calidad operativa. No resumas; desarrolla cada sección con ejemplos y argumentos, sin límite de longitud.

Instrucciones mínimas:
- Introducción clara al problema y al contexto operativo (volúmenes, criticidad, SLA).
- Requerimientos funcionales y no funcionales con implicancias técnicas.
- Arquitectura propuesta: componentes, responsabilidades, límites, integraciones, patrones de comunicación y fallos.
- Seguridad, observabilidad, rendimiento y escalabilidad con medidas concretas.
- Plan de migración/evolución y estrategia de despliegue.
- Referencias a los diagramas disponibles (solo listar enlaces, sin incrustar).

El documento debe estar en español y usar encabezados estándar (\\section, \\subsection). Genera todo el código LaTeX (desde \\documentclass hasta \\end{{document}}) sin comentarios adicionales.
"""

    messages = [
        {
            "role": "system",
            "content": (
                "Eres un arquitecto senior que crea documentación formal en LaTeX. "
                "Debes producir texto claro, estructurado y profesional."
            ),
        },
        {"role": "user", "content": prompt},
    ]

    if not template_text:
        try:
            latex_doc = await call_llm_chat(
                messages,
                model=SUMMARY_MODEL,
                temperature=0.3,
                max_tokens=8000,
            )
            if latex_doc and "\\documentclass" in latex_doc:
                return latex_doc
        except Exception as exc:
            logger.error(
                "❌ LLM LaTeX generation failed, using fallback | session=%s | error=%s",
                state.session_id,
                exc,
                exc_info=True,
            )
    return _build_latex_document_fallback(
        state, project_context, diagrams_metadata, template_text=template_text
    )


async def _create_confluence_page(
    space_key: str,
    title: str,
    content: str,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a Confluence page via MCP Hub.
    
    Args:
        space_key: Confluence space key
        title: Page title
        content: Page content in markdown
        project_id: Project ID for vault credential resolution
        user_id: User ID for vault credential resolution

    Returns:
        {
            "page_id": "123456",
            "page_url": "https://...",
            "title": "..."
        }
    """
    try:
        logger.info(f"📄 Creating Confluence page: '{title}' in space '{space_key}'")

        # Build arguments with vault credential resolution
        arguments = {
            "space_key": space_key,
            "title": title,
            "content": content,
            "content_format": "markdown",
        }
        
        # Add project_id and user_id for vault credential resolution
        if project_id:
            arguments["project_id"] = project_id
        if user_id:
            arguments["user_id"] = user_id

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_HUB_URL}/mcp/tools/call",
                json={
                    "name": "create_confluence_page",
                    "arguments": arguments,
                },
            )

            response.raise_for_status()
            result = response.json()
            
            # Log the full response for debugging
            logger.info(f"🔍 MCP Hub response: {result}")

            if not result.get("success"):
                error = result.get("error", "Unknown error")
                raise RuntimeError(f"Confluence creation failed: {error}")

            page_data = result.get("result", {})
            logger.info(f"🔍 page_data: {page_data}")
            
            # El MCP Hub retorna 'id' y 'url', no 'page_id' y 'page_url'
            page_id = page_data.get("id", "")
            page_url = page_data.get("url", "")

            logger.info(f"✅ Confluence page created successfully: {page_url}")

            return {
                "page_id": page_id,
                "page_url": page_url,
                "title": page_data.get("title", title),
            }

    except httpx.HTTPStatusError as e:
        logger.error(
            f"❌ HTTP {e.response.status_code} error creating Confluence page: {e}"
        )
        raise RuntimeError(f"HTTP {e.response.status_code}: {e}")
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error creating Confluence page: {e}")
        raise RuntimeError(f"Network error: {e}")
    except Exception as e:
        logger.error(
            f"❌ Unexpected error creating Confluence page: {e}", exc_info=True
        )
        raise RuntimeError(f"Unexpected error: {e}")


async def _persist_architecture_to_confluence(
    state: ConversationState,
    project_context: Dict[str, Any] | None,
) -> Dict[str, Any]:
    """
    Persist architecture document to Confluence. Qdrant/PostgreSQL persistence is handled
    centrally by the orchestrator pipeline.

    OPTIMIZACIÓN: Solo crea documento en Confluence cuando state.completed = True
    para evitar múltiples documentos y reducir demoras.

    Returns:
        Dict with persistence metadata (page_id, page_url, qdrant_points, etc.)
    """
    project_id = _extract_project_id(project_context, state.session_id)
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )
    space_key = project_context.get("space_key") if project_context else None

    # OPTIMIZACIÓN: Solo generar LaTeX cuando se completa (no en cada turno)
    template_text = (
        await _fetch_template_text(ARCHITECT_TEMPLATE_AGENT)
        if state.completed
        else None
    )
    latex_document: str | None = None
    latex_file_path: str | None = None
    latex_artifact: Dict[str, Any] | None = None

    if state.completed:
        # 1. Generate LaTeX document (only when completed)
        if template_text:
            try:
                diagrams_metadata = getattr(state, "diagrams_metadata", {}) or {}
                latex_document = await _build_latex_document(
                    state,
                    project_context or {},
                    diagrams_metadata,
                    template_text=template_text,
                )
            except Exception as latex_build_exc:
                logger.error(
                    "❌ Failed to build LaTeX document | session=%s | error=%s",
                    state.session_id,
                    latex_build_exc,
                    exc_info=True,
                )
                latex_document = None

        if latex_document:
            try:
                export_dir = Path(LATEX_EXPORT_DIR)
                export_dir.mkdir(parents=True, exist_ok=True)
                safe_project = (
                    re.sub(r"[^a-zA-Z0-9_-]+", "_", project_name.lower()) or "proyecto"
                )
                filename = f"{safe_project}_{state.session_id}_v{state.step}.tex"
                latex_path = export_dir / filename
                latex_path.write_text(latex_document, encoding="utf-8")
                latex_file_path = str(latex_path)
                logger.info(
                    "💾 Saved LaTeX document locally | session=%s | path=%s",
                    state.session_id,
                    latex_file_path,
                )
                latex_artifact = await _upload_architect_latex_artifact(
                    project_id=project_id,
                    filename=filename,
                    latex_document=latex_document,
                    state=state,
                    project_name=project_name,
                )
            except Exception as file_exc:
                logger.error(
                    "❌ Failed to write LaTeX document locally | session=%s | error=%s",
                    state.session_id,
                    file_exc,
                    exc_info=True,
                )

    # 2. Upload to Confluence ONLY when completed (optimización crítica)
    confluence_data = None
    if space_key and state.completed:
        try:
            # Generate single unified document with all architecture details (async para embebido de PNG)
            markdown_content = await _generate_architecture_document(
                state, project_context
            )

            # Single document title (no versioning, no LaTeX page)
            title = f"Arquitectura - {project_name}"

            # Extract user_id from project_context if available
            user_id = project_context.get("user_id") if project_context else None
            
            confluence_data = await _create_confluence_page(
                space_key=space_key,
                title=title,
                content=markdown_content,
                project_id=project_id,
                user_id=user_id,
            )

            logger.info(
                "[ArchitectAgent] ✅ Uploaded unified architecture document to Confluence | session=%s | page_id=%s | page_url=%s",
                state.session_id,
                confluence_data.get("page_id"),
                confluence_data.get("page_url"),
            )
        except Exception as exc:
            logger.error(
                "❌ Failed to upload to Confluence | session=%s | turn=%s | error=%s",
                state.session_id,
                state.step,
                exc,
                exc_info=True,
            )
            # Don't raise - continue with Qdrant indexing
    elif space_key and not state.completed:
        # Log but don't create document during conversation (optimización)
        logger.debug(
            "[ArchitectAgent] Skipping Confluence upload (not completed yet) | session=%s | turn=%s",
            state.session_id,
            state.step,
        )
    else:
        logger.warning(
            "⚠️ No space_key provided, skipping Confluence upload | session=%s",
            state.session_id,
        )

    # 3. Delegated persistence
    collection_name = f"project-{project_id}"
    qdrant_points: List[str] = []
    logger.info(
        "[ArchitectAgent] Skipping direct Qdrant/PostgreSQL persistence (delegated to orchestrator) | session=%s | project=%s",
        state.session_id,
        project_id,
    )

    return {
        "project_id": project_id,
        "confluence_page": confluence_data,
        "latex_file": latex_file_path,
        "latex_artifact": latex_artifact,
        "qdrant_collection": collection_name,
        "qdrant_points": qdrant_points,
        "turn": state.step,
    }


async def _architect_reply(
    state: ConversationState,
    user_message: str,
    project_context: Dict[str, Any] | None,
) -> ConversationResponse:
    """Main conversational workflow."""

    _append_message(state, "user", user_message)
    state.step += 1

    messages: List[str] = []
    handoff_ready = False
    deliverables: Dict[str, Any] | None = None
    next_agent: Optional[str] = None

    if state.completed:
        logger.info(
            "[ArchitectAgent] Message received after completion | session=%s",
            state.session_id,
        )
        reply = (
            "Ya preparé la propuesta técnica y se la he compartido al Developer. "
            "Si deseas agregar ajustes o aclaraciones, dime y actualizo el documento."
        )
        _append_message(state, "assistant", reply)
        messages.append(reply)
    else:
        try:
            intent_result = await _detect_architect_intent(
                state, user_message, project_context or {}
            )
            intent = intent_result.get("intent", _DEFAULT_INTENT)
            logger.info(
                "[ArchitectAgent] Executing intent branch | session=%s | intent=%s | step=%s",
                state.session_id,
                intent,
                state.step,
            )

            # Flujo 0: Usuario expresa frustración - preguntar si quiere generar diagramas
            if intent == "express_frustration" and not state.diagrams_generated:
                logger.info(
                    "[ArchitectAgent] User expressed frustration, asking if they want to generate diagrams | session=%s",
                    state.session_id,
                )
                reply = (
                    "**Entendido.**\n\n"
                    "Tienes razón, he hecho muchas preguntas. "
                    "Con la información que ya tengo puedo generar los diagramas iniciales. "
                    "Luego podremos refinarlos si es necesario.\n\n"
                    "¿Quieres que genere los diagramas ahora?"
                )
                _append_message(state, "assistant", reply)
                messages.append(reply)
                # Marcar que estamos esperando confirmación para generar
                state.pending_confirmation = True

            # Flujo 1: Usuario confirma que quiere generar diagramas
            elif intent == "generate_diagrams":
                logger.info(
                    "🔥🔥🔥 [ArchitectAgent] INTENT DETECTED: generate_diagrams | session=%s | diagrams_already_generated=%s",
                    state.session_id,
                    state.diagrams_generated,
                )
                
                if state.diagrams_generated:
                    logger.info(
                        "[ArchitectAgent] Diagrams already available, reminding user | session=%s",
                        state.session_id,
                    )
                    state.pending_confirmation = True
                    assistant_message = (
                        "Ya generé los diagramas de arquitectura. Revisa el panel izquierdo y dime "
                        "si están correctos o si necesitas ajustes antes de pasar con el Developer."
                    )
                    _append_message(state, "assistant", assistant_message)
                    messages.append(assistant_message)
                else:
                    logger.info(
                        "[ArchitectAgent] User confirmed diagram generation | session=%s",
                        state.session_id,
                    )

                # Marcar que estamos generando diagramas (para que el orchestrator emita el evento de spinner)
                # IMPORTANTE: Mantener este flag en True durante toda la generación
                # El orchestrator lo detectará y emitirá el evento de status "generating"
                # NO agregar mensaje inicial al chat - solo activar el spinner
                state.is_generating_diagrams = True
                logger.info(
                    "🔄 [ArchitectAgent] Setting is_generating_diagrams=True | session=%s | flag_set=True",
                    state.session_id,
                )

                try:
                    # Generar resumen estructurado primero
                    structured = await _summarize_conversation(
                        state, project_context or {}
                    )
                    state.architecture_summary = _format_section(
                        structured.get("summary")
                    )
                    state.recommended_stack = _format_section(
                        structured.get("recommended_stack")
                    )
                    state.quality_attributes = _format_section(
                        structured.get("quality_attributes")
                    )
                    state.integration_plan = _format_section(
                        structured.get("integration_plan")
                    )
                    state.deployment_strategy = _format_section(
                        structured.get("deployment_strategy")
                    )
                    state.risks = _format_section(structured.get("risks"))
                    state.actions = _format_section(structured.get("actions"))
                    state.next_steps = _format_section(structured.get("next_steps"))
                    state.open_questions = _format_section(
                        structured.get("open_questions")
                    )
                    state.architecture_document = structured.get("document")
                except Exception as summary_exc:
                    logger.error(
                        "❌ Failed to generate structured summary, continuing with diagrams | session=%s | error=%s",
                        state.session_id,
                        summary_exc,
                    )
                    # Continuar sin el resumen estructurado si falla
                    state.architecture_summary = (
                        "Resumen de arquitectura basado en la conversación"
                    )

                try:
                    # 🔥 Emitir evento al frontend JUSTO ANTES de generar los diagramas
                    await _emit_intent_event(state.session_id, "generate_diagrams")
                    
                    # Generar los 4 diagramas obligatorios y almacenarlos en MinIO
                    diagrams_result = await _generate_required_diagrams(
                        state, project_context
                    )
                    # Solo asignar diagramas que se generaron exitosamente (no vacíos)
                    state.diagram_architecture = diagrams_result.get("diagram_architecture", "")
                    state.diagram_database = diagrams_result.get("diagram_database", "")
                    state.diagram_sequence = diagrams_result.get("diagram_sequence", "")
                    state.diagram_components = diagrams_result.get("diagram_components", "")
                    
                    # Contar cuántos diagramas se generaron exitosamente
                    successful_diagrams = sum([
                        bool(state.diagram_architecture),
                        bool(state.diagram_database),
                        bool(state.diagram_sequence),
                        bool(state.diagram_components),
                    ])
                    
                    # Marcar como generados si al menos 1 diagrama se generó correctamente
                    if successful_diagrams > 0:
                        state.diagrams_generated = True
                        state.pending_confirmation = True
                        logger.info(
                            f"✅ Generated {successful_diagrams}/4 diagrams successfully | session={state.session_id}"
                        )
                    else:
                        # Si ningún diagrama se generó, no marcar como generados
                        state.diagrams_generated = False
                        state.pending_confirmation = False
                        logger.error(
                            f"❌ No diagrams were generated successfully | session={state.session_id}"
                        )
                    # NO poner is_generating_diagrams en False aquí
                    # El orchestrator detectará que se completaron por diagrams_generated=True
                    # y el mensaje inicial con "🔄" seguirá presente para la detección
                    # El flag se mantendrá en True hasta que se procese la respuesta

                    # Guardar metadata de almacenamiento para retornar al frontend
                    diagrams_metadata = diagrams_result.get("metadata", {})
                    state.diagrams_metadata = diagrams_metadata

                    # Mensaje indicando que se generaron los diagramas
                    if successful_diagrams == 4:
                        assistant_message = (
                            "✅ **Diagramas generados exitosamente**\n\n"
                            "He generado los 4 diagramas obligatorios de la arquitectura:\n\n"
                            "1. **Diagrama de Arquitectura** - Vista general del sistema\n"
                            "2. **Diagrama de Base de Datos** - Modelo de datos y relaciones\n"
                            "3. **Diagrama de Secuencia** - Flujo de procesos clave\n"
                            "4. **Diagrama de Componentes** - Estructura de módulos y servicios\n\n"
                            "Los diagramas están disponibles en el panel izquierdo. "
                            "Por favor, revísalos y confirma si están correctos o si necesitas algún ajuste.\n\n"
                            "¿Los diagramas están correctos o quieres que refine algo?"
                        )
                    elif successful_diagrams > 0:
                        # Listar cuáles se generaron
                        generated_list = []
                        if state.diagram_architecture:
                            generated_list.append("**Diagrama de Arquitectura** ✅")
                        if state.diagram_database:
                            generated_list.append("**Diagrama de Base de Datos** ✅")
                        if state.diagram_sequence:
                            generated_list.append("**Diagrama de Secuencia** ✅")
                        if state.diagram_components:
                            generated_list.append("**Diagrama de Componentes** ✅")
                        
                        assistant_message = (
                            f"⚠️ **Diagramas generados parcialmente** ({successful_diagrams}/4)\n\n"
                            "He generado los siguientes diagramas:\n\n"
                            + "\n".join(f"{i+1}. {diag}" for i, diag in enumerate(generated_list))
                            + "\n\nAlgunos diagramas no pudieron generarse con sintaxis válida. "
                            "Los diagramas disponibles están en el panel izquierdo.\n\n"
                            "¿Quieres que intente regenerar los que faltaron o continuamos con los que tenemos?"
                        )
                    else:
                        assistant_message = (
                            "❌ **Error al generar diagramas**\n\n"
                            "Lamentablemente no pude generar ningún diagrama con sintaxis válida. "
                            "Esto puede deberse a información insuficiente sobre el proyecto.\n\n"
                            "¿Podrías proporcionar más detalles técnicos sobre la arquitectura que deseas? "
                            "Por ejemplo: componentes principales, tecnologías, flujos de datos, etc."
                        )
                except Exception as diagrams_exc:
                    logger.error(
                        "❌ Failed to generate diagrams | session=%s | error=%s",
                        state.session_id,
                        diagrams_exc,
                    )
                    # Mensaje de error amigable
                    assistant_message = (
                        "Lo siento, tuve un problema al generar los diagramas. "
                        "Por favor, intenta nuevamente o proporciona más detalles sobre tu proyecto para que pueda generar los diagramas correctamente."
                    )
                    state.diagrams_generated = False
                    state.pending_confirmation = False
                    # CRÍTICO: Resetear el flag para detener el spinner en el frontend
                    state.is_generating_diagrams = False

                _append_message(state, "assistant", assistant_message)
                messages.append(assistant_message)

                # CRÍTICO: Construir deliverables con los diagramas generados para que el orchestrator los envíe al frontend
                # Esto permite que los diagramas se muestren automáticamente en el frontend
                if state.diagrams_generated:
                    deliverables = _build_deliverables(state, state.diagrams_metadata)
                    logger.info(
                        "📊 Deliverables built with diagrams | session=%s | diagrams_generated=%s",
                        state.session_id,
                        state.diagrams_generated,
                    )
                    # 🔥 CRÍTICO: NO resetear is_generating_diagrams aquí
                    # El orchestrator NECESITA verlo en True para activar el spinner en el frontend
                    # El orchestrator lo pondrá en False cuando se complete la transición
                    # state.is_generating_diagrams = False  # ❌ COMENTADO - Mantener en True para spinner

            # Flujo 2: Usuario confirma que los diagramas están correctos (proceder a Confluence y handoff)
            elif intent == "confirm_final" and state.diagrams_generated:
                logger.info(
                    "[ArchitectAgent] User confirmed final architecture | session=%s",
                    state.session_id,
                )

                state.completed = True
                state.pending_confirmation = False
                state.is_generating_diagrams = False
                handoff_ready = True
                deliverables = _build_deliverables(state, state.diagrams_metadata)
                next_agent = "developer"

                assistant_message = (
                    "Perfecto, la arquitectura está confirmada. "
                    "Procederé a guardar la documentación en Confluence y compartirla con el Developer para que continúe con la implementación."
                )
                _append_message(state, "assistant", assistant_message)
                messages.append(assistant_message)

            # Flujo 3: Usuario quiere refinar los diagramas
            elif intent == "request_refinement" and state.diagrams_generated:
                logger.info(
                    "[ArchitectAgent] User requested refinement | session=%s | feedback=%s",
                    state.session_id,
                    user_message[:100],  # Log primeros 100 caracteres del feedback
                )

                # Regenerar diagramas con el feedback del usuario
                # NOTA: _generate_required_diagrams incluye validación automática con reintentos
                logger.info(
                    "[ArchitectAgent] 🔄 Regenerating diagrams with user feedback | session=%s",
                    state.session_id,
                )
                
                # 🔥 Emitir evento al frontend JUSTO ANTES de regenerar los diagramas
                await _emit_intent_event(state.session_id, "generate_diagrams")
                
                diagrams_result = await _generate_required_diagrams(
                    state, project_context
                )
                state.diagram_architecture = diagrams_result.get(
                    "diagram_architecture", ""
                )
                state.diagram_database = diagrams_result.get("diagram_database", "")
                state.diagram_sequence = diagrams_result.get("diagram_sequence", "")
                state.diagram_components = diagrams_result.get("diagram_components", "")
                # Actualizar metadata de almacenamiento
                diagrams_metadata = diagrams_result.get("metadata", {})
                state.diagrams_metadata = diagrams_metadata

                assistant_message = (
                    "He refinado los diagramas según tus indicaciones. "
                    "Los diagramas actualizados están disponibles en el panel izquierdo. "
                    "¿Están correctos ahora o necesitas más ajustes?"
                )
                _append_message(state, "assistant", assistant_message)
                messages.append(assistant_message)

                # CRÍTICO: Construir deliverables con los diagramas refinados
                if state.diagrams_generated:
                    deliverables = _build_deliverables(state, state.diagrams_metadata)
                    logger.info(
                        "📊 Deliverables built with refined diagrams | session=%s",
                        state.session_id,
                    )
                    state.is_generating_diagrams = False

            # Flujo 4: Usuario solicita finalizar directamente (compatibilidad con flujo anterior)
            elif intent in {"force_completion", "confirm_final"}:
                logger.info(
                    "[ArchitectAgent] User requested completion | session=%s",
                    state.session_id,
                )

                if not state.diagrams_generated:
                    logger.info(
                        "[ArchitectAgent] No diagrams yet, generating before completion | session=%s",
                        state.session_id,
                    )
                    state.is_generating_diagrams = True
                    try:
                        structured = await _summarize_conversation(
                            state, project_context or {}
                        )
                        state.architecture_summary = _format_section(
                            structured.get("summary")
                        )
                        state.recommended_stack = _format_section(
                            structured.get("recommended_stack")
                        )
                        state.quality_attributes = _format_section(
                            structured.get("quality_attributes")
                        )
                        state.integration_plan = _format_section(
                            structured.get("integration_plan")
                        )
                        state.deployment_strategy = _format_section(
                            structured.get("deployment_strategy")
                        )
                        state.risks = _format_section(structured.get("risks"))
                        state.actions = _format_section(structured.get("actions"))
                        state.next_steps = _format_section(structured.get("next_steps"))
                        state.open_questions = _format_section(
                            structured.get("open_questions")
                        )
                        state.architecture_document = structured.get("document")
                    except Exception as summary_error:
                        logger.error(
                            "[ArchitectAgent] Failed to summarize before forced completion | session=%s | error=%s",
                            state.session_id,
                            summary_error,
                            exc_info=True,
                        )

                    try:
                        # 🔥 Emitir evento al frontend JUSTO ANTES de generar los diagramas (forced completion)
                        await _emit_intent_event(state.session_id, "generate_diagrams")
                        
                        diagrams_result = await _generate_required_diagrams(
                            state, project_context
                        )
                        state.diagram_architecture = diagrams_result.get(
                            "diagram_architecture", ""
                        )
                        state.diagram_database = diagrams_result.get(
                            "diagram_database", ""
                        )
                        state.diagram_sequence = diagrams_result.get(
                            "diagram_sequence", ""
                        )
                        state.diagram_components = diagrams_result.get(
                            "diagram_components", ""
                        )
                        state.diagrams_generated = True
                        diagrams_metadata = diagrams_result.get("metadata", {})
                        state.diagrams_metadata = diagrams_metadata
                        deliverables = _build_deliverables(
                            state, state.diagrams_metadata
                        )
                        logger.info(
                            "📊 Deliverables built after forced generation | session=%s",
                            state.session_id,
                        )
                        assistant_message = (
                            "✅ **Diagramas generados exitosamente**\n\n"
                            "He generado los 4 diagramas obligatorios de la arquitectura:\n\n"
                            "1. **Diagrama de Arquitectura** - Vista general del sistema\n"
                            "2. **Diagrama de Base de Datos** - Modelo de datos y relaciones\n"
                            "3. **Diagrama de Secuencia** - Flujo de procesos clave\n"
                            "4. **Diagrama de Componentes** - Estructura de módulos y servicios\n\n"
                            "Los diagramas están disponibles en el panel izquierdo. "
                            "Por favor, revísalos y confirma si están correctos o si necesitas algún ajuste.\n\n"
                            "¿Los diagramas están correctos o quieres que refine algo?"
                        )
                        state.pending_confirmation = True
                        _append_message(state, "assistant", assistant_message)
                        messages.append(assistant_message)
                    except Exception as diagrams_exc:
                        logger.error(
                            "[ArchitectAgent] Failed to generate diagrams before completion | session=%s | error=%s",
                            state.session_id,
                            diagrams_exc,
                            exc_info=True,
                        )
                        state.diagrams_generated = False
                        state.pending_confirmation = False
                        assistant_message = (
                            "No pude generar los diagramas automáticamente. "
                            "¿Podrías proporcionar más detalles o intentamos nuevamente?"
                        )
                        _append_message(state, "assistant", assistant_message)
                        messages.append(assistant_message)
                    finally:
                        state.is_generating_diagrams = False
                else:
                    state.completed = True
                    state.pending_confirmation = False
                    state.is_generating_diagrams = False
                    handoff_ready = True
                    deliverables = _build_deliverables(state, state.diagrams_metadata)
                    next_agent = "developer"

                    summary_lines = [
                        "Perfecto, consolidé la propuesta técnica para el Developer:",
                    ]
                    if state.architecture_summary:
                        summary_lines.append(f"• Resumen: {state.architecture_summary}")
                    if state.recommended_stack:
                        summary_lines.append("• Stack sugerido:")
                        summary_lines.append(state.recommended_stack)
                    if state.integration_plan:
                        summary_lines.append("• Integraciones clave:")
                        summary_lines.append(state.integration_plan)
                    if state.risks:
                        summary_lines.append("• Riesgos o supuestos:")
                        summary_lines.append(state.risks)
                    if state.next_steps:
                        summary_lines.append("• Próximos pasos técnicos:")
                        summary_lines.append(state.next_steps)

                    assistant_message = "\n".join(summary_lines).strip()
                    _append_message(state, "assistant", assistant_message)
                    messages.append(assistant_message)

            # Flujo 5: Usuario hace una pregunta (explicaciones, consultas sobre arquitectura)
            elif intent == "ask_question":
                logger.info(
                    "[ArchitectAgent] User asked a question, providing explanation | session=%s | question_preview=%s",
                    state.session_id,
                    user_message[:100].replace("\n", " "),
                )
                # Generar respuesta a la pregunta del usuario
                # Usar un límite de caracteres más alto para explicaciones (600-800 chars)
                assistant_message = await _generate_architect_answer(
                    state, project_context or {}
                )

                if not assistant_message:
                    assistant_message = (
                        "Necesito más contexto para responder tu pregunta. "
                        "¿Podrías proporcionar más detalles?"
                    )

                _append_message(state, "assistant", assistant_message)
                messages.append(assistant_message)

            # Flujo por defecto: Continue (captura de alcance)
            else:
                logger.info(
                    "[ArchitectAgent] Generating follow-up question | session=%s",
                    state.session_id,
                )
                assistant_message = await _generate_architect_followup(
                    state, project_context or {}
                )

                if not assistant_message:
                    assistant_message = (
                        "Necesito más detalles técnicos para continuar. "
                        "¿Podrías contarme sobre las restricciones o preferencias tecnológicas principales?"
                    )

                _append_message(state, "assistant", assistant_message)
                messages.append(assistant_message)
        except Exception as exc:
            logger.error(
                "❌ Error processing architect conversation turn | session=%s | %s",
                state.session_id,
                exc,
                exc_info=True,
            )
            error_message = "Tuve un inconveniente preparando la respuesta. ¿Podrías repetir o aclarar tu última indicación?"
            _append_message(state, "assistant", error_message)
            messages.append(error_message)

    # Persist architecture to Confluence + Qdrant after each turn
    persistence_metadata: Dict[str, Any] = {}
    try:
        persistence_metadata = await _persist_architecture_to_confluence(
            state, project_context
        )

        confluence_page = persistence_metadata.get("confluence_page")
        if confluence_page:
            logger.info(
                "[ArchitectAgent] Persisted architecture to Confluence | session=%s | turn=%s | page_url=%s",
                state.session_id,
                state.step,
                confluence_page.get("page_url"),
            )

            # Si el usuario finalizó, agregar info de Confluence al mensaje
            if handoff_ready and messages:
                confluence_url = confluence_page.get("page_url", "")
                confluence_title = confluence_page.get("title", "")

                # Agregar información de Confluence al mensaje final (formato clickeable)
                additional_lines = [
                    "",
                    "---",
                    "",
                    "📋 **Documentación de Arquitectura generada:**",
                    "",
                    "• **Confluence**: Documento de arquitectura creado",
                    f"  - Título: {confluence_title}",
                ]
                
                # Agregar link clickeable en formato Markdown si está disponible
                if confluence_url:
                    additional_lines.append(f"  - [Ver documento en Confluence]({confluence_url})")
                else:
                    logger.warning(
                        "[ArchitectAgent] Confluence created but no URL in response | session=%s",
                        state.session_id,
                    )
                
                additional_lines.append("")

                # Actualizar el mensaje final
                messages[0] = (
                    messages[0]
                    + "\n"
                    + "\n".join(additional_lines)
                    + "\nCompartiré esto con el Developer para que continúe con la generación de entregables."
                )
                
                # CRÍTICO: Reconstruir deliverables incluyendo los datos de Confluence
                # Esto asegura que el orchestrator reciba el link para compartir con Developer/Frontend
                deliverables = _build_deliverables(
                    state, 
                    state.diagrams_metadata,
                    confluence_page
                )
                logger.info(
                    "[ArchitectAgent] Deliverables updated with Confluence data | session=%s | page_url=%s",
                    state.session_id,
                    confluence_url,
                )

        else:
            logger.info(
                "[ArchitectAgent] Indexed in Qdrant only (no Confluence space_key) | session=%s | turn=%s",
                state.session_id,
                state.step,
            )
    except Exception as persist_exc:
        logger.error(
            "❌ Failed to persist architecture | session=%s | turn=%s | error=%s",
            state.session_id,
            state.step,
            persist_exc,
            exc_info=True,
        )
        # Don't fail the response if persistence fails - conversation continues

    state_dict = state.model_dump(mode="json")
    state_dict.pop("conversation", None)

    # Add persistence metadata to state
    if persistence_metadata:
        state_dict["last_snapshot"] = persistence_metadata

    # CRÍTICO: Incluir flags de estado para el frontend
    state_dict["is_generating_diagrams"] = state.is_generating_diagrams
    state_dict["diagrams_generated"] = state.diagrams_generated
    state_dict["pending_confirmation"] = state.pending_confirmation

    logger.info(
        "📤 [ArchitectAgent] Returning response with state flags | session=%s | is_generating_diagrams=%s | diagrams_generated=%s | pending_confirmation=%s",
        state.session_id,
        state.is_generating_diagrams,
        state.diagrams_generated,
        state.pending_confirmation,
    )

    # CRÍTICO: Si se generaron diagramas pero no se construyeron deliverables, construirlos ahora
    # Esto asegura que los diagramas siempre se envíen al orchestrator y luego al frontend
    if state.diagrams_generated and not deliverables:
        deliverables = _build_deliverables(state, state.diagrams_metadata)
        logger.info(
            "📊 Deliverables built at response time (diagrams were generated) | session=%s",
            state.session_id,
        )

    return ConversationResponse(
        session_id=state.session_id,
        messages=messages,
        handoff_ready=handoff_ready,
        deliverables=deliverables,
        state=state_dict,
        next_agent=next_agent,
    )


@app.get("/healthz")
async def healthcheck() -> dict[str, str]:
    return {"status": "ok", "model": settings.chat.model}


@app.get("/health")
async def legacy_healthcheck() -> dict[str, str]:
    return await healthcheck()


@app.post("/v1/conversation", response_model=ConversationResponse)
async def converse(
    request: ConversationRequest,
    current_user: Optional[User] = Depends(get_user_from_headers)
    if AUTH_ENABLED
    else None,
) -> ConversationResponse:
    """
    Handle message exchange with the user via the orchestrator.

    Fase 7: Session validation added - verifies session belongs to authenticated user.
    """
    # Validate session ownership (Fase 7)
    if AUTH_ENABLED and session_manager and current_user:
        try:
            user_session = session_manager.get_session(request.session_id)
            if not user_session:
                raise HTTPException(
                    status_code=404, detail=f"Session {request.session_id} not found"
                )
            if user_session.user_id != current_user.user_id:
                raise HTTPException(
                    status_code=403, detail="Session does not belong to current user"
                )
            logger.info(
                "[ArchitectAgent] Session validated | session=%s | user=%s",
                request.session_id,
                current_user.user_id,
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(
                "[ArchitectAgent] Session validation error: %s | continuing...", str(e)
            )

    state = _state_for(request.session_id)
    logger.info(
        "[ArchitectAgent] Incoming message | session=%s | step=%s",
        request.session_id,
        state.step,
    )

    project_context = request.project_context or {}
    retrieved_context = project_context.get("retrieved_context", [])

    # 🔍 LOGGING CRÍTICO: Verificar contenido del project_context recibido
    logger.info(
        "[ArchitectAgent] 📥 Received project_context | session=%s | project_context_keys=%s | retrieved_context_count=%d",
        request.session_id,
        list(project_context.keys()),
        len(retrieved_context) if isinstance(retrieved_context, list) else 0,
    )

    # 🔍 Log detallado de owner_deliverables para debugging
    owner_deliverables = project_context.get("owner_deliverables", {})
    if owner_deliverables:
        logger.info(
            "[ArchitectAgent] 📦 Owner deliverables content | session=%s | owner_deliverables_keys=%s | has_requirements_doc=%s",
            request.session_id,
            list(owner_deliverables.keys()),
            bool(owner_deliverables.get("requirements_doc")),
        )
        if owner_deliverables.get("requirements_doc"):
            req_doc = owner_deliverables.get("requirements_doc", {})
            logger.info(
                "[ArchitectAgent] 📋 Requirements doc | session=%s | req_doc_keys=%s | has_summary=%s | has_requirements=%s | has_constraints=%s",
                request.session_id,
                list(req_doc.keys()) if isinstance(req_doc, dict) else "not_dict",
                bool(req_doc.get("summary")),
                bool(req_doc.get("requirements")),
                bool(req_doc.get("constraints")),
            )
    else:
        logger.warning(
            "[ArchitectAgent] ⚠️ NO owner_deliverables in project_context | session=%s | This may cause 'no context' errors",
            request.session_id,
        )

    if (
        retrieved_context
        and isinstance(retrieved_context, list)
        and len(retrieved_context) > 0
    ):
        logger.info(
            "[ArchitectAgent] 📋 Retrieved context items | session=%s | items=%s",
            request.session_id,
            [
                {
                    "score": item.get("score") if isinstance(item, dict) else None,
                    "source": item.get("source") if isinstance(item, dict) else None,
                    "role": item.get("role") if isinstance(item, dict) else None,
                    "content_preview": (
                        item.get("content", "")[:100] + "..."
                        if isinstance(item, dict)
                        and item.get("content")
                        and len(item.get("content", "")) > 100
                        else (item.get("content", "") if isinstance(item, dict) else "")
                    ),
                }
                for item in retrieved_context[:3]  # Solo mostrar los primeros 3
                if isinstance(item, dict)
            ],
        )
    else:
        logger.debug(
            "[ArchitectAgent] No retrieved_context received | session=%s | retrieved_context=%s",
            request.session_id,
            retrieved_context,
        )

    response = await _architect_reply(state, request.message, project_context)
    logger.info(
        "[ArchitectAgent] Responding with %s message(s) | handoff=%s | session=%s",
        len(response.messages),
        response.handoff_ready,
        request.session_id,
    )
    return response


@app.post("/v1/execute", response_model=AgentExecutionResponse)
async def execute(request: AgentExecutionRequest) -> AgentExecutionResponse:
    """
    Maintain legacy execute endpoint for compatibility.
    """

    sink_url = os.getenv("EVENT_SINK_URL", "http://rest-api:8000/internal/events")

    def _emit(event: str, payload: dict) -> None:
        data = {
            "agent": "architect",
            "event": event,
            "session_id": payload.get("session_id"),
            "data": payload,
        }
        try:
            with httpx.Client(timeout=2.0) as client:
                client.post(sink_url, json=data)
        except Exception:
            pass

    set_progress_emitter(_emit)
    try:
        return run_request(request)
    finally:
        set_progress_emitter(None)
