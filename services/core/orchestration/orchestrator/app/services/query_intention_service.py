"""
QueryIntentionService - Planner usando Gemini con Structured Outputs.

Este servicio analiza la query del usuario y genera un plan estructurado
que indica:
- Intención principal
- Qué fuentes usar
- Cómo reescribir la query para cada fuente
- Filtros específicos para documentos
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from pydantic import ValidationError

from .retrieval_models import (
    DocumentScope,
    PlannerInput,
    QueryIntent,
    RetrievalPlan,
    SourcePlan,
    SourceType,
    UseSource,
)

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_PLANNER_MODEL", "gemini-2.0-flash-exp")


class QueryIntentionService:
    """Servicio de planificación de retrieval usando Gemini."""

    def __init__(self):
        """Inicializa el servicio."""
        self.client = httpx.AsyncClient(timeout=30.0)

    async def plan_retrieval(
        self,
        user_query: str,
        project_id: str,
        session_id: str,
        conversation_id: str,
        planner_input: PlannerInput,
    ) -> RetrievalPlan:
        """
        Genera un plan de retrieval usando Gemini con Structured Outputs.

        Args:
            user_query: Query original del usuario
            project_id: ID del proyecto
            session_id: ID de la sesión
            conversation_id: ID de la conversación
            planner_input: Input contextual para el planner

        Returns:
            RetrievalPlan con la estrategia de retrieval

        Raises:
            Exception: Si hay error en la llamada a Gemini o validación
        """
        logger.info(
            "[QueryIntention] Planning retrieval | project=%s | session=%s | query_len=%d",
            project_id,
            session_id,
            len(user_query),
        )

        try:
            # Construir el prompt del sistema
            system_prompt = self._build_system_prompt()

            # Construir el prompt del usuario con contexto
            user_prompt = self._build_user_prompt(user_query, planner_input)

            # Definir el schema de respuesta esperado (JSON Schema)
            response_schema = self._get_response_schema()

            # Llamar a Gemini con generación estructurada
            result = await self._call_gemini_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
            )

            # Parsear y validar respuesta
            plan = RetrievalPlan.model_validate(result)

            logger.info(
                "[QueryIntention] ✅ Plan generated | intent=%s | sources=%d | project=%s",
                plan.intent.value,
                len(plan.sources),
                project_id,
            )

            # Agregar BACKLOG automáticamente si el agente es architect o developer
            plan = self._add_backlog_if_needed(plan, planner_input)

            # Aplicar validaciones y guardrails
            plan = self._apply_guardrails(plan, planner_input)

            return plan

        except ValidationError as exc:
            logger.error(
                "[QueryIntention] ❌ Validation error | project=%s | error=%s",
                project_id,
                exc,
                exc_info=True,
            )
            # Retornar plan fallback
            return self._create_fallback_plan(user_query, planner_input)

        except Exception as exc:
            logger.error(
                "[QueryIntention] ❌ Error planning retrieval | project=%s | error=%s",
                project_id,
                exc,
                exc_info=True,
            )
            # Retornar plan fallback
            return self._create_fallback_plan(user_query, planner_input)

    def _build_system_prompt(self) -> str:
        """Construye el prompt del sistema para el planner."""
        return """Eres un planificador de retrieval experto. Tu tarea es analizar la query del usuario y generar un plan estructurado para recuperar contexto relevante.

Tu respuesta DEBE seguir EXACTAMENTE el schema JSON proporcionado. NO inventes campos adicionales ni omitas campos requeridos.

## Intenciones posibles:

1. **DOC_RECENT_ATTACHMENT**: El usuario pregunta sobre un documento que acaba de subir/adjuntar
   - Ejemplos: "qué dice el documento", "resume el PDF que subí", "qué información tiene sobre X el archivo"

2. **DOC_PROJECT_BASE**: Pregunta sobre documentos base del proyecto (cronograma, contrato, propuesta)
   - Ejemplos: "cuál es el cronograma", "qué dice el contrato sobre X", "cuándo es la entrega"

3. **PROJECT_SUMMARY**: Solicita un resumen general del proyecto
   - Ejemplos: "resumen del proyecto", "cuáles son los objetivos", "factores clave de éxito"

4. **CONVERSATION_RECALL**: Busca información mencionada anteriormente en la conversación
   - Ejemplos: "qué me dijiste antes sobre X", "habíamos acordado Y", "recordarme lo de Z"

5. **GENERIC_QA**: Pregunta genérica que puede requerir múltiples fuentes
   - Ejemplos: "cómo implementar X", "mejores prácticas para Y"

## Fuentes disponibles:

- **PROJECT_DESCRIPTION**: Descripción breve del proyecto
- **PROJECT_DOCS**: Documentos base del proyecto
- **CONVERSATION_ATTACHMENT**: Adjuntos en la conversación
- **CONVERSATION_HISTORY**: Historial de mensajes
- **BACKLOG**: Backlog estructurado (épicas, historias, tareas técnicas)
- **GLOBAL_PROJECT**: Fallback genérico

