"""LangGraph workflow for the architect agent."""

from __future__ import annotations

import re
import uuid
from typing import Any, Callable, Dict, List, NotRequired, Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from . import db
from .config import settings
from .llm import llm
from .models import (
    AgentExecutionRequest,
    AgentExecutionResponse,
    DocumentArtifact,
    ProjectContext,
)
from .prompt_builder import build_messages
from .storage import store_markdown
from .vectorstore import vector_store


def _clean_llm_bullets(value: Any) -> Any:
    """Limpia bullets duplicados del LLM línea por línea."""
    if isinstance(value, str):
        lines = value.split('\n')
        cleaned_lines = []
        for line in lines:
            cleaned_line = re.sub(r'^[-•*+\s]+', '', line.strip())
            cleaned_lines.append(cleaned_line)
        return '\n'.join(cleaned_lines).strip()
    elif isinstance(value, list):
        return [_clean_llm_bullets(item) for item in value]
    elif isinstance(value, dict):
        return {key: _clean_llm_bullets(val) for key, val in value.items()}
    else:
        return value


class AgentState(TypedDict):
    request: AgentExecutionRequest
    logs: Dict[str, str]
    session_id: NotRequired[str]
    project_id: NotRequired[str]
    project: NotRequired[ProjectContext]
    prompt_embedding: NotRequired[List[float]]
    context_payload: NotRequired[Dict[str, Any]]
    messages: NotRequired[List[Dict[str, str]]]
    generation: NotRequired[Dict[str, Any]]
    content_payload: NotRequired[Dict[str, Any]]
    document_payload: NotRequired[Dict[str, Any]]
    response: NotRequired[AgentExecutionResponse]


_progress_emitter: Optional[Callable[[str, Dict[str, Any]], None]] = None


def set_progress_emitter(emitter: Optional[Callable[[str, Dict[str, Any]], None]]) -> None:
    global _progress_emitter
    _progress_emitter = emitter


def _emit(event: str, payload: Dict[str, Any]) -> None:
    if _progress_emitter is not None:
        try:
            _progress_emitter(event, payload)
        except Exception:
            pass


def _gather_context(
    request: AgentExecutionRequest,
    session_id: uuid.UUID,
    project_id: str,
    prompt_embedding: List[float],
) -> Dict[str, Any]:
    similar_messages = db.fetch_similar_messages(
        project_id, prompt_embedding, settings.memory_similar_messages
    )
    recent_session_messages = db.fetch_recent_messages(
        session_id, settings.memory_similar_messages
    )
    recent_documents = db.fetch_recent_documents(session_id, limit=3)
    qdrant_hits = vector_store.search(prompt_embedding, top_k=settings.qdrant_top_k)

    history_from_request = [msg.model_dump() for msg in request.history]
    context_history = history_from_request + recent_session_messages

    project_context = request.resolve_project()
    return {
        "project": project_context.model_dump() if project_context else {},
        "goal": request.prompt,
        "feedback": [item.model_dump() for item in request.feedback],
        "references": [item.model_dump() for item in request.references],
        "context_chunks": qdrant_hits,
        "recent_documents": recent_documents,
        "similar_messages": similar_messages,
        "history": context_history,
    }


def _split_markdown(markdown: str) -> List[str]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
    )
    return splitter.split_text(markdown)


def _prepare_chunks(chunks: List[str]) -> List[Dict[str, Any]]:
    if not chunks:
        return []
    embeddings = llm.embed_texts(chunks)
    prepared: List[Dict[str, Any]] = []
    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        prepared.append({"index": index, "content": chunk, "embedding": embedding})
    return prepared


def _ensure_project_bucket(project: Optional[ProjectContext]) -> str:
    if project and project.minio_bucket:
        return project.minio_bucket
    return settings.minio.bucket


def _object_key(project_id: str, session_id: uuid.UUID, version: int) -> str:
    prefix = settings.minio.prefix.rstrip("/")
    return f"{prefix}/{project_id}/session-{session_id}/v{version:03d}.md"


def _preview(markdown: str, limit: int = 600) -> str:
    return " ".join(markdown.split())[:limit]


