"""Qdrant integration helpers for the architect agent."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Iterable, List, Optional, Sequence

from libs.vectorstore.qdrant_store import DistanceMetric, QdrantVectorStore, VectorSpec
from qdrant_client import models

from .config import settings


logger = logging.getLogger(__name__)


class ArchitectureVectorStore:
    def __init__(self) -> None:
        self.store = QdrantVectorStore(
            url=settings.qdrant.url,
            api_key=settings.qdrant.api_key,
            timeout=settings.qdrant.timeout,
        )
        try:
            self._ensure_collection()
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(
                "⚠️  Skipping initial Qdrant collection check (will retry lazily) | error=%s",
                exc,
            )

    def _ensure_collection(self) -> None:
        collection_name = settings.qdrant.collection
        vector_name = settings.qdrant.vector_name
        expected_dim = settings.embedding.dimension
        recreate_collection = False

        if self.store.collection_exists(collection_name):
            try:
                info = self.store.client.get_collection(collection_name)
                vectors_config = getattr(info.config.params, "vectors", None)

                current_dim = None
                if hasattr(vectors_config, "size"):
                    current_dim = vectors_config.size
                elif hasattr(vectors_config, "configs"):
                    current_params = vectors_config.configs.get(vector_name)
                    if current_params is not None:
                        current_dim = current_params.size

                if current_dim is not None and current_dim != expected_dim:
                    logger.warning(
                        "Qdrant collection %s has dimension %s but %s is required. Recreating collection.",
                        collection_name,
                        current_dim,
                        expected_dim,
                    )
                    self.store.delete_collection(collection_name)
                    recreate_collection = True
                else:
                    return
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning(
                    "Failed to verify Qdrant collection %s (%s). Attempting to recreate it.",
                    collection_name,
                    exc,
                )
                recreate_collection = True

        if not self.store.collection_exists(collection_name) or recreate_collection:
            spec = VectorSpec(
                name=vector_name,
                size=expected_dim,
                metric=(
                    settings.qdrant.distance
                    if isinstance(settings.qdrant.distance, DistanceMetric)
                    else DistanceMetric.COSINE
                ),
                on_disk=False,
            )
            self.store.create_collection(
                collection_name=collection_name,
                vector_spec=spec,
                on_disk_payload=settings.qdrant.on_disk_payload,
            )
            logger.info(
                "Created Qdrant collection %s with dimension %s",
                collection_name,
                expected_dim,
            )

    def _ensure_collection_for_project(self, collection_name: str) -> None:
        """Ensure a project-specific collection exists in Qdrant."""
        vector_name = settings.qdrant.vector_name
        expected_dim = settings.embedding.dimension
        
        if self.store.collection_exists(collection_name):
            # Collection exists, verify dimension
            try:
                info = self.store.client.get_collection(collection_name)
                vectors_config = getattr(info.config.params, "vectors", None)
                
                current_dim = None
                if hasattr(vectors_config, "size"):
                    current_dim = vectors_config.size
                elif hasattr(vectors_config, "configs"):
                    current_params = vectors_config.configs.get(vector_name)
                    if current_params is not None:
                        current_dim = current_params.size
                
                if current_dim is not None and current_dim == expected_dim:
                    return  # Collection is valid
                
                logger.warning(
                    "Project collection %s has wrong dimension (%s vs %s). Recreating.",
                    collection_name,
                    current_dim,
                    expected_dim,
                )
                self.store.delete_collection(collection_name)
            except Exception as exc:
                logger.warning(
                    "Failed to verify project collection %s: %s. Recreating.",
                    collection_name,
                    exc,
                )
                try:
                    self.store.delete_collection(collection_name)
                except:
                    pass
        
        # Create collection
        spec = VectorSpec(
            name=vector_name,
            size=expected_dim,
            metric=(
                settings.qdrant.distance
                if isinstance(settings.qdrant.distance, DistanceMetric)
                else DistanceMetric.COSINE
            ),
            on_disk=False,
        )
        self.store.create_collection(
            collection_name=collection_name,
            vector_spec=spec,
            on_disk_payload=settings.qdrant.on_disk_payload,
        )
        logger.info(
            "✅ Created project collection %s with dimension %s",
            collection_name,
            expected_dim,
        )

    def index_chunks(
        self,
        document_id: uuid.UUID,
        session_id: uuid.UUID,
        project_id: str,
        version: int,
        title: str,
        summary: str,
        chunks: Iterable[Dict[str, Any]],
    ) -> List[str]:
        records: List[Dict[str, Any]] = []
        point_ids: List[str] = []
        for chunk in chunks:
            point_uuid = uuid.uuid5(document_id, str(chunk["index"]))
            point_id = str(point_uuid)
            point_ids.append(point_id)
            payload = {
                "document_id": str(document_id),
                "session_id": str(session_id),
                "project_id": project_id,
                "version": version,
                "title": title,
                "summary": summary,
                "chunk_index": chunk["index"],
                "content": chunk["content"],
            }
            records.append(
                {
                    "id": point_id,
                    "vector": chunk["embedding"],
                    "payload": payload,
                }
            )
        if records:
            self.store.upsert_records(
                collection_name=settings.qdrant.collection,
                records=records,
                vector_name=settings.qdrant.vector_name,
                id_field="id",
                vector_field="vector",
                payload_field="payload",
            )
        return point_ids

    def search(self, embedding: Sequence[float], top_k: int) -> List[Dict[str, Any]]:
        try:
            points = self.store.search(
                collection_name=settings.qdrant.collection,
                query_vector=embedding,
                vector_name=settings.qdrant.vector_name,
                limit=top_k,
                with_payload=True,
            )
        except Exception as exc:  # pragma: no cover - defensive
            message = str(exc)
            logger.warning(
                "Qdrant search failed for collection %s: %s",
                settings.qdrant.collection,
                message,
            )
            if "doesn't exist" in message or "not found" in message.lower():
                # Collection was deleted externally; recreate it on the fly.
                self._ensure_collection()
            return []
        results: List[Dict[str, Any]] = []
        for point in points:
            payload = point.payload or {}
            results.append(
                {
                    "id": point.id,
                    "score": float(point.score or 0.0),
                    "payload": payload,
                }
            )
        return results

    def get_conversation_messages(
        self,
        project_id: str,
        conversation_id: str,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all messages from a specific conversation from Qdrant.

        Args:
            project_id: The project ID to filter by
            conversation_id: The conversation ID to filter by (e.g., "{session_id}-architect")
            limit: Optional limit on number of messages to retrieve

        Returns:
            List of message payloads sorted by processed_at (chronological order)
        """
        try:
            # Use scroll to retrieve all messages matching the filter
            # Filter by project_id, conversation_id, and content_type="message"
            filter_conditions = models.Filter(
                must=[
                    models.FieldCondition(
                        key="project_id",
                        match=models.MatchValue(value=project_id),
                    ),
                    models.FieldCondition(
                        key="conversation_id",
                        match=models.MatchValue(value=conversation_id),
                    ),
                    models.FieldCondition(
                        key="content_type",
                        match=models.MatchValue(value="message"),
                    ),
                ]
            )

            # Use scroll API to retrieve all matching points
            scroll_result = self.store.client.scroll(
                collection_name=settings.qdrant.collection,
                scroll_filter=filter_conditions,
                limit=limit if limit else 1000,  # Default to 1000 if no limit
                with_payload=True,
                with_vectors=False,  # We don't need vectors, just payloads
            )

            messages = []
            for point in scroll_result[0]:  # scroll returns (points, next_page_offset)
                if point.payload:
                    messages.append(point.payload)

            # Sort by processed_at to maintain chronological order
            messages.sort(key=lambda m: m.get("processed_at", ""))

            logger.info(
                "✅ Retrieved %d conversation messages | project=%s | conversation=%s",
                len(messages),
                project_id,
                conversation_id,
            )

            return messages

        except Exception as exc:
            logger.error(
                "❌ Failed to retrieve conversation messages | project=%s | conversation=%s | error=%s",
                project_id,
                conversation_id,
                exc,
                exc_info=True,
            )
            return []

    def search_architecture_context(
        self,
        embedding: Sequence[float],
        project_id: str,
        top_k: int = 20,
        keywords: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for architecture-relevant context from documents and messages.

        Searches for content related to:
        - Architecture decisions
        - Technology stack
        - Database models
        - System components
        - Integration patterns

        Args:
            embedding: Query embedding vector
            project_id: The project ID to filter by
            top_k: Number of results to return
            keywords: Optional list of keywords to boost relevance (e.g., ["architecture", "stack", "database"])

        Returns:
            List of relevant context chunks sorted by relevance score
        """
        try:
            # Build filter for project_id
            filter_conditions = models.Filter(
                must=[
                    models.FieldCondition(
                        key="project_id",
                        match=models.MatchValue(value=project_id),
                    ),
                ]
            )

            # Perform semantic search with project filter
            points = self.store.search(
                collection_name=settings.qdrant.collection,
                query_vector=embedding,
                vector_name=settings.qdrant.vector_name,
                limit=top_k,
                query_filter=filter_conditions,
                with_payload=True,
            )

            results: List[Dict[str, Any]] = []
            for point in points:
                payload = point.payload or {}

                # Extract content from different payload structures
                content = (
                    payload.get("chunk_text")
                    or payload.get("content")
                    or payload.get("text")
                    or ""
                )

                # Calculate relevance boost based on keywords if provided
                relevance_boost = 0.0
                if keywords and content:
                    content_lower = content.lower()
                    for keyword in keywords:
                        if keyword.lower() in content_lower:
                            relevance_boost += 0.1  # Boost score by 0.1 for each keyword match

                base_score = float(point.score or 0.0)
                boosted_score = base_score + relevance_boost

                results.append(
                    {
                        "id": point.id,
                        "score": boosted_score,
                        "base_score": base_score,
                        "payload": payload,
                        "content": content,
                    }
                )

            # Re-sort by boosted score if keywords were provided
            if keywords:
                results.sort(key=lambda r: r["score"], reverse=True)

            logger.info(
                "✅ Retrieved %d architecture context chunks | project=%s | top_k=%d | keywords=%s",
                len(results),
                project_id,
                top_k,
                keywords,
            )

            return results

        except Exception as exc:
            logger.error(
                "❌ Failed to search architecture context | project=%s | error=%s",
                project_id,
                exc,
                exc_info=True,
            )
            return []


vector_store = ArchitectureVectorStore()
