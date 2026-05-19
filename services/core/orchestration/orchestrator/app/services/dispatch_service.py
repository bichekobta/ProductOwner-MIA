"""
Dispatch Service - Business logic for task routing and agent dispatch.

This service contains all the business logic that was previously in
endpoints/tasks.py. NO functionality changes - just reorganization.

Original location: endpoints/tasks.py lines 61-173
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..agent_client import AgentClient
from ..config_manager import ConfigurationManager
from ..context_aggregator import ContextAggregator
from ..handoff_manager import AgentPhase, HandoffManager
from ..session_manager import SessionManager

logger = logging.getLogger(__name__)

# Qdrant configuration
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
EMBEDDING_TASK_TYPE = "RETRIEVAL_QUERY"  # Para queries de búsqueda

# Default Atlassian configuration (can be overridden per session)
DEFAULT_PROJECT_KEY = os.getenv("DEFAULT_JIRA_PROJECT_KEY", "")
DEFAULT_SPACE_KEY = os.getenv("DEFAULT_CONFLUENCE_SPACE_KEY", "")

MINIO_BUCKET_PREFIX = os.getenv("MINIO_BUCKET_PREFIX", "proj-")
# Developer implementations can take a long time (code generation + uploads)
# Default timeout increased to 60 minutes unless overridden via env.
DEVELOPER_AGENT_TIMEOUT = float(os.getenv("DEVELOPER_AGENT_TIMEOUT", "3600.0"))
RECENT_DOCUMENT_PRIORITY_WINDOW_SECONDS = int(
    os.getenv("RECENT_DOCUMENT_PRIORITY_WINDOW_SECONDS", "600")
)
RECENT_DOCUMENT_PRIORITY_CHUNKS = int(
    os.getenv("RECENT_DOCUMENT_PRIORITY_CHUNKS", "2")
)


class DispatchService:
    """
    Service for handling task dispatch logic.

    This service encapsulates all the business logic for:
    - Normalizing task types
    - Getting agent configurations
    - Building execution context
    - Dispatching to agents
    - Storing interactions

    MAINTAINS EXACT same behavior as original code in tasks.py.
    """

    def __init__(
        self,
        config_manager: ConfigurationManager,
        context_aggregator: ContextAggregator,
        agent_client: AgentClient,
        session_manager: SessionManager,
        handoff_manager: HandoffManager,
    ):
        """Initialize dispatch service with dependencies."""
        self.config_manager = config_manager
        self.context_aggregator = context_aggregator
        self.agent_client = agent_client
        self.session_manager = session_manager
        self.handoff_manager = handoff_manager

    async def _retrieve_context_from_qdrant(
        self,
        project_id: str,
        query_text: str,
        top_k: int = 3,
        priority_documents: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves relevant context from Qdrant collection for a project.

        Args:
            project_id: ID del proyecto
            query_text: Texto de la query del usuario
            top_k: Número de resultados a retornar (default: 3)

        Returns:
            Lista de resultados con score, payload y contenido
        """
        try:
            priority_documents = priority_documents or []
            logger.info(
                "🔍 Starting Qdrant retrieval | project=%s | query_length=%d | top_k=%d | query=%s",
                project_id,
                len(query_text) if query_text else 0,
                top_k,
                query_text[:100] if query_text else "",
            )

            # Validar que haya query text (pero sin límite mínimo de caracteres)
            if not query_text or not query_text.strip():
                logger.warning("⚠️ Empty query text for retrieval")
                return []

            collection_name = f"project-{project_id}"
            logger.info("📦 Using collection | collection=%s", collection_name)

            # 🔥 SOLUCIÓN MEJORADA: Esperar a que la vectorización termine con reintentos inteligentes
            # Configuración de reintentos (ajustable por variable de entorno)
            # NOTA: Reducidos los valores por defecto para mejorar rendimiento en conversaciones nuevas
            # Si la colección no existe en el primer intento, es mejor continuar sin contexto
            # que esperar 75 segundos innecesariamente
            max_retries = int(
                os.getenv("QDRANT_RETRIEVAL_MAX_RETRIES", "3")
            )  # 3 reintentos = ~6s con backoff exponencial
            initial_retry_delay = float(
                os.getenv("QDRANT_RETRIEVAL_INITIAL_DELAY", "0.5")
            )  # Empezar con 0.5s
            max_retry_delay = float(
                os.getenv("QDRANT_RETRIEVAL_MAX_DELAY", "2.0")
            )  # Máximo 2s entre reintentos
            retry_delay = initial_retry_delay
            collection_ready = False
            baseline_points_count = (
                None  # Almacenar el conteo inicial para detectar nuevas adiciones
            )

            for attempt in range(max_retries):
                # Verificar si la colección existe
                async with httpx.AsyncClient(timeout=5.0) as check_client:
                    collection_check = await check_client.get(
                        f"{QDRANT_URL}/collections/{collection_name}"
                    )

                    if collection_check.status_code == 404:
                        # Colección no existe aún - esperar un poco y reintentar
                        if attempt < max_retries - 1:
                            logger.info(
                                "⏳ Collection does not exist yet, waiting for vectorization | collection=%s | attempt=%d/%d | waiting=%.1fs",
                                collection_name,
                                attempt + 1,
                                max_retries,
                                retry_delay,
                            )
                            await asyncio.sleep(retry_delay)
                            # Backoff exponencial con límite máximo
                            retry_delay = min(retry_delay * 1.5, max_retry_delay)
                            continue
                        else:
                            logger.warning(
                                "⚠️ Collection does not exist after %d attempts (~%.1fs) | collection=%s | Vectorization may still be in progress",
                                max_retries,
                                sum(
                                    [
                                        initial_retry_delay * (1.5**i)
                                        for i in range(max_retries)
                                    ]
                                ),
                                collection_name,
                            )
                            return []

                    # Si la colección existe, verificar si tiene puntos
                    if collection_check.status_code == 200:
                        collection_info = collection_check.json()
                        current_points_count = collection_info.get("result", {}).get(
                            "points_count", 0
                        )

                        # Primera vez: guardar el conteo baseline
                        if baseline_points_count is None:
                            baseline_points_count = current_points_count
                            logger.info(
                                "📊 Baseline points count established | collection=%s | baseline=%d",
                                collection_name,
                                baseline_points_count,
                            )

                        # Verificar si hay puntos (nuevos o existentes)
                        if current_points_count == 0:
                            # Colección existe pero está vacía - esperar un poco más
                            if attempt < max_retries - 1:
                                logger.info(
                                    "⏳ Collection exists but is empty, waiting for vectorization | collection=%s | attempt=%d/%d | waiting=%.1fs",
                                    collection_name,
                                    attempt + 1,
                                    max_retries,
                                    retry_delay,
                                )
                                await asyncio.sleep(retry_delay)
                                retry_delay = min(retry_delay * 1.5, max_retry_delay)
                                continue
                            else:
                                logger.warning(
                                    "⚠️ Collection exists but is empty after %d attempts (~%.1fs) | collection=%s | Vectorization may still be in progress",
                                    max_retries,
                                    sum(
                                        [
                                            initial_retry_delay * (1.5**i)
                                            for i in range(max_retries)
                                        ]
                                    ),
                                    collection_name,
                                )
                                return []

                        # 🆕 Detectar si se acaban de agregar nuevos puntos
                        elif current_points_count > baseline_points_count:
                            # ¡Nuevos puntos detectados! Esperar un poco más para asegurar que termine el upload batch
                            if (
                                attempt == 0
                                or (current_points_count - baseline_points_count) > 0
                            ):
                                logger.info(
                                    "🆕 New points detected! Waiting a bit more to ensure batch completion | collection=%s | baseline=%d | current=%d | new_points=%d | waiting=%.1fs",
                                    collection_name,
                                    baseline_points_count,
                                    current_points_count,
                                    current_points_count - baseline_points_count,
                                    retry_delay,
                                )
                                baseline_points_count = (
                                    current_points_count  # Actualizar baseline
                                )
                                await asyncio.sleep(
                                    retry_delay
                                )  # Esperar a que termine el batch completo
                                retry_delay = min(retry_delay * 1.5, max_retry_delay)

                                # Dar una última oportunidad para verificar si hay más puntos viniendo
                                if attempt < max_retries - 1:
                                    continue

                        # Si ya tenemos puntos, hacer un último chequeo para detectar vectorización tardía
                        # (documentos que se están procesando en paralelo)
                        if current_points_count > 0 and attempt < max_retries - 1:
                            # Esperar un momento más para ver si llegan más puntos
                            await asyncio.sleep(retry_delay)

                            # Verificar de nuevo si hay nuevos puntos
                            async with httpx.AsyncClient(timeout=5.0) as recheck_client:
                                recheck_response = await recheck_client.get(
                                    f"{QDRANT_URL}/collections/{collection_name}"
                                )
                                if recheck_response.status_code == 200:
                                    recheck_info = recheck_response.json()
                                    new_points_count = recheck_info.get(
                                        "result", {}
                                    ).get("points_count", 0)

                                    if new_points_count > current_points_count:
                                        logger.info(
                                            "🔄 Late vectorization detected! | collection=%s | previous=%d | current=%d | new_points=%d",
                                            collection_name,
                                            current_points_count,
                                            new_points_count,
                                            new_points_count - current_points_count,
                                        )
                                        # Actualizar el conteo y continuar esperando
                                        baseline_points_count = new_points_count
                                        continue

                        # Si ya tenemos puntos y no hay nuevos cambios, proceder
                        logger.info(
                            "✅ Collection ready | collection=%s | points_count=%d | attempts=%d",
                            collection_name,
                            current_points_count,
                            attempt + 1,
                        )
                        collection_ready = True
                        break  # Colección tiene contenido, continuar con la búsqueda

            # Solo continuar si la colección está lista
            if not collection_ready:
                logger.warning(
                    "⚠️ Collection not ready after %d retries | collection=%s | project=%s",
                    max_retries,
                    collection_name,
                    project_id,
                )
                return []

            # 1. Generar embedding para la query
            if not GEMINI_API_KEY:
                logger.warning(
                    "⚠️ GEMINI_API_KEY not configured, skipping Qdrant retrieval"
                )
                return []

            logger.info(
                "🧠 Generating embedding for query | query_preview=%s", query_text[:100]
            )

            embedding_url = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:batchEmbedContents"

            async with httpx.AsyncClient(timeout=10.0) as client:
                # Generar embedding
                embedding_request = {
                    "requests": [
                        {
                            "model": f"models/{EMBEDDING_MODEL}",
                            "content": {"parts": [{"text": query_text}]},
                            "taskType": EMBEDDING_TASK_TYPE,
                            "outputDimensionality": EMBEDDING_DIMENSIONS,
                        }
                    ]
                }

                embedding_response = await client.post(
                    embedding_url,
                    json=embedding_request,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": GEMINI_API_KEY,
                    },
                )
                embedding_response.raise_for_status()

                embedding_result = embedding_response.json()
                embeddings = embedding_result.get("embeddings", [])
                if not embeddings:
                    logger.warning("No embeddings generated for query")
                    return []

                query_vector = embeddings[0].get("values", [])
                if not query_vector:
                    logger.warning("Empty embedding vector")
                    return []

                # Normalizar el embedding
                if EMBEDDING_DIMENSIONS != 3072:
                    try:
                        import numpy as np

                        values_np = np.array(query_vector)
                        norm = np.linalg.norm(values_np)
                        if norm > 0:
                            query_vector = (values_np / norm).tolist()
                    except ImportError:
                        # Si numpy no está disponible, usar normalización manual
                        import math

                        norm = math.sqrt(sum(x * x for x in query_vector))
                        if norm > 0:
                            query_vector = [x / norm for x in query_vector]

                # 2. Buscar en Qdrant
                search_url = f"{QDRANT_URL}/collections/{collection_name}/points/search"
                logger.info(
                    "🔎 Searching Qdrant | collection=%s | url=%s | vector_dim=%d",
                    collection_name,
                    search_url,
                    len(query_vector),
                )

                search_payload = {
                    "vector": {"name": "default", "vector": query_vector},
                    "limit": top_k,
                    "with_payload": True,
                    "with_vector": False,
                }

                search_response = await client.post(search_url, json=search_payload)

                # Si la colección no existe, retornar lista vacía (no es error crítico)
                if search_response.status_code == 404:
                    logger.warning(
                        "⚠️ Collection does not exist yet | collection=%s | project=%s | This is normal if no documents have been vectorized yet",
                        collection_name,
                        project_id,
                    )
                    return []

                search_response.raise_for_status()
                search_result = search_response.json()

                # Log de la respuesta de Qdrant
                # La respuesta puede tener diferentes estructuras según la versión de Qdrant
                if isinstance(search_result, dict):
                    # Formato estándar: {"result": [{"id": ..., "score": ..., "payload": ...}]}
                    points = search_result.get("result", [])
                else:
                    # Formato alternativo: la respuesta es directamente la lista de puntos
                    points = search_result if isinstance(search_result, list) else []

                points_count = len(points)
                logger.info(
                    "📊 Qdrant search response | collection=%s | points_found=%d",
                    collection_name,
                    points_count,
                )

                # 3. Procesar resultados
                results = [
                    self._build_context_item_from_point(point) for point in points
                ]

                logger.info(
                    "✅ Retrieved %d context items from Qdrant | collection=%s | query_length=%d",
                    len(results),
                    collection_name,
                    len(query_text),
                )

                boosted_items: List[Dict[str, Any]] = []
                if priority_documents:
                    boosted_items = await self._inject_priority_documents(
                        client=client,
                        collection_name=collection_name,
                        priority_documents=priority_documents,
                        existing_results=results,
                    )

                if boosted_items:
                    logger.info(
                        "📎 Injecting %d priority document chunks | collection=%s",
                        len(boosted_items),
                        collection_name,
                    )
                    combined_items = boosted_items + results
                    max_results = top_k + len(boosted_items)
                else:
                    combined_items = results
                    max_results = top_k

                combined_items = self._deduplicate_context_items(combined_items)

                return combined_items[:max_results]

        except httpx.HTTPStatusError as exc:
            collection_name = f"project-{project_id}"  # Definir para logging
            if exc.response.status_code == 404:
                # Colección no existe aún - no es error crítico
                logger.warning(
                    "⚠️ Collection not found (404) | collection=%s | project=%s | This is normal if no documents have been vectorized yet",
                    collection_name,
                    project_id,
                )
                return []
            logger.error(
                "❌ HTTP error retrieving context from Qdrant | collection=%s | status=%d | error=%s",
                collection_name,
                exc.response.status_code,
                exc.response.text[:200] if exc.response.text else "No details",
            )
            return []
        except Exception as exc:
            collection_name = f"project-{project_id}"  # Definir para logging
            logger.error(
                "❌ Error retrieving context from Qdrant | collection=%s | project=%s | error=%s | error_type=%s",
                collection_name,
                project_id,
                str(exc),
                type(exc).__name__,
                exc_info=True,
            )
            return []

    @staticmethod
    def _build_context_item_from_point(
        point: Dict[str, Any], default_score: float = 0.0
    ) -> Dict[str, Any]:
        payload = point.get("payload", {}) if isinstance(point, dict) else {}
        score = point.get("score", default_score) if isinstance(point, dict) else default_score

        metadata = {
            "chunk_index": payload.get("chunk_index"),
            "total_chunks": payload.get("total_chunks"),
            "processed_at": payload.get("processed_at"),
        }

        if payload.get("filename"):
            metadata["filename"] = payload.get("filename")
        if payload.get("content_type"):
            metadata["content_type"] = payload.get("content_type")
        if payload.get("storage_key"):
            metadata["storage_key"] = payload.get("storage_key")

        return {
            "score": float(score),
            "content": payload.get("chunk_text", ""),
            "role": payload.get("role", "unknown"),
            "agent": payload.get("agent"),
            "conversation_id": payload.get("conversation_id"),
            "session_id": payload.get("session_id"),
            "source": payload.get("source", "unknown"),
            "metadata": metadata,
        }

    async def _inject_priority_documents(
        self,
        client: httpx.AsyncClient,
        collection_name: str,
        priority_documents: List[Dict[str, Any]],
        existing_results: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        if not priority_documents:
            return []

        existing_keys = {
            self._context_item_key(item) for item in existing_results or []
        }
        boosted_items: List[Dict[str, Any]] = []

        for document in priority_documents:
            filename = document.get("filename")
            if not filename:
                continue

            try:
                document_chunks = await self._fetch_priority_document_chunks(
                    client=client,
                    collection_name=collection_name,
                    document=document,
                )
            except Exception as exc:
                logger.warning(
                    "⚠️ Failed to fetch priority document chunks | collection=%s | filename=%s | error=%s",
                    collection_name,
                    filename,
                    exc,
                )
                continue

            if not document_chunks:
                continue

            included_any = False
            for chunk in document_chunks:
                key = self._context_item_key(chunk)
                if key in existing_keys:
                    continue
                metadata = chunk.setdefault("metadata", {})
                metadata["priority_reason"] = "recent_document_upload"
                metadata["priority_filename"] = filename
                metadata["priority_uploaded_at"] = document.get("uploaded_at")
                if document.get("storage_key"):
                    metadata["priority_storage_key"] = document.get("storage_key")

                boosted_items.append(chunk)
                existing_keys.add(key)
                included_any = True

            if included_any:
                logger.info(
                    "📌 Priority document injected | collection=%s | filename=%s | chunks=%d",
                    collection_name,
                    filename,
                    len([c for c in boosted_items if c.get("metadata", {}).get("priority_filename") == filename]),
                )

        return boosted_items

    async def _fetch_priority_document_chunks(
        self,
        client: httpx.AsyncClient,
        collection_name: str,
        document: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        filename = document.get("filename")
        if not filename:
            return []

        scroll_url = f"{QDRANT_URL}/collections/{collection_name}/points/scroll"
        payload = {
            "filter": {
                "must": [
                    {
                        "key": "filename",
                        "match": {"value": filename},
                    }
                ]
            },
            "limit": RECENT_DOCUMENT_PRIORITY_CHUNKS,
            "with_payload": True,
            "with_vector": False,
        }

        response = await client.post(scroll_url, json=payload)

        if response.status_code == 404:
            logger.warning(
                "⚠️ Priority scroll failed because collection was not found | collection=%s",
                collection_name,
            )
            return []

        response.raise_for_status()
        scroll_result = response.json()
        if isinstance(scroll_result, dict):
            result_section = scroll_result.get("result", {})
            points = result_section.get("points") or result_section.get("items") or []
        elif isinstance(scroll_result, list):
            points = scroll_result
        else:
            points = []

        chunks: List[Dict[str, Any]] = []
        for point in points[:RECENT_DOCUMENT_PRIORITY_CHUNKS]:
            chunk_data = self._build_context_item_from_point(point, default_score=1.0)
            chunk_data["metadata"]["injected_via"] = "priority_scroll"
            chunks.append(chunk_data)

        return chunks

    @staticmethod
    def _context_item_key(item: Dict[str, Any]) -> tuple:
        metadata = item.get("metadata", {}) if isinstance(item, dict) else {}
        return (
            item.get("source"),
            metadata.get("filename"),
            metadata.get("chunk_index"),
            metadata.get("storage_key"),
            item.get("content"),
        )

    def _deduplicate_context_items(
        self, items: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        seen = set()
        deduped: List[Dict[str, Any]] = []
        for item in items:
            key = self._context_item_key(item)
            if key in seen:
                continue
            deduped.append(item)
            seen.add(key)
        return deduped

    def _get_priority_documents_from_context(
        self, session_ctx: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        if not isinstance(session_ctx, dict):
            return []

        documents = session_ctx.get("recent_user_documents")
        if not isinstance(documents, list):
            return []

        now = datetime.utcnow()
        eligible_docs: List[Tuple[datetime, Dict[str, Any]]] = []
        for document in documents:
            if not isinstance(document, dict):
                continue
            if document.get("consumed"):
                continue
            uploaded_at = document.get("uploaded_at")
            uploaded_dt = self._parse_iso_datetime(uploaded_at)
            if not uploaded_dt:
                continue
            if (now - uploaded_dt).total_seconds() > RECENT_DOCUMENT_PRIORITY_WINDOW_SECONDS:
                continue
            eligible_docs.append((uploaded_dt, document))

        # Ordenar por fecha (más recientes primero) y limitar a 3
        eligible_docs.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in eligible_docs[:3]]

    async def _mark_documents_consumed(
        self,
        session_id: str,
        session_ctx: Dict[str, Any],
        filenames: List[str],
    ) -> None:
        if not filenames:
            return
        documents = session_ctx.get("recent_user_documents")
        if not isinstance(documents, list):
            return

        filenames_set = {name for name in filenames if name}
        if not filenames_set:
            return

        updated = False
        now_iso = datetime.utcnow().isoformat()
        for document in documents:
            if not isinstance(document, dict):
                continue
            if document.get("filename") in filenames_set and not document.get("consumed"):
                document["consumed"] = True
                document["consumed_at"] = now_iso
                updated = True

        if not updated:
            return

        session_ctx["recent_user_documents"] = documents
        try:
            await self.session_manager.update_context(
                session_id,
                {"recent_user_documents": documents},
            )
        except Exception as exc:
            logger.warning(
                "⚠️ Failed to mark documents as consumed | session=%s | files=%s | error=%s",
                session_id,
                list(filenames_set),
                exc,
            )

    @staticmethod
    def _parse_iso_datetime(value: Any) -> Optional[datetime]:
        if not isinstance(value, str):
            return None
        normalized = value
        if value.endswith("Z"):
            normalized = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None

    @staticmethod
    def _extract_priority_filenames(
        context_items: List[Dict[str, Any]]
    ) -> List[str]:
        filenames: List[str] = []
        for item in context_items or []:
            metadata = item.get("metadata", {})
            if (
                isinstance(metadata, dict)
                and metadata.get("priority_reason") == "recent_document_upload"
            ):
                filename = metadata.get("priority_filename") or metadata.get("filename")
                if filename:
                    filenames.append(filename)
        return filenames

    @staticmethod
    def _normalize_retrieved_context_items(
        context_items: Optional[List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """
        Asegura que cada item tenga el campo legacy `content` y `source`
        para los agentes que aún lo esperan.
        """
        normalized: List[Dict[str, Any]] = []
        for raw_item in context_items or []:
            if not isinstance(raw_item, dict):
                continue

            item = dict(raw_item)
            metadata = item.get("metadata")
            if not isinstance(metadata, dict):
                metadata = {}
            item["metadata"] = metadata

            chunk_text = raw_item.get("chunk_text")
            content = raw_item.get("content")
            text_value = ""

            if isinstance(content, str) and content.strip():
                text_value = content
            elif isinstance(chunk_text, str) and chunk_text.strip():
                text_value = chunk_text
            elif isinstance(metadata.get("chunk_text"), str):
                text_value = metadata["chunk_text"]

            item["content"] = text_value

            source = raw_item.get("source") or raw_item.get("source_type")
            if not source:
                source = metadata.get("source") or metadata.get("source_type")
            if source:
                item["source"] = source

            normalized.append(item)

        return normalized

    async def owner_conversation(
        self,
        session_id: str,
        message: str,
        backlog_info: Optional[Dict[str, Any]] = None,
        retrieved_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Delegate a conversational turn to the owner agent."""

        project_context: Dict[str, Any] = {}
        retrieved_context_items: List[Dict[str, Any]] = []

        try:
            session = await self.session_manager.get_session(session_id)
            session_ctx = session.context if isinstance(session.context, dict) else {}
            priority_documents = self._get_priority_documents_from_context(session_ctx)

            # Extract Atlassian configuration for Owner Agent
            # Use session config if available, otherwise fall back to environment defaults
            atlassian_config = session_ctx.get("atlassian", {})
            space_key = atlassian_config.get("space_key") or DEFAULT_SPACE_KEY
            project_key = atlassian_config.get("project_key") or DEFAULT_PROJECT_KEY

            # Obtener project_id para retrieval de contexto
            project_id = (
                str(session.project_id) if hasattr(session, "project_id") else None
            )

            logger.info(
                "🔍 Attempting context retrieval | session=%s | project_id=%s | message_length=%d",
                session_id,
                project_id,
                len(message) if message else 0,
            )

            # 🔥 Usar retrieved_context del RobustContextService si está disponible
            # Si no, hacer fallback al retrieval antiguo
            if retrieved_context and retrieved_context.get("total_items", 0) > 0:
                logger.info(
                    "✅ Using robust context from RobustContextService | items=%d",
                    retrieved_context.get("total_items", 0),
                )
                retrieved_context_items = retrieved_context.get("retrieved_context", [])
            elif project_id:
                # Fallback al método antiguo
                try:
                    logger.info(
                        "⚠️ No robust context available, using legacy retrieval | session=%s | project=%s",
                        session_id,
                        project_id,
                    )
                    retrieved_context_items = await self._retrieve_context_from_qdrant(
                        project_id=project_id,
                        query_text=message,
                        top_k=3,
                        priority_documents=priority_documents,
                    )
                    logger.info(
                        "📥 Retrieval completed | session=%s | project=%s | items_retrieved=%d",
                        session_id,
                        project_id,
                        len(retrieved_context_items) if retrieved_context_items else 0,
                    )
                    if retrieved_context_items:
                        logger.info(
                            "✅ Retrieved %d context items for owner conversation | session=%s | project=%s",
                            len(retrieved_context_items),
                            session_id,
                            project_id,
                        )
                    else:
                        logger.warning(
                            "⚠️ No context retrieved (empty result) | session=%s | project=%s",
                            session_id,
                            project_id,
                        )
                except Exception as exc:
                    logger.error(
                        "❌ Failed to retrieve context from Qdrant | session=%s | project=%s | error=%s | error_type=%s",
                        session_id,
                        project_id,
                        str(exc),
                        type(exc).__name__,
                        exc_info=True,
                    )
            else:
                logger.warning(
                    "⚠️ No project_id available for retrieval | session=%s | session_has_project_id=%s",
                    session_id,
                    hasattr(session, "project_id"),
                )

            priority_hits = self._extract_priority_filenames(retrieved_context_items)
            if priority_hits:
                await self._mark_documents_consumed(
                    session_id=session_id,
                    session_ctx=session_ctx,
                    filenames=priority_hits,
                )

            retrieved_context_items = self._normalize_retrieved_context_items(
                retrieved_context_items
            )

            # Determinar si hay contexto relevante de documentos (no solo mensajes)
            has_document_context = False
            document_sources = []
            if retrieved_context_items:
                for item in retrieved_context_items:
                    source = item.get("source", "")
                    metadata = item.get("metadata", {})
                    filename = metadata.get("filename", "")
                    # Si tiene filename o source indica documento, es contexto de documento
                    if filename or source in [
                        "document",
                        "project_creation",
                        "file_upload",
                        "unknown",
                    ]:
                        has_document_context = True
                        document_sources.append(filename or source)

            if has_document_context:
                logger.info(
                    "DOCUMENT CONTEXT DETECTED | session=%s | priority=HIGH | sources=%s",
                    session_id,
                    document_sources,
                )
            else:
                logger.debug(
                    "💬 Only conversation context | session=%s | priority=NORMAL",
                    session_id,
                )

            project_context = {
                "project_name": session.project_name,
                "session_context": session_ctx,
                "current_phase": session.current_phase,
                "space_key": space_key,
                "project_key": project_key,
                "retrieved_context": retrieved_context_items,  # Agregar contexto recuperado
                "has_document_context": has_document_context,  # FLAG: indica si hay contexto de documentos
                "context_priority": "high"
                if has_document_context
                else "normal",  # NIVEL: high cuando hay docs
            }

            # Log warning if configuration is missing
            if not space_key or not project_key:
                logger.warning(
                    "⚠️  Missing Atlassian config for Owner Agent | session=%s | space_key=%s | project_key=%s",
                    session_id,
                    space_key,
                    project_key,
                )
            else:
                logger.info(
                    "✅ Atlassian config available for Owner Agent | session=%s | space_key=%s | project_key=%s",
                    session_id,
                    space_key,
                    project_key,
                )
        except Exception as exc:  # pragma: no cover - defensive logging
            logger.warning(
                "Unable to enrich owner conversation with session context | session=%s | %s",
                session_id,
                exc,
            )

        logger.info(
            "Forwarding message to owner agent | session=%s | message_length=%s | context_items=%d",
            session_id,
            len(message),
            len(retrieved_context_items),
        )

        # Log completo del project_context que se envía al owner agent
        logger.info(
            "📤 Sending project_context to owner agent | session=%s | project_context_keys=%s | retrieved_context_count=%d",
            session_id,
            list(project_context.keys()),
            len(retrieved_context_items),
        )

        if retrieved_context_items:
            logger.info(
                "📋 Retrieved context details | session=%s | items=%s",
                session_id,
                [
                    {
                        "score": item.get("score"),
                        "source": item.get("source"),
                        "role": item.get("role"),
                        "content_preview": item.get("content", "")[:100] + "..."
                        if len(item.get("content", "")) > 100
                        else item.get("content", ""),
                    }
                    for item in retrieved_context_items
                ],
            )
        else:
            logger.debug("No retrieved context available | session=%s", session_id)

        # El propietario puede tardar más que cualquier límite artificial cuando compone
        # backlog grande. Se elimina el timeout para evitar abortar generación.
        calculated_timeout = None
        logger.info(
            "⏱️  Owner timeout disabled | session=%s | allowing agent to finish without dispatcher cutoff",
            session_id,
        )

        response = await self.agent_client.owner_conversation(
            session_id=session_id,
            message=message,
            project_context=project_context,
            timeout=calculated_timeout,
        )
        return response

    async def architect_conversation(
        self, session_id: str, message: str, retrieved_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Delegate a conversational turn to the architect agent."""

        project_context: Dict[str, Any] = {}
        retrieved_context_items: List[Dict[str, Any]] = []

        try:
            session = await self.session_manager.get_session(session_id)
            session_ctx = session.context if isinstance(session.context, dict) else {}
            owner_deliverables = (
                session_ctx.get("owner_deliverables")
                if isinstance(session_ctx, dict)
                else {}
            )
            priority_documents = self._get_priority_documents_from_context(session_ctx)

            # Extract Atlassian configuration for Confluence integration
            # Use session config if available, otherwise fall back to environment defaults
            atlassian_config = session_ctx.get("atlassian", {})
            space_key = atlassian_config.get("space_key") or DEFAULT_SPACE_KEY
            project_key = atlassian_config.get("project_key") or DEFAULT_PROJECT_KEY

            # Extract project_id from session
            project_id = getattr(session, "project_id", None) or session_id

            # 🔥 Usar retrieved_context del RobustContextService si está disponible
            # Si no, hacer fallback al retrieval antiguo
            if retrieved_context and retrieved_context.get("total_items", 0) > 0:
                logger.info(
                    "✅ Using robust context from RobustContextService | items=%d",
                    retrieved_context.get("total_items", 0),
                )
                retrieved_context_items = retrieved_context.get("retrieved_context", [])
            elif project_id:
                # Fallback al método antiguo
                try:
                    logger.info(
                        "⚠️ No robust context available, using legacy retrieval | session=%s | project=%s",
                        session_id,
                        project_id,
                    )
                    retrieved_context_items = await self._retrieve_context_from_qdrant(
                        project_id=str(project_id),
                        query_text=message,
                        top_k=3,
                        priority_documents=priority_documents,
                    )
                    logger.info(
                        "📥 Retrieval completed | session=%s | project=%s | items_retrieved=%d",
                        session_id,
                        project_id,
                        len(retrieved_context_items) if retrieved_context_items else 0,
                    )
                    if retrieved_context_items:
                        logger.info(
                            "✅ Retrieved %d context items for architect conversation | session=%s | project=%s",
                            len(retrieved_context_items),
                            session_id,
                            project_id,
                        )
                    else:
                        logger.warning(
                            "⚠️ No context retrieved (empty result) | session=%s | project=%s",
                            session_id,
                            project_id,
                        )
                except Exception as exc:
                    logger.error(
                        "❌ Failed to retrieve context from Qdrant | session=%s | project=%s | error=%s | error_type=%s",
                        session_id,
                        project_id,
                        str(exc),
                        type(exc).__name__,
                        exc_info=True,
                    )
            priority_hits = self._extract_priority_filenames(retrieved_context_items)
            if priority_hits:
                await self._mark_documents_consumed(
                    session_id=session_id,
                    session_ctx=session_ctx,
                    filenames=priority_hits,
                )

            retrieved_context_items = self._normalize_retrieved_context_items(
                retrieved_context_items
            )

            # Determinar si hay contexto relevante de documentos (no solo mensajes)
            has_document_context = False
            document_sources = []
            if retrieved_context_items:
                for item in retrieved_context_items:
                    source = item.get("source", "")
                    metadata = item.get("metadata", {})
                    filename = metadata.get("filename", "")
                    # Si tiene filename o source indica documento, es contexto de documento
                    if filename or source in [
                        "document",
                        "project_creation",
                        "file_upload",
                        "unknown",
                    ]:
                        has_document_context = True
                        document_sources.append(filename or source)

            if has_document_context:
                logger.info(
                    "🎯 DOCUMENT CONTEXT DETECTED (Architect) | session=%s | priority=HIGH | sources=%s",
                    session_id,
                    document_sources,
                )
            else:
                logger.debug(
                    "💬 Only conversation context (Architect) | session=%s | priority=NORMAL",
                    session_id,
                )

            project_context = {
                "project_id": str(project_id),
                "project_name": session.project_name,
                "session_context": session_ctx,
                "current_phase": session.current_phase,
                "owner_deliverables": owner_deliverables or {},
                "space_key": space_key,
                "project_key": project_key,
                "retrieved_context": retrieved_context_items,  # Agregar contexto recuperado
                "has_document_context": has_document_context,  # FLAG: indica si hay contexto de documentos
                "context_priority": "high"
                if has_document_context
                else "normal",  # NIVEL: high cuando hay docs
            }

            # Log warning if space_key is missing (architect won't be able to upload to Confluence)
            if not space_key:
                logger.warning(
                    "⚠️  No space_key in session context | session=%s | Confluence upload will be skipped",
                    session_id,
                )
            else:
                logger.info(
                    "✅ Atlassian config available | session=%s | space_key=%s | project_key=%s",
                    session_id,
                    space_key,
                    project_key,
                )

        except Exception as exc:  # pragma: no cover - defensive logging
            logger.warning(
                "Unable to enrich architect conversation with session context | session=%s | %s",
                session_id,
                exc,
            )

        logger.info(
            "Forwarding message to architect agent | session=%s | message_length=%s | context_items=%d",
            session_id,
            len(message),
            len(retrieved_context_items),
        )

        # Log completo del project_context que se envía al architect agent
        logger.info(
            "📤 Sending project_context to architect agent | session=%s | project_context_keys=%s | retrieved_context_count=%d",
            session_id,
            list(project_context.keys()),
            len(retrieved_context_items),
        )

        if retrieved_context_items:
            context_details = []
            for item in retrieved_context_items:
                if not isinstance(item, dict):
                    continue
                content = item.get("content") or ""
                preview = content[:100] + "..." if len(content) > 100 else content
                context_details.append(
                    {
                        "score": item.get("score"),
                        "source": item.get("source"),
                        "role": item.get("role"),
                        "content_preview": preview,
                    }
                )

            logger.info(
                "📋 Retrieved context details for architect | session=%s | items=%s",
                session_id,
                context_details,
            )
        else:
            logger.debug(
                "No retrieved context available for architect | session=%s", session_id
            )

        # CRÍTICO: Usar timeout de 300s (5 min) para architect-agent
        # Esto permite tiempo suficiente para generación de diagramas y respuestas del LLM
        architect_timeout = 300.0

        response = await self.agent_client.architect_conversation(
            session_id=session_id,
            message=message,
            project_context=project_context,
            timeout=architect_timeout,
        )
        return response

    async def dispatch_task(
        self,
        task_type: str,
        payload: Dict[str, Any],
        correlation_id: str = None,
        session_id: str = None,
    ) -> Dict[str, Any]:
        """
        Dispatch task to appropriate agent with configuration and context.

        This is EXACT replica of business logic from endpoints/tasks.py lines 61-173.
        NO logic changes - just extracted to service layer.

        Args:
            task_type: Type of task (architecture, ownership, development)
            payload: Task payload with prompt and parameters
            correlation_id: Optional correlation ID for tracking
            session_id: Optional session ID for context

        Returns:
            Dictionary with:
                - success: bool
                - task_id: str
                - agent: str
                - result: Any (if success)
                - error: str (if failure)
        """
        try:
            # 1. Normalize task type
            agent_type = self._normalize_agent_type(task_type)

            # 2. Get agent configuration (local - no HTTP call)
            try:
                agent_config = self.config_manager.get_agent_config(agent_type)
                logger.debug(
                    f"Loaded config for {agent_type}: {agent_config.get('model', 'unknown')}"
                )
            except Exception as e:
                logger.warning(
                    f"Config error for {agent_type}: {str(e)}, using fallback"
                )
                agent_config = {
                    "model": "gpt-4",
                    "temperature": 0.3,
                    "max_tokens": 1000,
                }

            # 3. Get task context (local HTTP to data services + session context)
            # Use session_id as task_id for conversation continuity
            task_id = (
                session_id
                or correlation_id
                or f"task-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            )

            # Get session context if session_id provided
            session_context = {}
            session_project_id: str | None = None
            if session_id:
                try:
                    session_data = await self.session_manager.get_session(session_id)

                    # Extraer Atlassian config del session context
                    # Use session config if available, otherwise fall back to environment defaults
                    atlassian_config = session_data.context.get("atlassian", {})

                    if hasattr(session_data, "project_id") and session_data.project_id:
                        session_project_id = str(session_data.project_id)

                    # Get user_id from session if available
                    session_user_id = None
                    if hasattr(session_data, "user_id") and session_data.user_id:
                        session_user_id = str(session_data.user_id)

                    session_context = {
                        "session_id": session_data.session_id,
                        "project_name": session_data.project_name,
                        "project_key": atlassian_config.get("project_key")
                        or DEFAULT_PROJECT_KEY,
                        "space_key": atlassian_config.get("space_key")
                        or DEFAULT_SPACE_KEY,
                        "current_phase": session_data.current_phase,
                        "session_context": session_data.context,
                    }
                    if session_project_id:
                        session_context["project_id"] = session_project_id
                        session_context["minio_bucket"] = (
                            f"{MINIO_BUCKET_PREFIX}{session_project_id}"
                        )
                    if session_user_id:
                        session_context["user_id"] = session_user_id
                    logger.debug(f"Retrieved session context for {session_id}")
                except Exception as e:
                    logger.warning(f"Session context error for {session_id}: {str(e)}")

            try:
                context = await self.context_aggregator.get_context(task_id)
                # Merge session context into regular context
                context.update(session_context)
                logger.debug(f"Retrieved context for task {task_id}")
            except Exception as e:
                logger.warning(
                    f"Context error for {task_id}: {str(e)}, using empty context"
                )
                context = {
                    "task_id": task_id,
                    "interactions": {},
                    "vector_snippets": [],
                    "structured_records": [],
                }
                # Still include session context even if task context fails
                context.update(session_context)

            # 4. Prepare handoff-aware context if session_id provided
            if session_id:
                try:
                    # Add handoff information to context
                    phase_info = self.handoff_manager.get_phase_info(
                        AgentPhase(agent_type)
                    )
                    context["current_phase_info"] = phase_info

                    # Add next phase requirements if not the final phase
                    if agent_type == "owner":
                        next_phase_info = self.handoff_manager.get_phase_info(
                            AgentPhase.ARCHITECT
                        )
                        context["next_phase_requirements"] = next_phase_info
                    elif agent_type == "architect":
                        next_phase_info = self.handoff_manager.get_phase_info(
                            AgentPhase.DEVELOPER
                        )
                        context["next_phase_requirements"] = next_phase_info

                    logger.debug(f"Added handoff context for {agent_type} phase")
                except Exception as e:
                    logger.warning(f"Failed to add handoff context: {str(e)}")

            # 4.5. Build ProjectContext for Architect Agent if needed
            if agent_type == "architect" and session_id:
                try:
                    # Get session data (already retrieved in line 109, but get again for safety)
                    session_data = await self.session_manager.get_session(session_id)

                    # Safely extract context data
                    context_data = session_data.context or {}
                    owner_deliverables = context_data.get("owner_deliverables", {})

                    # Extract project_id with fallback
                    project_id = (
                        str(session_data.project_id)
                        if hasattr(session_data, "project_id")
                        else session_id
                    )

                    # Build ProjectContext with all fallbacks
                    project_context = {
                        "id": project_id,
                        "name": session_data.project_name or "Untitled Project",
                        "code": context_data.get("code", ""),
                        "summary": context_data.get("summary", ""),
                        "domain": context_data.get("domain", ""),
                        "goals": owner_deliverables.get("goals", []),
                        "constraints": owner_deliverables.get("constraints", []),
                        "functional_requirements": owner_deliverables.get(
                            "functional_requirements", []
                        ),
                        "non_functional_requirements": owner_deliverables.get(
                            "non_functional_requirements", []
                        ),
                        "stakeholders": owner_deliverables.get("stakeholders", []),
                        "tech_preferences": owner_deliverables.get(
                            "tech_preferences", []
                        ),
                        "risks": owner_deliverables.get("risks", []),
                        "repository_overview": context_data.get(
                            "repository_overview", ""
                        ),
                        "environment_notes": context_data.get("environment_notes", ""),
                        "minio_bucket": f"proj-{project_id}",
                        "qdrant_collection": "architect_docs",
                        "qdrant_vector_name": "architect-doc",
                    }

                    # Add to context so Architect can resolve it
                    context["project"] = project_context

                    logger.info(f"✅ Built ProjectContext for architect: {project_id}")
                    logger.debug(f"   Project name: {project_context['name']}")
                    logger.debug(f"   Domain: {project_context['domain']}")

                except Exception as e:
                    logger.warning(
                        f"⚠️  Failed to build ProjectContext for architect: {str(e)}"
                    )
                    logger.warning(
                        "   Architect agent may fail without project context"
                    )
                    # Don't raise - let Architect fail with its own clear error message

            # 5. Dispatch to agent
            # Add correlation_id and session_id to payload for agent
            enhanced_payload = dict(payload)
            enhanced_payload["correlation_id"] = correlation_id
            if session_id:
                enhanced_payload["session_id"] = session_id
            if session_project_id:
                enhanced_payload.setdefault("project_id", session_project_id)
                enhanced_payload.setdefault(
                    "minio_bucket", f"{MINIO_BUCKET_PREFIX}{session_project_id}"
                )

            # Set timeout based on agent type
            # Architect needs more time for diagram generation and LLM calls
            # Developer needs more time for code generation
            if agent_type == "developer":
                timeout = DEVELOPER_AGENT_TIMEOUT
            elif agent_type == "architect":
                timeout = 300.0  # Aumentado a 300s (5 min) para dar tiempo a generación de diagramas y respuestas del LLM
            else:
                timeout = 90.0

            result = await self.agent_client.dispatch_to_agent(
                agent_type=agent_type,
                payload=enhanced_payload,
                config=agent_config,
                context=context,
                timeout=timeout,
            )

            # 6. Store interaction in storage service (after successful dispatch)
            try:
                # Prepare messages for storage
                interaction_messages = [
                    {
                        "role": "user",
                        "content": str(
                            enhanced_payload.get("prompt", enhanced_payload)
                        ),
                    },
                    {"role": "assistant", "content": str(result.get("result", {}))},
                ]

                # Store in PostgreSQL via Storage Service
                await self.context_aggregator._store_interactions(
                    task_id=task_id, messages=interaction_messages
                )
                logger.info(f"✅ Interaction stored for task {task_id}")

            except Exception as storage_error:
                # Don't fail the request if storage fails - just log it
                logger.warning(
                    f"⚠️ Failed to store interaction for {task_id}: {str(storage_error)}"
                )

            # Return standardized result
            return {
                "success": result["success"],
                "task_id": task_id,
                "agent": agent_type,
                "result": result.get("result"),
                "error": result.get("error"),
            }

        except Exception as e:
            logger.error(f"❌ Dispatch failed: {str(e)}")
            return {
                "success": False,
                "task_id": correlation_id or "unknown",
                "agent": "unknown",
                "result": None,
                "error": str(e),
            }

    def _normalize_agent_type(self, task_type: str) -> str:
        """
        Normalize task type to agent type.

        This is EXACT replica of original function from tasks.py lines 203-224.
        NO logic changes - just moved to service class.

        Args:
            task_type: Task type string (e.g., "architecture", "architect")

        Returns:
            Normalized agent type (e.g., "architect", "owner", "developer")
        """
        mapping = {
            "architecture": "architect",
            "ownership": "owner",
            "development": "developer",
            "architect": "architect",
            "owner": "owner",
            "developer": "developer",
            "pm": "owner",  # ✅ Map PMO to Owner agent
        }
        return mapping.get(task_type.lower(), "developer")
