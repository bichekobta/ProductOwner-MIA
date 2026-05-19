"""
RetrievalService - Ejecuta búsquedas en Qdrant según el plan del Planner.

Este servicio traduce el plan estructurado en búsquedas concretas a Qdrant:
- Construye filtros must/should
- Decide entre search (semántico) o scroll (listado)
- Combina resultados de múltiples fuentes
- Opcionalmente re-rankea y condensa contexto
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from .retrieval_models import (
    ContextItem,
    DocumentScope,
    QdrantPoint,
    RetrievalPlan,
    SourcePlan,
    SourceType,
    UseSource,
)

logger = logging.getLogger(__name__)

QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))


class RetrievalService:
    """Servicio para ejecutar retrieval basado en planes."""

    def __init__(self):
        """Inicializa el servicio."""
        self.client = httpx.AsyncClient(timeout=30.0)

    async def execute_retrieval(
        self,
        plan: RetrievalPlan,
        project_id: str,
        session_id: str,
        conversation_id: str,
        current_agent: Optional[str] = None,
    ) -> List[ContextItem]:
        """
        Ejecuta el plan de retrieval y retorna items de contexto.

        Args:
            plan: Plan generado por el QueryIntentionService
            project_id: ID del proyecto
            session_id: ID de la sesión
            conversation_id: ID de la conversación

        Returns:
            Lista de ContextItem recuperados y ordenados

        Raises:
            Exception: Si hay error en las búsquedas
        """
        logger.info(
            "[Retrieval] Executing retrieval plan | project=%s | intent=%s | sources=%d",
            project_id,
            plan.intent.value,
            len(plan.sources),
        )

        collection_name = f"project-{project_id}"
        all_items: List[ContextItem] = []

        # Procesar cada fuente con use=YES o MAYBE
        for source_plan in plan.sources:
            if source_plan.use == UseSource.NO:
                continue

            try:
                items = await self._retrieve_from_source(
                    source_plan=source_plan,
                    collection_name=collection_name,
                    project_id=project_id,
                    session_id=session_id,
                    conversation_id=conversation_id,
                    global_query=plan.global_query_rewrite,
                    current_agent=current_agent,
                )

                logger.info(
                    "[Retrieval] ✅ Retrieved from source | type=%s | items=%d",
                    source_plan.type.value,
                    len(items),
                )

                all_items.extend(items)

            except Exception as exc:
                logger.error(
                    "[Retrieval] ❌ Error retrieving from source | type=%s | error=%s",
                    source_plan.type.value,
                    exc,
                    exc_info=True,
                )
                # Continuar con otras fuentes

        # Deduplicar items por ID
        unique_items = self._deduplicate_items(all_items)

        # Ordenar por score (descendente)
        sorted_items = sorted(
            unique_items,
            key=lambda x: x.score if x.score is not None else 0.0,
            reverse=True,
        )

        logger.info(
            "[Retrieval] ✅ Retrieval completed | total_items=%d | unique_items=%d",
            len(all_items),
            len(sorted_items),
        )

        return sorted_items

    async def _retrieve_from_source(
        self,
        source_plan: SourcePlan,
        collection_name: str,
        project_id: str,
        session_id: str,
        conversation_id: str,
        global_query: str,
        current_agent: Optional[str] = None,
    ) -> List[ContextItem]:
        """Recupera items de una fuente específica."""
        if source_plan.type == SourceType.PROJECT_DESCRIPTION:
            return await self._retrieve_project_description(collection_name, project_id)

        elif source_plan.type == SourceType.PROJECT_DOCS:
            return await self._retrieve_project_docs(
                source_plan, collection_name, project_id, global_query
            )

        elif source_plan.type == SourceType.CONVERSATION_ATTACHMENT:
            return await self._retrieve_conversation_attachment(
                source_plan, collection_name, project_id, conversation_id, global_query
            )

        elif source_plan.type == SourceType.CONVERSATION_HISTORY:
            return await self._retrieve_conversation_history(
                source_plan, collection_name, project_id, conversation_id, global_query
            )

        elif source_plan.type == SourceType.BACKLOG:
            return await self._retrieve_backlog(
                source_plan,
                collection_name,
                project_id,
                conversation_id,
                global_query,
                current_agent,
            )

        else:
            logger.warning(
                "[Retrieval] ⚠️ Unknown source type | type=%s", source_plan.type.value
            )
            return []

    # =========================================================================
    # RETRIEVAL: PROJECT_DESCRIPTION
    # =========================================================================

    async def _retrieve_project_description(
        self, collection_name: str, project_id: str
    ) -> List[ContextItem]:
        """Recupera la descripción del proyecto."""
        logger.debug(
            "[Retrieval] Retrieving project description | collection=%s",
            collection_name,
        )

        filter_dict = {
            "must": [
                {"key": "project_id", "match": {"value": project_id}},
                {"key": "source", "match": {"value": "project_creation"}},
                # Asumiendo que existe un campo is_project_description o filename conocido
            ]
        }

        # Intentar con campo is_project_description si existe
        # Si no, buscar por filename conocido
        filter_dict["must"].append(
            {"key": "filename", "match": {"value": "project_description.txt"}}
        )

        points = await self._qdrant_scroll(
            collection_name=collection_name, filter_dict=filter_dict, limit=5
        )

        items = []
        for point in points:
            payload = point.payload
            items.append(
                ContextItem(
                    source_type="PROJECT_DESCRIPTION",
                    score=None,
                    chunk_text=payload.get("chunk_text", ""),
                    project_id=project_id,
                    conversation_id=None,
                    session_id=None,
                    filename=payload.get("filename"),
                    chunk_index=payload.get("chunk_index", 0),
                    metadata=payload,
                )
            )

        return items

    # =========================================================================
    # RETRIEVAL: PROJECT_DOCS
    # =========================================================================

    async def _retrieve_project_docs(
        self,
        source_plan: SourcePlan,
        collection_name: str,
        project_id: str,
        global_query: str,
    ) -> List[ContextItem]:
        """Recupera documentos base del proyecto."""
        logger.debug(
            "[Retrieval] Retrieving project docs | scope=%s | candidates=%d",
            source_plan.doc_scope.value if source_plan.doc_scope else "ALL",
            len(source_plan.candidate_filenames),
        )

        # Construir filtro base
        filter_dict = {
            "must": [
                {"key": "project_id", "match": {"value": project_id}},
                {"key": "source", "match": {"value": "project_creation"}},
            ],
            "must_not": [
                # Excluir project_description.txt
                {"key": "filename", "match": {"value": "project_description.txt"}}
            ],
        }

        # Agregar filtros según scope
        if (
            source_plan.doc_scope == DocumentScope.BY_NAME
            and source_plan.candidate_filenames
        ):
            # Intentar match aproximado de filenames
            # Como Qdrant no tiene fuzzy match nativo, haremos scroll y filtraremos en código
            pass  # Se manejará post-retrieval

        elif (
            source_plan.doc_scope == DocumentScope.BY_TYPE
            and source_plan.candidate_doc_types
        ):
            # Filtrar por doc_type si existe el campo
            if source_plan.candidate_doc_types:
                filter_dict["should"] = [
                    {"key": "doc_type", "match": {"value": doc_type}}
                    for doc_type in source_plan.candidate_doc_types
                ]

        # Decidir si usar search o scroll
        use_semantic = bool(source_plan.query_for_source or global_query)

        if use_semantic:
            # Search semántico
            query_text = source_plan.query_for_source or global_query
            points = await self._qdrant_search(
                collection_name=collection_name,
                query_text=query_text,
                filter_dict=filter_dict,
                limit=20,
            )
        else:
            # Scroll (listado)
            points = await self._qdrant_scroll(
                collection_name=collection_name, filter_dict=filter_dict, limit=50
            )

        # Filtrar por filename si scope=BY_NAME
        if (
            source_plan.doc_scope == DocumentScope.BY_NAME
            and source_plan.candidate_filenames
        ):
            points = self._filter_by_filename_fuzzy(
                points, source_plan.candidate_filenames
            )

        # Convertir a ContextItem
        items = []
        for point in points:
            payload = point.payload
            items.append(
                ContextItem(
                    source_type="PROJECT_DOCS",
                    score=point.score,
                    chunk_text=payload.get("chunk_text", ""),
                    project_id=project_id,
                    conversation_id=None,
                    session_id=None,
                    filename=payload.get("filename"),
                    chunk_index=payload.get("chunk_index", 0),
                    metadata=payload,
                )
            )

        return items

    # =========================================================================
    # RETRIEVAL: CONVERSATION_ATTACHMENT
    # =========================================================================

    async def _retrieve_conversation_attachment(
        self,
        source_plan: SourcePlan,
        collection_name: str,
        project_id: str,
        conversation_id: str,
        global_query: str,
    ) -> List[ContextItem]:
        """Recupera adjuntos de la conversación."""
        logger.debug(
            "[Retrieval] Retrieving conversation attachments | use_last=%s | candidates=%d",
            source_plan.use_last_attachment,
            len(source_plan.candidate_filenames),
        )

        # Construir filtro base
        filter_dict = {
            "must": [
                {"key": "project_id", "match": {"value": project_id}},
                {"key": "source", "match": {"value": "conversation_attachment"}},
                {"key": "conversation_id", "match": {"value": conversation_id}},
            ]
        }

        # Determinar documento objetivo
        target_filename: Optional[str] = None

        if source_plan.use_last_attachment:
            # Buscar el último adjunto
            target_filename = await self._find_last_attachment(
                collection_name, filter_dict, source_plan.candidate_filenames
            )

        # Si tenemos target_filename, recuperar todos sus chunks
        if target_filename:
            logger.info(
                "[Retrieval] Using target attachment | filename=%s", target_filename
            )

            filter_dict["must"].append(
                {"key": "filename", "match": {"value": target_filename}}
            )

            # Scroll para obtener todos los chunks del documento
            points = await self._qdrant_scroll(
                collection_name=collection_name, filter_dict=filter_dict, limit=200
            )

            # Ordenar por chunk_index
            points = sorted(points, key=lambda p: p.payload.get("chunk_index", 0))

        else:
            # Si no hay target específico, hacer search semántico en todos los attachments
            query_text = source_plan.query_for_source or global_query
            points = await self._qdrant_search(
                collection_name=collection_name,
                query_text=query_text,
                filter_dict=filter_dict,
                limit=10,
            )

        # Convertir a ContextItem
        items = []
        for point in points:
            payload = point.payload
            items.append(
                ContextItem(
                    source_type="CONVERSATION_ATTACHMENT",
                    score=point.score,
                    chunk_text=payload.get("chunk_text", ""),
                    project_id=project_id,
                    conversation_id=conversation_id,
                    session_id=payload.get("session_id"),
                    filename=payload.get("filename"),
                    chunk_index=payload.get("chunk_index", 0),
                    metadata=payload,
                )
            )

        return items

    async def _find_last_attachment(
        self,
        collection_name: str,
        base_filter: Dict[str, Any],
        candidate_filenames: List[str],
    ) -> Optional[str]:
        """
        Encuentra el último adjunto, opcionalmente matcheando candidate_filenames.

        Args:
            collection_name: Nombre de la colección
            base_filter: Filtro base para attachments
            candidate_filenames: Nombres candidatos para fuzzy match

        Returns:
            Filename del último adjunto o None
        """
        # Scroll attachments ordenados por processed_at
        points = await self._qdrant_scroll(
            collection_name=collection_name, filter_dict=base_filter, limit=100
        )

        if not points:
            return None

        # Si hay candidate_filenames, intentar match
        if candidate_filenames:
            matched_points = self._filter_by_filename_fuzzy(points, candidate_filenames)
            if matched_points:
                # Ordenar por processed_at DESC
                sorted_points = sorted(
                    matched_points,
                    key=lambda p: p.payload.get("processed_at", ""),
                    reverse=True,
                )
                return sorted_points[0].payload.get("filename")

        # Si no hay match, retornar el último por processed_at
        sorted_points = sorted(
            points, key=lambda p: p.payload.get("processed_at", ""), reverse=True
        )
        return sorted_points[0].payload.get("filename")

    # =========================================================================
    # RETRIEVAL: CONVERSATION_HISTORY
    # =========================================================================

    async def _retrieve_conversation_history(
        self,
        source_plan: SourcePlan,
        collection_name: str,
        project_id: str,
        conversation_id: str,
        global_query: str,
    ) -> List[ContextItem]:
        """Recupera historial de conversación."""
        logger.debug("[Retrieval] Retrieving conversation history")

        # Construir filtro base
        filter_dict = {
            "must": [
                {"key": "project_id", "match": {"value": project_id}},
                {"key": "conversation_id", "match": {"value": conversation_id}},
            ],
            "should": [
                {"key": "source", "match": {"value": "agent_response"}},
                {"key": "source", "match": {"value": "user_message"}},
            ],
        }

        # Combinar: últimos N mensajes + search semántico
        query_text = source_plan.query_for_source or global_query

        if query_text:
            # Search semántico para encontrar menciones específicas
            semantic_points = await self._qdrant_search(
                collection_name=collection_name,
                query_text=query_text,
                filter_dict=filter_dict,
                limit=10,
            )
        else:
            # Solo últimos mensajes
            semantic_points = []

        # Obtener últimos N mensajes (scroll)
        recent_points = await self._qdrant_scroll(
            collection_name=collection_name, filter_dict=filter_dict, limit=20
        )

        # Ordenar por processed_at DESC
        recent_points = sorted(
            recent_points,
            key=lambda p: p.payload.get("processed_at", ""),
            reverse=True,
        )[:10]

        # Combinar y deduplicar
        all_points = semantic_points + recent_points
        unique_points = {p.id: p for p in all_points}.values()

        # Convertir a ContextItem
        items = []
        for point in unique_points:
            payload = point.payload
            items.append(
                ContextItem(
                    source_type="CONVERSATION_HISTORY",
                    score=point.score,
                    chunk_text=payload.get("chunk_text", ""),
                    project_id=project_id,
                    conversation_id=conversation_id,
                    session_id=payload.get("session_id"),
                    filename=None,
                    chunk_index=payload.get("chunk_index", 0),
                    metadata=payload,
                )
            )

        return items

    # =========================================================================
    # RETRIEVAL: BACKLOG
    # =========================================================================

    async def _retrieve_backlog(
        self,
        source_plan: SourcePlan,
        collection_name: str,
        project_id: str,
        conversation_id: str,
        global_query: str,
        current_agent: Optional[str] = None,
    ) -> List[ContextItem]:
        """Recupera backlog estructurado del proyecto filtrado por agente."""
        logger.debug(
            "[Retrieval] Retrieving backlog | agent=%s | query=%s",
            current_agent,
            source_plan.query_for_source or global_query,
        )

        # Construir filtro base para backlog - usar múltiples campos para precisión
        filter_dict = {
            "must": [
                {"key": "project_id", "match": {"value": project_id}},
                {"key": "source", "match": {"value": "STRUCTURED_BACKLOG"}},
                {"key": "doc_type", "match": {"value": "backlog"}},
                {"key": "is_backlog", "match": {"value": True}},
            ]
        }

        # Determinar qué chunks del backlog recuperar según el agente
        # El backlog tiene chunk_type: "business_context", "risks", "open_questions", "epic"
        query_text = source_plan.query_for_source or global_query
        query_lower = query_text.lower() if query_text else ""

        # Filtrar por chunk_type según el agente y el query
        chunk_types_to_include = []

        if current_agent == "architect":
            # Architect necesita: épicas completas, historias, contexto de negocio, riesgos
            # Priorizar épicas (que contienen historias) y contexto de negocio
            if any(term in query_lower for term in ["riesgo", "risk", "mitigación"]):
                chunk_types_to_include.append("risks")
            elif any(
                term in query_lower
                for term in [
                    "objetivo",
                    "contexto",
                    "negocio",
                    "stakeholder",
                    "restricción",
                    "métrica",
                ]
            ):
                chunk_types_to_include.append("business_context")
            else:
                # Por defecto para architect: épicas (con historias) y contexto de negocio
                chunk_types_to_include.extend(["epic", "business_context", "risks"])

        elif current_agent == "developer":
            # Developer necesita: tareas técnicas específicas (están en chunks de épicas)
            # Filtrar solo épicas que contienen tareas técnicas
            chunk_types_to_include.append("epic")
            # El query ya debería incluir términos como "tarea técnica", "implementación", etc.

        else:
            # Fallback: buscar según el query
            if any(
                term in query_lower
                for term in [
                    "épica",
                    "epic",
                    "historia",
                    "story",
                    "funcionalidad",
                    "tarea",
                    "task",
                ]
            ):
                chunk_types_to_include.append("epic")
            if any(term in query_lower for term in ["riesgo", "risk", "mitigación"]):
                chunk_types_to_include.append("risks")
            if any(
                term in query_lower
                for term in [
                    "objetivo",
                    "contexto",
                    "negocio",
                    "stakeholder",
                    "restricción",
                ]
            ):
                chunk_types_to_include.append("business_context")
            if any(term in query_lower for term in ["pregunta", "question", "abierta"]):
                chunk_types_to_include.append("open_questions")

            # Si no hay filtros específicos, incluir todo
            if not chunk_types_to_include:
                chunk_types_to_include.extend(
                    ["epic", "business_context", "risks", "open_questions"]
                )

        # Si hay filtros de chunk_type, agregarlos
        if chunk_types_to_include:
            if len(chunk_types_to_include) == 1:
                filter_dict["must"].append(
                    {"key": "chunk_type", "match": {"value": chunk_types_to_include[0]}}
                )
            else:
                # Múltiples tipos: usar should (OR)
                filter_dict["should"] = [
                    {"key": "chunk_type", "match": {"value": chunk_type}}
                    for chunk_type in chunk_types_to_include
                ]

        # Decidir si usar search semántico o scroll
        use_semantic = bool(query_text and query_text.strip())

        if use_semantic:
            # Search semántico para encontrar chunks relevantes
            points = await self._qdrant_search(
                collection_name=collection_name,
                query_text=query_text,
                filter_dict=filter_dict,
                limit=30,  # Más resultados para backlog (puede tener muchos chunks)
            )
        else:
            # Scroll para obtener todos los chunks del backlog
            points = await self._qdrant_scroll(
                collection_name=collection_name, filter_dict=filter_dict, limit=100
            )

        # Convertir a ContextItem
        items = []
        for point in points:
            payload = point.payload
            items.append(
                ContextItem(
                    source_type="BACKLOG",
                    score=point.score,
                    chunk_text=payload.get("chunk_text", ""),
                    project_id=project_id,
                    conversation_id=conversation_id,
                    session_id=payload.get("session_id"),
                    filename=None,  # Backlog no tiene filename
                    chunk_index=payload.get("chunk_index", 0),
                    metadata={
                        **payload,
                        "chunk_type": payload.get("chunk_type"),
                        "epic_name": payload.get("epic_name"),
                        "epic_index": payload.get("epic_index"),
                    },
                )
            )

        # Filtrar adicionalmente por contenido del chunk para developer (tareas técnicas)
        if current_agent == "developer":
            # Para developer, priorizar chunks que mencionan "Tareas técnicas"
            filtered_items = []
            for item in items:
                chunk_text = item.chunk_text.lower()
                # Priorizar chunks que contienen información de tareas técnicas
                if "tareas técnicas" in chunk_text or "tarea técnica" in chunk_text:
                    # Aumentar score si existe
                    if item.score is not None:
                        item.score = min(1.0, item.score + 0.2)
                    filtered_items.insert(0, item)  # Al inicio
                else:
                    filtered_items.append(item)
            items = filtered_items

        logger.info(
            "[Retrieval] ✅ Retrieved backlog items | agent=%s | count=%d | chunk_types=%s",
            current_agent,
            len(items),
            set(p.payload.get("chunk_type") for p in points),
        )

        return items

    # =========================================================================
    # QDRANT OPERATIONS
    # =========================================================================

    async def _qdrant_search(
        self,
        collection_name: str,
        query_text: str,
        filter_dict: Dict[str, Any],
        limit: int = 10,
        score_threshold: float = 0.5,
    ) -> List[QdrantPoint]:
        """Ejecuta búsqueda semántica en Qdrant."""
        logger.debug(
            "[Retrieval] Qdrant search | collection=%s | query_len=%d | limit=%d",
            collection_name,
            len(query_text),
            limit,
        )

        try:
            # Generar embedding para la query
            query_vector = await self._generate_embedding(query_text)

            # Ejecutar search
            url = f"{QDRANT_URL}/collections/{collection_name}/points/search"
            payload = {
                "vector": {"name": "default", "vector": query_vector},
                "filter": filter_dict,
                "limit": limit,
                "with_payload": True,
                "with_vector": False,
                "score_threshold": score_threshold,
            }

            response = await self.client.post(url, json=payload)
            response.raise_for_status()

            result = response.json()
            points_data = result.get("result", [])

            points = [
                QdrantPoint(
                    id=str(p["id"]),
                    score=p.get("score"),
                    payload=p.get("payload", {}),
                )
                for p in points_data
            ]

            logger.debug("[Retrieval] ✅ Search completed | results=%d", len(points))

            return points

        except Exception as exc:
            logger.error(
                "[Retrieval] ❌ Error in Qdrant search | error=%s",
                exc,
                exc_info=True,
            )
            return []

    async def _qdrant_scroll(
        self,
        collection_name: str,
        filter_dict: Dict[str, Any],
        limit: int = 100,
    ) -> List[QdrantPoint]:
        """Ejecuta scroll (listado) en Qdrant."""
        logger.debug(
            "[Retrieval] Qdrant scroll | collection=%s | limit=%d",
            collection_name,
            limit,
        )

        try:
            url = f"{QDRANT_URL}/collections/{collection_name}/points/scroll"
            payload = {
                "filter": filter_dict,
                "limit": limit,
                "with_payload": True,
                "with_vector": False,
            }

            response = await self.client.post(url, json=payload)
            response.raise_for_status()

            result = response.json()
            points_data = result.get("result", {}).get("points", [])

            points = [
                QdrantPoint(
                    id=str(p["id"]),
                    score=None,  # Scroll no tiene score
                    payload=p.get("payload", {}),
                )
                for p in points_data
            ]

            logger.debug("[Retrieval] ✅ Scroll completed | results=%d", len(points))

            return points

        except Exception as exc:
            logger.error(
                "[Retrieval] ❌ Error in Qdrant scroll | error=%s",
                exc,
                exc_info=True,
            )
            return []

    async def _generate_embedding(self, text: str) -> List[float]:
        """Genera embedding para texto usando Gemini."""
        try:
            if not GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY no está configurada")

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:embedContent"

            payload = {
                "model": f"models/{EMBEDDING_MODEL}",
                "content": {"parts": [{"text": text}]},
                "taskType": "RETRIEVAL_QUERY",  # Para queries
                "outputDimensionality": EMBEDDING_DIMENSIONS,
            }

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
            values = result.get("embedding", {}).get("values", [])

            # Normalizar si dims != 3072
            if EMBEDDING_DIMENSIONS != 3072:
                import numpy as np

                values_np = np.array(values)
                norm = np.linalg.norm(values_np)
                if norm > 0:
                    values = (values_np / norm).tolist()

            return values

        except Exception as exc:
            logger.error(
                "[Retrieval] ❌ Error generating embedding | error=%s",
                exc,
                exc_info=True,
            )
            raise

    # =========================================================================
    # UTILITIES
    # =========================================================================

    def _filter_by_filename_fuzzy(
        self, points: List[QdrantPoint], candidate_filenames: List[str]
    ) -> List[QdrantPoint]:
        """Filtra puntos por fuzzy match de filename."""
        if not candidate_filenames:
            return points

        matched = []
        for point in points:
            filename = point.payload.get("filename", "").lower()
            for candidate in candidate_filenames:
                candidate_lower = candidate.lower()
                # Fuzzy match simple: contiene o similar
                if candidate_lower in filename or filename in candidate_lower:
                    matched.append(point)
                    break

        return matched

    def _deduplicate_items(self, items: List[ContextItem]) -> List[ContextItem]:
        """Deduplica items por (filename, chunk_index)."""
        seen = set()
        unique = []

        for item in items:
            key = (item.filename, item.chunk_index)
            if key not in seen:
                seen.add(key)
                unique.append(item)

        return unique

    async def close(self):
        """Cierra el cliente HTTP."""
        await self.client.aclose()


# Singleton global
_retrieval_service: Optional[RetrievalService] = None


def get_retrieval_service() -> RetrievalService:
    """Obtiene la instancia singleton del servicio."""
    global _retrieval_service
    if _retrieval_service is None:
        _retrieval_service = RetrievalService()
    return _retrieval_service