## Reglas:

1. Para DOC_RECENT_ATTACHMENT:
   - SIEMPRE marcar CONVERSATION_ATTACHMENT con use=YES
   - SIEMPRE poner use_last_attachment=True
   - Si el usuario menciona un nombre de archivo, agregarlo a candidate_filenames

2. Para PROJECT_SUMMARY:
   - Usar PROJECT_DESCRIPTION + PROJECT_DOCS
   - Reescribir query para buscar objetivos, factores clave, riesgos

3. Para GENERIC_QA:
   - Combinar PROJECT_DOCS + CONVERSATION_ATTACHMENT (si hay) + CONVERSATION_HISTORY (MAYBE)

4. BACKLOG - REGLA ESPECIAL:
   - SI el agente actual es "architect" o "developer" Y hay backlog disponible:
     * SIEMPRE incluir BACKLOG con use=YES
     * Para architect: reescribir query para buscar épicas, historias, contexto de negocio, riesgos
     * Para developer: reescribir query para buscar tareas técnicas específicas
   - Si el agente es "owner", NO incluir BACKLOG

5. NUNCA inventar nombres de archivos que no están en el input
6. NUNCA usar use=YES si la fuente no está disponible según el contexto

## Schema de respuesta:

Tu respuesta debe ser JSON válido que cumpla el schema proporcionado.
"""

    def _build_user_prompt(
        self, user_query: str, planner_input: PlannerInput
    ) -> str:
        """Construye el prompt del usuario con contexto."""
        prompt_parts = [
            f"**Query del usuario:** {user_query}",
            "",
            "**Contexto disponible:**",
        ]

        # Info del proyecto
        if planner_input.project_brief:
            prompt_parts.append(
                f"- Descripción del proyecto: {planner_input.project_brief[:200]}..."
            )

        # Documentos base
        if planner_input.has_project_docs and planner_input.project_doc_names:
            doc_names = ", ".join(planner_input.project_doc_names[:5])
            prompt_parts.append(
                f"- Documentos base disponibles ({len(planner_input.project_doc_names)}): {doc_names}"
            )

        # Adjuntos en conversación
        if (
            planner_input.has_conversation_attachments
            and planner_input.conversation_attachment_names
        ):
            att_names = ", ".join(planner_input.conversation_attachment_names[:5])
            prompt_parts.append(
                f"- Adjuntos en conversación ({len(planner_input.conversation_attachment_names)}): {att_names}"
            )

            if planner_input.last_attachment_info:
                last_att = planner_input.last_attachment_info
                prompt_parts.append(
                    f"- Último adjunto: {last_att.get('filename')} (subido {last_att.get('uploaded_at', 'recientemente')})"
                )

        # Historial
        if planner_input.has_conversation_history:
            prompt_parts.append(
                f"- Historial de conversación: {planner_input.conversation_turn_count} turnos"
            )

        prompt_parts.extend(
            [
                "",
                "**Instrucciones:**",
                "Analiza la query y genera un plan de retrieval estructurado.",
                "Responde SOLO con JSON válido que cumpla el schema.",
            ]
        )

        return "\n".join(prompt_parts)

    def _get_response_schema(self) -> Dict[str, Any]:
        """Retorna el JSON Schema para la respuesta estructurada."""
        return {
            "type": "object",
            "properties": {
                "intent": {
                    "type": "string",
                    "enum": [
                        "DOC_RECENT_ATTACHMENT",
                        "DOC_PROJECT_BASE",
                        "PROJECT_SUMMARY",
                        "CONVERSATION_RECALL",
                        "GENERIC_QA",
                    ],
                    "description": "Intención principal detectada",
                },
                "global_query_rewrite": {
                    "type": "string",
                    "description": "Query reescrita para búsqueda semántica global",
                },
                "sources": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {
                                "type": "string",
                                "enum": [
                                    "PROJECT_DESCRIPTION",
                                    "PROJECT_DOCS",
                                    "CONVERSATION_ATTACHMENT",
                                    "CONVERSATION_HISTORY",
                                    "BACKLOG",
                                    "GLOBAL_PROJECT",
                                ],
                            },
                            "use": {
                                "type": "string",
                                "enum": ["YES", "NO", "MAYBE"],
                            },
                            "doc_scope": {
                                "type": "string",
                                "enum": ["ALL", "BY_NAME", "BY_TYPE", "RECENT"],
                                "nullable": True,
                            },
                            "query_for_source": {"type": "string"},
                            "use_last_attachment": {"type": "boolean"},
                            "candidate_filenames": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "candidate_doc_types": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                        },
                        "required": ["type", "use"],
                    },
                },
                "reasoning": {
                    "type": "string",
                    "description": "Razonamiento del plan (opcional)",
                    "nullable": True,
                },
            },
            "required": ["intent", "global_query_rewrite", "sources"],
        }

    async def _call_gemini_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Llama a Gemini con generación estructurada.

        Args:
            system_prompt: Prompt del sistema
            user_prompt: Prompt del usuario
            response_schema: JSON Schema de la respuesta esperada

        Returns:
            Dict con la respuesta estructurada

        Raises:
            Exception: Si hay error en la llamada
        """
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY no está configurada")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": f"{system_prompt}\n\n{user_prompt}"}
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.0,  # Deterministico para plans
                "topP": 0.95,
                "topK": 40,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
                "responseSchema": response_schema,
            },
        }

        logger.debug(
            "[QueryIntention] Calling Gemini API | model=%s | schema_keys=%s",
            GEMINI_MODEL,
            list(response_schema.get("properties", {}).keys()),
        )

        try:
            response = await self.client.post(
                url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": GEMINI_API_KEY,
                },
            )
            response.raise_for_status()

            result = response.json()

            # Extraer el texto JSON de la respuesta
            candidates = result.get("candidates", [])
            if not candidates:
                raise ValueError("No candidates in Gemini response")

            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            if not parts:
                raise ValueError("No parts in Gemini response")

            text = parts[0].get("text", "")
            if not text:
                raise ValueError("Empty text in Gemini response")

            # Parsear JSON
            import json

            parsed = json.loads(text)

            logger.debug(
                "[QueryIntention] ✅ Gemini response parsed | intent=%s | sources=%d",
                parsed.get("intent"),
                len(parsed.get("sources", [])),
            )

            return parsed

        except httpx.HTTPStatusError as exc:
            logger.error(
                "[QueryIntention] ❌ Gemini API HTTP error | status=%d | response=%s",
                exc.response.status_code,
                exc.response.text[:500],
            )
            raise

        except Exception as exc:
            logger.error(
                "[QueryIntention] ❌ Error calling Gemini | error=%s",
                exc,
                exc_info=True,
            )
            raise

    def _add_backlog_if_needed(
        self, plan: RetrievalPlan, planner_input: PlannerInput
    ) -> RetrievalPlan:
        """
        Agrega BACKLOG automáticamente si el agente es architect o developer.
        
        Args:
            plan: Plan generado por el LLM
            planner_input: Input contextual
            
        Returns:
            Plan con BACKLOG agregado si corresponde
        """
        current_agent = planner_input.current_agent
        has_backlog = planner_input.has_backlog
        
        # Verificar si ya existe BACKLOG en el plan
        has_backlog_source = any(
            s.type == SourceType.BACKLOG for s in plan.sources
        )
        
        # Agregar BACKLOG si:
        # 1. El agente es architect o developer
        # 2. Hay backlog disponible
        # 3. No está ya en el plan
        if (
            current_agent in ("architect", "developer")
            and has_backlog
            and not has_backlog_source
        ):
            # Reescribir query según el agente
            if current_agent == "architect":
                # Architect necesita: épicas, historias, contexto de negocio, riesgos
                backlog_query = f"{plan.global_query_rewrite} épicas historias contexto negocio riesgos"
            else:  # developer
                # Developer necesita: tareas técnicas específicas
                backlog_query = f"{plan.global_query_rewrite} tareas técnicas implementación desarrollo"
            
            backlog_source = SourcePlan(
                type=SourceType.BACKLOG,
                use=UseSource.YES,
                query_for_source=backlog_query,
            )
            
            # Insertar al inicio para máxima prioridad
            plan.sources.insert(0, backlog_source)
            
            logger.info(
                "[QueryIntention] ✅ Added BACKLOG source | agent=%s | query=%s",
                current_agent,
                backlog_query[:100],
            )
        
        return plan

    def _apply_guardrails(
        self, plan: RetrievalPlan, planner_input: PlannerInput
    ) -> RetrievalPlan:
        """
        Aplica reglas de negocio y guardrails al plan generado.

        Args:
            plan: Plan generado por el LLM
            planner_input: Input original

        Returns:
            Plan validado y corregido
        """
        logger.debug(
            "[QueryIntention] Applying guardrails | intent=%s | sources=%d",
            plan.intent.value,
            len(plan.sources),
        )

        # Regla 1: DOC_RECENT_ATTACHMENT requiere adjuntos
        if plan.intent == QueryIntent.DOC_RECENT_ATTACHMENT:
            if not planner_input.has_conversation_attachments:
                logger.warning(
                    "[QueryIntention] ⚠️ DOC_RECENT_ATTACHMENT but no attachments, degrading to DOC_PROJECT_BASE"
                )
                plan.intent = (
                    QueryIntent.DOC_PROJECT_BASE
                    if planner_input.has_project_docs
                    else QueryIntent.GENERIC_QA
                )

        # Regla 2: Validar que las fuentes marcadas como YES existen
        validated_sources = []
        for source in plan.sources:
            if source.use == UseSource.YES:
                # Validar disponibilidad
                is_available = self._is_source_available(source.type, planner_input)
                if not is_available:
                    logger.warning(
                        "[QueryIntention] ⚠️ Source marked YES but not available | type=%s",
                        source.type.value,
                    )
                    source.use = UseSource.NO

            validated_sources.append(source)

        plan.sources = validated_sources

        # Regla 3: Si ninguna fuente quedó con YES, crear fallback
        has_yes_source = any(s.use == UseSource.YES for s in plan.sources)
        if not has_yes_source:
            logger.warning(
                "[QueryIntention] ⚠️ No YES sources after validation, adding fallback"
            )
            # Agregar PROJECT_DOCS y PROJECT_DESCRIPTION como fallback
            if planner_input.has_project_docs:
                plan.sources.append(
                    SourcePlan(
                        type=SourceType.PROJECT_DOCS,
                        use=UseSource.YES,
                        doc_scope=DocumentScope.ALL,
                        query_for_source=plan.global_query_rewrite,
                    )
                )
            plan.sources.append(
                SourcePlan(
                    type=SourceType.PROJECT_DESCRIPTION,
                    use=UseSource.YES,
                    query_for_source="",
                )
            )

        logger.debug(
            "[QueryIntention] ✅ Guardrails applied | final_intent=%s | yes_sources=%d",
            plan.intent.value,
            sum(1 for s in plan.sources if s.use == UseSource.YES),
        )

        return plan

    def _is_source_available(
        self, source_type: SourceType, planner_input: PlannerInput
    ) -> bool:
        """Verifica si una fuente está disponible."""
        if source_type == SourceType.PROJECT_DESCRIPTION:
            return True  # Siempre disponible (aunque puede estar vacío)
        elif source_type == SourceType.PROJECT_DOCS:
            return planner_input.has_project_docs
        elif source_type == SourceType.CONVERSATION_ATTACHMENT:
            return planner_input.has_conversation_attachments
        elif source_type == SourceType.CONVERSATION_HISTORY:
            return planner_input.has_conversation_history
        elif source_type == SourceType.BACKLOG:
            return planner_input.has_backlog
        elif source_type == SourceType.GLOBAL_PROJECT:
            return True  # Fallback siempre disponible
        return False

    def _create_fallback_plan(
        self, user_query: str, planner_input: PlannerInput
    ) -> RetrievalPlan:
        """
        Crea un plan fallback cuando el LLM falla.

        Args:
            user_query: Query original
            planner_input: Input contextual

        Returns:
            Plan fallback simple y seguro
        """
        logger.info("[QueryIntention] Creating fallback plan")

        sources = []

        # Siempre incluir project description
        sources.append(
            SourcePlan(
                type=SourceType.PROJECT_DESCRIPTION,
                use=UseSource.YES,
                query_for_source="",
            )
        )

        # Incluir project docs si disponibles
        if planner_input.has_project_docs:
            sources.append(
                SourcePlan(
                    type=SourceType.PROJECT_DOCS,
                    use=UseSource.YES,
                    doc_scope=DocumentScope.ALL,
                    query_for_source=user_query,
                )
            )

        # Incluir attachments si disponibles
        if planner_input.has_conversation_attachments:
            sources.append(
                SourcePlan(
                    type=SourceType.CONVERSATION_ATTACHMENT,
                    use=UseSource.MAYBE,
                    doc_scope=DocumentScope.ALL,
                    query_for_source=user_query,
                )
            )

        # Incluir backlog si el agente es architect o developer
        if planner_input.has_backlog and planner_input.current_agent in ("architect", "developer"):
            backlog_query = (
                f"{user_query} épicas historias contexto negocio riesgos"
                if planner_input.current_agent == "architect"
                else f"{user_query} tareas técnicas implementación desarrollo"
            )
            sources.append(
                SourcePlan(
                    type=SourceType.BACKLOG,
                    use=UseSource.YES,
                    query_for_source=backlog_query,
                )
            )

        return RetrievalPlan(
            intent=QueryIntent.GENERIC_QA,
            global_query_rewrite=user_query,
            sources=sources,
            reasoning="Fallback plan due to LLM error",
        )

    async def close(self):
        """Cierra el cliente HTTP."""
        await self.client.aclose()


# Singleton global
_query_intention_service: Optional[QueryIntentionService] = None


def get_query_intention_service() -> QueryIntentionService:
    """Obtiene la instancia singleton del servicio."""
    global _query_intention_service
    if _query_intention_service is None:
        _query_intention_service = QueryIntentionService()
    return _query_intention_service