def bootstrap(state: AgentState) -> AgentState:
    request = state["request"]
    project = request.resolve_project()
    if not project:
        raise RuntimeError("Project context is required for the architect agent")

    session_uuid = db.ensure_session(project.id, request.session_id, project.name)
    prompt_embedding = llm.embed_text(request.prompt)

    db.append_message(
        session_id=session_uuid,
        project_id=project.id,
        role="human_architect",
        content=request.prompt,
        metadata={"prompt_context": request.context},
        embedding=prompt_embedding,
        model_name=settings.embedding.model,
    )

    context_payload = _gather_context(request, session_uuid, project.id, prompt_embedding)

    logs = state.get("logs", {})
    logs["bootstrap"] = "Initialized session and context"
    _emit(
        "architect.session_started",
        {
            "session_id": str(session_uuid),
            "project_id": project.id,
            "prompt_preview": request.prompt[:200],
            "counts": {
                "similar_messages": len(context_payload.get("similar_messages", [])),
                "recent_documents": len(context_payload.get("recent_documents", [])),
                "qdrant_hits": len(context_payload.get("context_chunks", [])),
                "history": len(context_payload.get("history", [])),
            },
        },
    )

    return {
        "session_id": str(session_uuid),
        "project_id": project.id,
        "project": project,
        "prompt_embedding": prompt_embedding,
        "context_payload": context_payload,
        "logs": logs,
    }


def prepare_prompt(state: AgentState) -> AgentState:
    messages = build_messages(state["context_payload"])
    logs = state.get("logs", {})
    logs["prompt"] = f"Prepared {len(messages)} chat messages"
    _emit(
        "architect.prompt_prepared",
        {"session_id": state.get("session_id"), "messages_count": len(messages)},
    )
    return {"messages": messages, "logs": logs}


def generate_content(state: AgentState) -> AgentState:
    project = state.get("project")
    messages = state["messages"]
    chat_payload = {
        "messages": messages,
        "fallback_title": project.name if project else "Solution Architecture",
    }

    try:
        _emit(
            "architect.generation_started",
            {"session_id": state.get("session_id"), "model": settings.chat.model},
        )
        generation = llm.generate_document(chat_payload)
    except Exception as exc:
        for fallback in settings.chat.fallbacks:
            try:
                _emit(
                    "architect.fallback_attempted",
                    {"session_id": state.get("session_id"), "model": fallback},
                )
                generation = llm.generate_document({**chat_payload, "model": fallback})
                break
            except Exception:
                continue
        else:
            raise RuntimeError("LLM generation failed") from exc

    logs = state.get("logs", {})
    logs["generation"] = f"Generated content using model {generation['model']}"
    payload = generation.get("payload", {})
    
    # Limpiar bullets duplicados del LLM en el payload ANTES de procesarlo
    payload = _clean_llm_bullets(payload)
    
    _emit(
        "architect.generation_completed",
        {
            "session_id": state.get("session_id"),
            "model": generation.get("model"),
            "usage": generation.get("usage", {}),
            "summary_len": len((payload.get("summary") or "")),
            "has_markdown": bool((payload.get("document_markdown") or "").strip()),
        },
    )
    return {
        "generation": generation,
        "content_payload": payload,
        "logs": logs,
    }


