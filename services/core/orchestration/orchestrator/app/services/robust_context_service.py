"""
RobustContextService - Orquestador del sistema completo de retrieval.

Este servicio coordina:
1. QueryIntentionService (planner)
2. RetrievalService (búsquedas Qdrant)
3. ContextBuilder (ensamblado final)

Y retorna el contexto listo para el agente.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .context_builder import get_context_builder
from .query_intention_service import get_query_intention_service
from .retrieval_models import PlannerInput, RetrievalPlan
from .retrieval_service import get_retrieval_service

logger = logging.getLogger(__name__)


class RobustContextService:
    """Servicio orquestador del sistema de retrieval robusto."""

    def __init__(self):
        """Inicializa el servicio."""
        self.planner = get_query_intention_service()
        self.retrieval = get_retrieval_service()
        self.builder = get_context_builder()

    async def get_robust_context(
        self,
        user_query: str,
        project_id: str,
        session_id: str,
        conversation_id: str,
        session_context: Optional[Dict[str, Any]] = None,
        current_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Obtiene contexto robusto para la query del usuario.

        Este es el método principal que orquesta todo el flujo:
        1. Construye PlannerInput con info del proyecto/sesión
        2. Llama al QueryIntentionService para generar plan
        3. Ejecuta retrieval con el RetrievalService
        4. Ensambla contexto final con ContextBuilder

        Args:
            user_query: Query original del usuario
            project_id: ID del proyecto
            session_id: ID de la sesión
            conversation_id: ID de la conversación
            session_context: Contexto de la sesión (opcional)

        Returns:
            Dict con el contexto robusto estructurado
        """
        start_time = datetime.utcnow()

        logger.info(
            "[RobustContext] Starting robust context retrieval | project=%s | session=%s | query_len=%d",
            project_id,
            session_id,
            len(user_query),
        )

        try:
            # Paso 1: Construir PlannerInput
            planner_input = await self._build_planner_input(
                project_id=project_id,
                session_id=session_id,
                conversation_id=conversation_id,
                session_context=session_context,
                current_agent=current_agent,
            )

            logger.debug(
                "[RobustContext] PlannerInput built | has_docs=%s | has_attachments=%s | has_history=%s",
                planner_input.has_project_docs,
                planner_input.has_conversation_attachments,
                planner_input.has_conversation_history,
            )

            # Paso 2: Generar plan de retrieval
            plan = await self.planner.plan_retrieval(
                user_query=user_query,
                project_id=project_id,
                session_id=session_id,
                conversation_id=conversation_id,
                planner_input=planner_input,
            )

            logger.info(
                "[RobustContext] ✅ Retrieval plan generated | intent=%s | sources=%d",
                plan.intent.value,
                len([s for s in plan.sources if s.use.value == "YES"]),
            )

            # Paso 3: Ejecutar retrieval
            items = await self.retrieval.execute_retrieval(
                plan=plan,
                project_id=project_id,
                session_id=session_id,
                conversation_id=conversation_id,
                current_agent=current_agent,
            )

            logger.info(
                "[RobustContext] ✅ Retrieval executed | items=%d",
                len(items),
            )

            # Paso 4: Construir contexto final
            context = self.builder.build_context(items=items, plan=plan)

            # Agregar metadata de timing
            end_time = datetime.utcnow()
            elapsed = (end_time - start_time).total_seconds()

            context["timing"] = {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
                "elapsed_seconds": elapsed,
            }

            logger.info(
                "[RobustContext] ✅ Robust context completed | items=%d | chars=%d | elapsed=%.2fs",
                context["total_items"],
                context["total_chars"],
                elapsed,
            )

            # Log summary del contexto para debugging
            summary = self.builder.build_context_summary(items)
            logger.debug(
                "[RobustContext] Context summary:\n%s",
                summary,
            )

            return context

        except Exception as exc:
            logger.error(
                "[RobustContext] ❌ Error getting robust context | project=%s | error=%s",
                project_id,
                exc,
                exc_info=True,
            )

            # Retornar contexto vacío en caso de error (no fallar el flujo)
            return self._create_fallback_context(user_query, exc)

    async def _build_planner_input(
        self,
        project_id: str,
        session_id: str,
        conversation_id: str,
        session_context: Optional[Dict[str, Any]] = None,
        current_agent: Optional[str] = None,
    ) -> PlannerInput:
        """
        Construye el PlannerInput con info del proyecto y sesión.

        Args:
            project_id: ID del proyecto
            session_id: ID de la sesión
            conversation_id: ID de la conversación
            session_context: Contexto de la sesión

        Returns:
            PlannerInput con metadata contextual
        """
        context = session_context or {}

        # Obtener project_brief (descripción del proyecto si existe)
        project_brief = None
        workflow = context.get("workflow", {})
        owner_state = workflow.get("owner", {})
        project_brief = owner_state.get("overview") or owner_state.get("project_description")

        # Obtener info de documentos recientes del usuario
        recent_docs = context.get("recent_user_documents", [])
        if not isinstance(recent_docs, list):
            recent_docs = []

        # Filtrar documentos por fuente
        conversation_attachments = [
            doc for doc in recent_docs
            if not doc.get("consumed", False)
        ]

        last_attachment_info = None
        if conversation_attachments:
            # Ordenar por uploaded_at y tomar el último
            sorted_attachments = sorted(
                conversation_attachments,
                key=lambda d: d.get("uploaded_at", ""),
                reverse=True,
            )
            last = sorted_attachments[0]
            last_attachment_info = {
                "filename": last.get("filename"),
                "uploaded_at": last.get("uploaded_at"),
                "content_type": last.get("content_type"),
            }

        # Query Qdrant para obtener lista real de documentos base
        project_doc_names = await self._get_project_document_names(project_id)
        has_project_docs = len(project_doc_names) > 0

        # Historial de conversación (basado en turnos en contexto)
        # TODO: Query Qdrant para obtener count real
        has_conversation_history = True  # Siempre True por ahora
        conversation_turn_count = 0  # TODO: Implementar query real

        # Verificar si hay backlog disponible (siempre True si el proyecto existe)
        # El backlog se vectoriza cuando el Owner hace handoff
        has_backlog = True  # Asumimos que existe si hay proyecto

        planner_input = PlannerInput(
            user_query="",  # Se pasa por separado
            project_brief=project_brief,
            has_project_docs=has_project_docs,
            project_doc_names=project_doc_names,
            has_conversation_attachments=len(conversation_attachments) > 0,
            conversation_attachment_names=[
                doc.get("filename", "") for doc in conversation_attachments
            ],
            last_attachment_info=last_attachment_info,
            has_conversation_history=has_conversation_history,
            conversation_turn_count=conversation_turn_count,
            current_agent=current_agent,
            has_backlog=has_backlog,
        )

        return planner_input

    async def _get_project_document_names(self, project_id: str) -> List[str]:
        """
        Obtiene lista de nombres de documentos base del proyecto desde Qdrant.

        Args:
            project_id: ID del proyecto

        Returns:
            Lista de nombres únicos de archivos en source=project_creation
        """
        try:
            import httpx
            import os

            QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
            collection_name = f"project-{project_id}"

            # Scroll para obtener documentos con source=project_creation
            async with httpx.AsyncClient(timeout=5.0) as client:
                scroll_url = f"{QDRANT_URL}/collections/{collection_name}/points/scroll"
                payload = {
                    "filter": {
                        "must": [
                            {"key": "source", "match": {"value": "project_creation"}},
                        ]
                    },
                    "limit": 100,  # Suficiente para capturar todos los documentos base
                    "with_payload": ["filename"],  # Solo necesitamos el filename
                    "with_vector": False,
                }

                response = await client.post(scroll_url, json=payload)

                # Si la colección no existe, retornar lista vacía
                if response.status_code == 404:
                    logger.debug(
                        "[RobustContext] Collection not found for project docs | collection=%s",
                        collection_name,
                    )
                    return []

                response.raise_for_status()
                result = response.json()

                # Extraer filenames únicos
                points = result.get("result", {}).get("points", [])
                filenames = set()
                for point in points:
                    payload = point.get("payload", {})
                    filename = payload.get("filename")
                    if filename:
                        filenames.add(filename)

                doc_names = sorted(list(filenames))
                logger.debug(
                    "[RobustContext] Retrieved project document names | collection=%s | count=%d | docs=%s",
                    collection_name,
                    len(doc_names),
                    doc_names[:5],  # Log solo los primeros 5
                )

                return doc_names

        except Exception as exc:
            logger.warning(
                "[RobustContext] ⚠️ Failed to get project document names | project=%s | error=%s",
                project_id,
                exc,
            )
            return []

    def _create_fallback_context(
        self,
        user_query: str,
        error: Exception,
    ) -> Dict[str, Any]:
        """
        Crea un contexto fallback cuando hay error.

        Args:
            user_query: Query original
            error: Excepción ocurrida

        Returns:
            Dict con contexto vacío/mínimo
        """
        logger.warning(
            "[RobustContext] Creating fallback context due to error | error=%s",
            str(error),
        )

        return {
            "intent": "GENERIC_QA",
            "retrieved_context": [],
            "by_source": {},
            "total_items": 0,
            "total_chars": 0,
            "plan": {
                "global_query_rewrite": user_query,
                "sources_used": [],
            },
            "error": str(error),
            "is_fallback": True,
        }


# Singleton global
_robust_context_service: Optional[RobustContextService] = None


def get_robust_context_service() -> RobustContextService:
    """Obtiene la instancia singleton del servicio."""
    global _robust_context_service
    if _robust_context_service is None:
        _robust_context_service = RobustContextService()
    return _robust_context_service
