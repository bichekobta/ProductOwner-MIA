"""Retriever node for developer agent.

Consolidates context from multiple sources: Qdrant, Jira, Confluence, MinIO.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List

from app.services.retrieval.minio_context import fetch_project_documents
from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import _emit, _bucket_from_project, _infer_project_id_from_bucket
from app.observability.metrics import observe_external_call, observe_node_duration
from app.observability.run_metrics import record_node_duration

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def retriever(state: AgentState) -> Dict[str, Any]:
    """Consolidated retriever: Qdrant + Jira tasks + Confluence docs."""
    import os

    from app.services.retrieval.atlassian_retriever import AtlassianRetriever
    from app.services.retrieval.embedder import OpenAIEmbedder
    from app.services.retrieval.qdrant_retriever import QdrantRetriever

    start_time = time.perf_counter()
    success = False

    _emit(
        "developer.retrieval_started",
        {
            "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
            "sources": ["qdrant", "jira", "confluence"],
        },
    )

    try:
        current_project = state.get("project_id")
        current_bucket = state.get("minio_bucket") or _bucket_from_project(current_project)
        if current_bucket and not state.get("minio_bucket"):
            state["minio_bucket"] = current_bucket  # type: ignore[misc]
        logger.info(
            "[DeveloperGraph] Retrieval context | bucket=%s | project_id=%s | thread=%s",
            current_bucket,
            current_project,
            state.get("thread_id"),
        )

        chunks: List[Dict[str, Any]] = []
        try:
            qc = state.get("qdrant_config", {})
            url = qc.get("url") or os.getenv("QDRANT_URL")
            api_key = qc.get("api_key") or os.getenv("QDRANT_API_KEY")
            collection = qc.get("collection") or os.getenv("QDRANT_COLLECTION")
            vector_name = qc.get("vector_name") or os.getenv("QDRANT_VECTOR_NAME")
            top_k_value = qc.get("top_k") or os.getenv("QDRANT_TOP_K")

            if url and collection and vector_name and top_k_value:
                top_k = int(top_k_value)
                embedder = OpenAIEmbedder()
                retr = QdrantRetriever(
                    url=url,
                    api_key=api_key,
                    collection=collection,
                    vector_name=vector_name,
                    top_k=top_k,
                )
                embed_start = time.perf_counter()
                query_vec = embedder.embed_text(state["goal"])
                observe_external_call(
                    service="embeddings",
                    operation="embed_text",
                    duration=time.perf_counter() - embed_start,
                    success=True,
                )
                qdrant_start = time.perf_counter()
                results = retr.semantic_search(
                    query_vector=query_vec, filters=None, top_k=top_k, with_payload=True
                )
                observe_external_call(
                    service="qdrant",
                    operation="semantic_search",
                    duration=time.perf_counter() - qdrant_start,
                    success=True,
                )
                for sp in results:
                    payload = sp.payload or {}
                    chunks.append(
                        {
                            "id": str(sp.id),
                            "score": float(sp.score or 0.0),
                            "text": payload.get("page_content")
                            or payload.get("text")
                            or "",
                            "metadata": payload.get("metadata") or payload,
                            "source": "qdrant",
                        }
                    )
                _emit(
                    "developer.qdrant_retrieved",
                    {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "chunks": len(chunks)},
                )
        except Exception as exc:
            observe_external_call(
                service="qdrant",
                operation="semantic_search",
                duration=0.0,
                success=False,
            )
            _emit(
                "developer.qdrant_error",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": str(exc)},
            )

        jira_tasks: List[Dict[str, Any]] = []
        try:
            atlassian_config = state.get("atlassian_config", {})
            project_key = atlassian_config.get("project_key")
            project_id = state.get("project_id")

            if project_key:
                atlassian = AtlassianRetriever(project_id=project_id)
                max_jira_results = int(os.getenv("RETRIEVER_MAX_JIRA_TASKS", "200"))
                jira_start = time.perf_counter()
                jira_tasks = atlassian.get_jira_tasks(
                    project_key=project_key, max_results=max_jira_results
                )
                observe_external_call(
                    service="jira",
                    operation="get_jira_tasks",
                    duration=time.perf_counter() - jira_start,
                    success=True,
                )
                logger.info(
                    "[Retriever] Jira tasks retrieved | project_key=%s | count=%s | max=%s",
                    project_key,
                    len(jira_tasks),
                    max_jira_results,
                )
                _emit(
                    "developer.jira_retrieved",
                    {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "tasks": len(jira_tasks)},
                )
        except Exception as exc:
            observe_external_call(
                service="jira",
                operation="get_jira_tasks",
                duration=0.0,
                success=False,
            )
            logger.error("[Retriever] Jira retrieval failed: %s", exc, exc_info=True)
            _emit(
                "developer.jira_error",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": str(exc)},
            )

        confluence_docs: List[Dict[str, Any]] = []
        try:
            atlassian_config = state.get("atlassian_config", {})
            space_key = atlassian_config.get("space_key")
            project_name = state.get("project_name")
            project_id = state.get("project_id")

            if space_key:
                atlassian = AtlassianRetriever(project_id=project_id)
                max_confluence_results = int(
                    os.getenv("RETRIEVER_MAX_CONFLUENCE_DOCS", "100")
                )
                confluence_start = time.perf_counter()
                confluence_docs = atlassian.get_confluence_docs(
                    space_key=space_key,
                    project_name=project_name,
                    max_results=max_confluence_results,
                )
                observe_external_call(
                    service="confluence",
                    operation="get_confluence_docs",
                    duration=time.perf_counter() - confluence_start,
                    success=True,
                )
                logger.info(
                    "[Retriever] Confluence docs retrieved | space_key=%s | count=%s | max=%s",
                    space_key,
                    len(confluence_docs),
                    max_confluence_results,
                )
                _emit(
                    "developer.confluence_retrieved",
                    {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "docs": len(confluence_docs)},
                )
        except Exception as exc:
            observe_external_call(
                service="confluence",
                operation="get_confluence_docs",
                duration=0.0,
                success=False,
            )
            logger.error("[Retriever] Confluence retrieval failed: %s", exc, exc_info=True)
            _emit(
                "developer.confluence_error",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": str(exc)},
            )

        minio_docs: List[Dict[str, Any]] = []
        try:
            bucket = state.get("minio_bucket") or _bucket_from_project(
                state.get("project_id")
            )
            project_id = state.get("project_id") or _infer_project_id_from_bucket(bucket)
            if bucket and project_id:
                max_files_per_agent = int(
                    os.getenv("RETRIEVER_MAX_MINIO_FILES_PER_AGENT", "15")
                )
                max_bytes_per_file = int(
                    os.getenv("RETRIEVER_MAX_MINIO_BYTES", "100000")
                )  # 100KB

                minio_start = time.perf_counter()
                minio_docs = fetch_project_documents(
                    bucket,
                    project_id,
                    max_files_per_agent=max_files_per_agent,
                    max_bytes=max_bytes_per_file,
                )
                observe_external_call(
                    service="minio",
                    operation="fetch_project_documents",
                    duration=time.perf_counter() - minio_start,
                    success=True,
                )
                doc_names = [doc.get("object_name") for doc in minio_docs[:5]]
                logger.info(
                    "[Retriever] MinIO docs retrieved | bucket=%s | count=%s | max_per_agent=%s | max_bytes=%s | sample=%s",
                    bucket,
                    len(minio_docs),
                    max_files_per_agent,
                    max_bytes_per_file,
                    doc_names,
                )
                for idx, doc in enumerate(minio_docs[:3], 1):
                    preview = (doc.get("content") or "")[:200].replace("\n", " ")
                    logger.info(
                        "[Retriever] MinIO doc %s | agent=%s | name=%s | size=%s | preview=%s",
                        idx,
                        doc.get("agent"),
                        doc.get("object_name"),
                        doc.get("size"),
                        preview,
                    )
                _emit(
                    "developer.minio_context_loaded",
                    {
                        "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                        "documents": len(minio_docs),
                        "bucket": bucket,
                    },
                )
            else:
                logger.info(
                    "[Retriever] Skipping MinIO context | bucket=%s | project_id=%s",
                    bucket,
                    project_id,
                )
                _emit(
                    "developer.minio_context_skipped",
                    {
                        "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                        "reason": "missing_bucket_or_project",
                    },
                )
        except Exception as exc:  # pragma: no cover - defensive guard
            observe_external_call(
                service="minio",
                operation="fetch_project_documents",
                duration=0.0,
                success=False,
            )
            logger.error("[Retriever] MinIO retrieval failed: %s", exc, exc_info=True)
            _emit(
                "developer.minio_context_error",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": str(exc)},
            )

        total_context_items = (
            len(chunks) + len(jira_tasks) + len(confluence_docs) + len(minio_docs)
        )

        logger.info(
            "[Retriever] CONTEXT RETRIEVAL SUMMARY:\n"
            "  ├─ Qdrant chunks: %s\n"
            "  ├─ Jira tasks: %s\n"
            "  ├─ Confluence docs: %s\n"
            "  ├─ MinIO artifacts: %s\n"
            "  └─ TOTAL: %s items",
            len(chunks),
            len(jira_tasks),
            len(confluence_docs),
            len(minio_docs),
            total_context_items,
        )

        if total_context_items < 5:
            logger.warning(
                "[Retriever] LOW CONTEXT WARNING: Only %s items retrieved. "
                "Composer may not have enough information for comprehensive planning.",
                total_context_items,
            )

        missing_sources = []
        if len(jira_tasks) == 0:
            missing_sources.append("Jira (no requirements)")
        if len(confluence_docs) == 0:
            missing_sources.append("Confluence (no documentation)")
        if len(minio_docs) == 0:
            missing_sources.append("MinIO (no architecture artifacts)")

        if missing_sources:
            logger.warning(
                "[Retriever] MISSING CONTEXT SOURCES: %s. "
                "Composer will rely on available sources only.",
                ", ".join(missing_sources),
            )

        _emit(
            "developer.retrieval_completed",
            {
                "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                "qdrant_chunks": len(chunks),
                "jira_tasks": len(jira_tasks),
                "confluence_docs": len(confluence_docs),
                "minio_docs": len(minio_docs),
                "total_items": total_context_items,
                "missing_sources": missing_sources,
            },
        )

        success = True
        return {
            "context_chunks": chunks,
            "jira_tasks": jira_tasks,
            "confluence_docs": confluence_docs,
            "minio_docs": minio_docs,
        }
    finally:
        duration = time.perf_counter() - start_time
        observe_node_duration(
            node="retriever",
            duration=duration,
            success=success,
        )
        record_node_duration(state.get("thread_id"), "retriever", duration, success)
