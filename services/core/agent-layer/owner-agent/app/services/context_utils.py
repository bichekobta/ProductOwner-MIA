"""Context utilities for extracting and formatting project context."""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def build_document_context_summary(
    project_context: Dict[str, Any] | None, max_chars: int = 6000
) -> Optional[str]:
    """Flatten retrieved_context items into a plain-text summary for LLM prompts."""
    if not project_context:
        return None

    retrieved_context = project_context.get("retrieved_context")
    if not isinstance(retrieved_context, list) or not retrieved_context:
        return None

    normalized: List[Dict[str, Any]] = []
    for raw in retrieved_context:
        if not isinstance(raw, dict):
            continue

        metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
        text = (
            raw.get("chunk_text")
            or raw.get("content")
            or raw.get("text")
            or metadata.get("chunk_text")
            or ""
        )
        if not text.strip():
            continue

        normalized.append(
            {
                "text": text.strip(),
                "source_type": raw.get("source_type") or raw.get("source") or "unknown",
                "score": raw.get("score") if isinstance(raw.get("score"), (int, float)) else 0.0,
                "label": metadata.get("filename") or raw.get("filename") or metadata.get("doc_type"),
            }
        )

    if not normalized:
        return None

    normalized.sort(key=lambda item: item["score"], reverse=True)

    assembled: List[str] = []
    consumed = 0
    for item in normalized:
        remaining = max_chars - consumed
        if remaining <= 0:
            break

        snippet = item["text"]
        if len(snippet) > remaining:
            snippet = snippet[:remaining]

        header_parts = []
        if item["label"]:
            header_parts.append(str(item["label"]))
        if item["source_type"]:
            header_parts.append(str(item["source_type"]))
        header = " / ".join(header_parts) if header_parts else "Contexto"

        assembled.append(f"[{header}]\n{snippet}")
        consumed += len(snippet)

    return "\n\n".join(assembled) if assembled else None


def extract_project_id(project_context: Dict[str, Any] | None, session_id: str) -> str:
    """Extract a reliable project_id from nested context with fallback to session_id."""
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

    candidates: List[str] = []
    for candidate in raw_candidates:
        if not candidate:
            continue
        candidate_str = str(candidate)
        if candidate_str not in candidates:
            candidates.append(candidate_str)

    for candidate in candidates:
        if candidate and candidate != session_id:
            return candidate

    return candidates[0] if candidates else session_id


def format_section(value: Any) -> Optional[str]:
    """Normalize values (str/list) to section format (None if empty, list to bullets)."""
    if value is None:
        return None

    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None

    if isinstance(value, list):
        cleaned_items = [str(item).strip() for item in value if str(item).strip()]
        if not cleaned_items:
            return None
        return "\n".join(f"- {item}" for item in cleaned_items)

    return str(value).strip() or None
