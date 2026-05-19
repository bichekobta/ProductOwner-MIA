"""Context Aggregator - consolidated from context-manager."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class ContextAggregator:
    """Aggregates context from vector and storage services."""

    def __init__(self, vector_service_url: str, storage_service_url: str):
        """Initialize context aggregator."""
        self.vector_service_url = vector_service_url.rstrip("/")
        self.storage_service_url = storage_service_url.rstrip("/")

    async def get_context(self, task_id: str) -> Dict[str, Any]:
        """Retrieve context for a task from multiple sources."""
        if not task_id:
            raise ValueError("task_id is required")

        logger.info(f"Retrieving context for task: {task_id}")

        # Get interaction history from storage service
        try:
            interactions = await self._get_interactions(task_id)
            logger.info(f"SUCCESS: Interactions completed for {task_id}")
        except Exception as e:
            logger.error(f"ERROR in _get_interactions: {str(e)}")
            interactions = {"session_id": task_id, "messages": [], "error": str(e)}

        # Get vector context - NOW WORKING!
        try:
            vector_snippets = await self._get_vector_context(task_id)
            logger.info(
                f"SUCCESS: Vector context completed with {len(vector_snippets)} results"
            )
        except Exception as e:
            logger.error(f"ERROR in _get_vector_context: {str(e)}")
            vector_snippets = []

        # Get structured records (placeholder for now)
        try:
            structured_records = await self._get_structured_records(task_id)
            logger.info(f"SUCCESS: Structured records completed")
        except Exception as e:
            logger.error(f"ERROR in _get_structured_records: {str(e)}")
            structured_records = []

        return {
            "task_id": task_id,
            "interactions": interactions,
            "vector_snippets": vector_snippets,
            "structured_records": structured_records,
        }

    async def store_context(
        self, task_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Persist context artifacts for future retrieval."""
        if not task_id:
            raise ValueError("task_id is required")

        logger.info(f"Storing context for task: {task_id}")

        # Store messages in storage service
        messages = payload.get("messages", [])
        if messages:
            result = await self._store_interactions(task_id, messages)
            return {"task_id": task_id, "stored": True, "result": result}

        return {"task_id": task_id, "stored": False, "message": "No data to store"}

    async def _get_interactions(self, task_id: str) -> Dict[str, Any]:
        """Get interaction history from storage service using LangChain format."""
        session_id = task_id
        # Use correct LangChain interactions endpoint
        storage_url = f"{self.storage_service_url}/v1/lc/interactions/{session_id}"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(storage_url)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            logger.warning(f"Timeout getting interactions for {task_id}")
            return {"session_id": session_id, "messages": [], "error": "timeout"}
        except httpx.HTTPStatusError as e:
            logger.warning(
                f"HTTP error getting interactions for {task_id}: {e.response.status_code}"
            )
            return {
                "session_id": session_id,
                "messages": [],
                "error": f"http_{e.response.status_code}",
            }
        except Exception as e:
            logger.error(f"Error getting interactions for {task_id}: {str(e)}")
            return {"session_id": session_id, "messages": [], "error": str(e)}

    async def _store_interactions(
        self, task_id: str, messages: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Store interaction messages in storage service using LangChain format."""
        session_id = task_id
        # Use correct LangChain interactions endpoint
        storage_url = f"{self.storage_service_url}/v1/lc/interactions/{session_id}"
        
        # Format messages according to LCConversation schema
        body = {"messages": messages}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(storage_url, json=body)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            raise RuntimeError("Timeout storing interactions")
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"HTTP error storing interactions: {e.response.status_code}"
            )
        except Exception as e:
            raise RuntimeError(f"Error storing interactions: {str(e)}")

    async def _get_vector_context(self, task_id: str) -> List[Dict[str, Any]]:
        """Get vector context from vector service using semantic search."""
        try:
            logger.info(f"Getting vector context for task: {task_id}")

            # First, we need to generate an embedding for the task_id/query
            # For now, we'll use a simple approach - search for recent interactions
            # In a full implementation, we'd generate embeddings from the task content

            # Try to get some context by searching for similar tasks
            # This is a simplified implementation - in production you'd want to:
            # 1. Generate embeddings from task content/prompt
            # 2. Search for semantically similar content
            # 3. Return relevant context snippets

            vector_url = f"{self.vector_service_url}/v1/search"

            # For now, we'll search with a dummy vector to test the integration
            # In a real implementation, you'd generate this from task content
            # Using 384 dimensions to match all-MiniLM-L6-v2 embeddings
            dummy_vector = [0.1] * 384

            search_payload = {"vector": dummy_vector, "limit": 5}

            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.post(vector_url, json=search_payload)

                if response.status_code == 200:
                    result = response.json()
                    hits = result.get("hits", [])

                    logger.info(
                        f"Found {len(hits)} vector context results for task {task_id}"
                    )

                    # Format the results for context usage
                    context_snippets = []
                    for hit in hits:
                        context_snippets.append(
                            {
                                "id": hit.get("id"),
                                "score": hit.get("score", 0.0),
                                "content": hit.get("payload", {}).get("text", ""),
                                "metadata": hit.get("payload", {}),
                                "source": "vector_search",
                            }
                        )

                    return context_snippets

                elif response.status_code == 503:
                    logger.warning(f"Vector service not ready for task {task_id}")
                    return []
                else:
                    logger.warning(
                        f"Vector search failed for task {task_id}: {response.status_code}"
                    )
                    return []

        except httpx.TimeoutException:
            logger.warning(f"Vector search timeout for task {task_id}")
            return []
        except Exception as e:
            logger.error(f"Error getting vector context for task {task_id}: {str(e)}")
            return []

    async def _get_structured_records(self, task_id: str) -> List[Dict[str, Any]]:
        """Get structured records from storage service (PostgreSQL).
        
        Uses /v1/projects to get recent project sessions and their metadata.
        """
        try:
            logger.info(f"Getting structured records for task: {task_id}")

            # Use /v1/projects instead of /v1/sessions
            # TODO: Extract user_id from JWT token and pass as query param to filter projects
            projects_url = f"{self.storage_service_url}/v1/projects"

            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(projects_url)

                if response.status_code == 200:
                    projects = response.json()
                    
                    # Handle both list and dict responses
                    if isinstance(projects, dict):
                        projects = projects.get("projects", [])
                    
                    logger.info(f"Found {len(projects)} projects in structured records")

                    # Format projects as structured context
                    structured_records = []
                    for project in projects[:5]:  # Limit to 5 most recent
                        # Get interaction count for this project
                        project_id = project.get("id")
                        message_count = 0
                        
                        try:
                            interactions_response = await client.get(
                                f"{self.storage_service_url}/v1/lc/interactions/{project_id}"
                            )
                            if interactions_response.status_code == 200:
                                interactions_data = interactions_response.json()
                                message_count = len(interactions_data.get("messages", []))
                        except Exception:
                            pass  # Skip interaction count if it fails
                        
                        structured_records.append(
                            {
                                "id": project_id,
                                "name": project.get("name", "Unknown"),
                                "type": "project_session",
                                "message_count": message_count,
                                "created_at": project.get("created_at"),
                                "source": "storage_service",
                                "relevance": "session_history",
                            }
                        )

                    return structured_records

                elif response.status_code == 404:
                    logger.info(
                        f"No projects found in storage service for task {task_id}"
                    )
                    return []
                else:
                    logger.warning(
                        f"Storage service returned {response.status_code} for task {task_id}"
                    )
                    return []

        except httpx.TimeoutException:
            logger.warning(f"Storage service timeout for task {task_id}")
            return []
        except Exception as e:
            logger.error(
                f"Error getting structured records for task {task_id}: {str(e)}"
            )
            return []

    async def search_vectors(
        self, query_text: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Search vector database for similar content."""
        # TODO: Implement vector search
        # This would typically:
        # 1. Generate embedding for query_text
        # 2. Search vector database
        # 3. Return relevant snippets
        logger.debug(f"Vector search for '{query_text}' not implemented yet")
        return []

    async def upsert_vectors(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Store vectors in vector database."""
        # TODO: Implement vector upsert
        # This would typically:
        # 1. Generate embeddings for records
        # 2. Upsert to vector database
        logger.debug(f"Vector upsert for {len(records)} records not implemented yet")
        return {"upserted": 0, "message": "Vector operations not implemented yet"}

    def get_health_status(self) -> Dict[str, Any]:
        """Return health status of context aggregator."""
        return {
            "status": "healthy",
            "vector_service": self.vector_service_url,
            "storage_service": self.storage_service_url,
            "capabilities": [
                "interaction_retrieval",
                "interaction_storage",
                "vector_search (placeholder)",
                "structured_records (placeholder)",
            ],
        }