def persist_outputs(state: AgentState) -> AgentState:
    content_payload = state.get("content_payload", {})
    markdown = (content_payload.get("document_markdown") or "").strip()
    if not markdown:
        raise RuntimeError("LLM did not return architecture markdown content")

    session_uuid = uuid.UUID(state["session_id"])
    project = state.get("project")
    project_id = state["project_id"]

    version = db.next_document_version(session_uuid)
    _emit(
        "architect.persistence_started",
        {"session_id": state.get("session_id"), "version": version},
    )
    object_key = _object_key(project_id, session_uuid, version)
    bucket = _ensure_project_bucket(project)
    sha256_hash, size_bytes = store_markdown(bucket, object_key, markdown)

    summary_field = content_payload.get("summary") or content_payload.get("highlights") or ""
    summary = summary_field if isinstance(summary_field, str) else " ".join(summary_field)
    title = content_payload.get("title") or f"Architecture iteration v{version}"

    preview = _preview(markdown)
    document_id = db.record_document(
        session_id=session_uuid,
        project_id=project_id,
        version=version,
        title=title,
        summary=summary,
        bucket=bucket,
        key=object_key,
        sha256_hash=sha256_hash,
        size_bytes=size_bytes,
        preview=preview,
        metadata={
            "highlights": content_payload.get("highlights"),
            "usage": state.get("generation", {}).get("usage", {}),
        },
    )

    chunks = _split_markdown(markdown)
    prepared_chunks = _prepare_chunks(chunks)
    point_ids = vector_store.index_chunks(
        document_id=document_id,
        session_id=session_uuid,
        project_id=project_id,
        version=version,
        title=title,
        summary=summary,
        chunks=prepared_chunks,
    )

    enriched_chunks = [
        {
            "index": chunk["index"],
            "content": chunk["content"],
            "qdrant_point_id": pid,
        }
        for chunk, pid in zip(prepared_chunks, point_ids)
    ]
    if enriched_chunks:
        db.record_document_chunks(document_id, enriched_chunks)

    agent_message = (
        f"Shared architecture proposal v{version} titled '{title}'. Document stored at s3://{bucket}/{object_key}."
    )
    agent_embedding = llm.embed_text(agent_message)
    db.append_message(
        session_id=session_uuid,
        project_id=project_id,
        role="architect_agent",
        content=agent_message,
        metadata={"document_id": str(document_id), "version": version},
        embedding=agent_embedding,
        model_name=settings.embedding.model,
    )

    document_payload = {
        "document_id": str(document_id),
        "session_id": str(session_uuid),
        "version": version,
        "bucket": bucket,
        "object_key": object_key,
        "sha256": sha256_hash,
        "size_bytes": size_bytes,
        "summary": content_payload.get("summary") or "",
        "preview": preview,
        "highlights": list(content_payload.get("highlights", [])),
        "pending_questions": list(content_payload.get("pending_questions", [])),
        "decisions": list(content_payload.get("decisions", [])),
        "qdrant_point_ids": point_ids,
    }

    logs = state.get("logs", {})
    logs["persistence"] = f"Persisted document version {version}"
    _emit(
        "architect.document_persisted",
        {
            "session_id": state.get("session_id"),
            "version": version,
            "bucket": bucket,
            "object_key": object_key,
            "sha256": sha256_hash,
            "size_bytes": size_bytes,
            "preview_len": len(preview),
        },
    )
    _emit(
        "architect.indexing_completed",
        {
            "session_id": state.get("session_id"),
            "chunks_indexed_count": len(point_ids),
            "qdrant_point_ids_sample": point_ids[:3],
        },
    )

    return {"document_payload": document_payload, "logs": logs}


def compose_response(state: AgentState) -> AgentState:
    content_payload = state.get("content_payload", {})
    generation = state.get("generation", {})
    document_payload = state.get("document_payload", {})

    # Obtener summary y limpiar bullets duplicados
    summary = content_payload.get("summary") or document_payload.get("summary") or "Review the generated architecture document"
    summary = _clean_llm_bullets(summary)
    
    document = DocumentArtifact(**document_payload)
    response = AgentExecutionResponse(
        content=summary,
        model=generation.get("model", settings.chat.model),
        fallback_used=generation.get("model") != settings.chat.model,
        session_id=document.session_id,
        document=document,
        actions=[
            "Review the generated architecture Markdown document",
            "Provide feedback for the next iteration if adjustments are required",
        ],
        next_steps=list(content_payload.get("next_steps", [])),
    )

    logs = state.get("logs", {})
    logs["response"] = "Prepared AgentExecutionResponse"
    _emit(
        "architect.response_ready",
        {
            "session_id": state.get("session_id"),
            "actions_count": len(response.actions),
            "next_steps_count": len(response.next_steps),
            "fallback_used": response.fallback_used,
        },
    )

    return {"response": response, "logs": logs}


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)
    builder.add_node("bootstrap", bootstrap)
    builder.add_node("prepare_prompt", prepare_prompt)
    builder.add_node("generate_content", generate_content)
    builder.add_node("persist_outputs", persist_outputs)
    builder.add_node("compose_response", compose_response)

    builder.add_edge(START, "bootstrap")
    builder.add_edge("bootstrap", "prepare_prompt")
    builder.add_edge("prepare_prompt", "generate_content")
    builder.add_edge("generate_content", "persist_outputs")
    builder.add_edge("persist_outputs", "compose_response")
    builder.add_edge("compose_response", END)

    memory = InMemorySaver()
    return builder.compile(checkpointer=memory)

