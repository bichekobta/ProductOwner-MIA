"""Prompt building services for constructing LLM prompts with context."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from ..prompts import (
    OWNER_CONVERSATION_SYSTEM_PROMPT,
    PHASE_1_BUSINESS_CONTEXT_PROMPT,
    PHASE_2_BACKLOG_CREATION_PROMPT,
)

if TYPE_CHECKING:
    from ..schemas import ConversationState


def _get_item_attribute(item: Any, attribute: str) -> Any:
    """Recover attribute or dict value."""
    if isinstance(item, dict):
        return item.get(attribute)
    return getattr(item, attribute, None)


def _get_metadata(item: Any) -> Dict[str, Any]:
    """Return metadata dict from context item."""
    metadata = _get_item_attribute(item, "metadata")
    return metadata if isinstance(metadata, dict) else {}


def _get_source(item: Any) -> Optional[str]:
    """Normalize source names."""
    metadata = _get_metadata(item)
    raw_source = (
        _get_item_attribute(item, "source")
        or _get_item_attribute(item, "source_type")
        or metadata.get("source")
        or metadata.get("source_type")
    )
    if not raw_source:
        return None
    return str(raw_source).upper()


def _get_filename(item: Any) -> Optional[str]:
    """Best-effort filename extraction."""
    metadata = _get_metadata(item)
    filename = (
        _get_item_attribute(item, "filename")
        or metadata.get("filename")
        or metadata.get("doc_type")
    )
    if not filename:
        return None
    return str(filename)


def _get_text_from_item(item: Any) -> Optional[str]:
    """Extract readable text snippet."""
    metadata = _get_metadata(item)
    candidates = [
        _get_item_attribute(item, "chunk_text"),
        metadata.get("chunk_text"),
        _get_item_attribute(item, "content"),
        metadata.get("content"),
        _get_item_attribute(item, "text"),
        metadata.get("text"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def get_primary_document(
    project_context: Dict[str, Any] | None,
    retrieved_items: Optional[List[Any]] = None,
) -> Tuple[Optional[Any], List[Any]]:
    """
    Determine which document should be the default reference.

    Returns tuple with the primary document and the list of related items.
    """
    has_document_context = bool(
        project_context.get("has_document_context") if project_context else False
    )
    context_priority = (
        str(project_context.get("context_priority", "")).upper()
        if project_context
        else ""
    )

    items: List[Any] = []
    if retrieved_items is not None:
        items = retrieved_items
    elif project_context:
        raw_items = project_context.get("retrieved_context") or []
        if isinstance(raw_items, list):
            items = raw_items

    attachments: List[Any] = []
    project_docs: List[Any] = []

    for item in items:
        source = _get_source(item) or ""
        if source == "CONVERSATION_ATTACHMENT":
            attachments.append(item)
        elif source == "PROJECT_DOCS":
            project_docs.append(item)

    if has_document_context and context_priority == "HIGH" and attachments:
        return attachments[-1], attachments

    if project_docs:
        return project_docs[0], project_docs

    return None, []


def build_document_context_block(
    primary_doc: Optional[Any], related_items: List[Any]
) -> str:
    """Build the focused block for the current attachment."""
    if not primary_doc:
        return ""

    filename = _get_filename(primary_doc) or "documento adjunto"
    chunks: List[str] = []
    for item in related_items[:5]:
        text = _get_text_from_item(item)
        if text:
            chunks.append(text)

    context_text = "\n\n".join(chunks) if chunks else "Sin fragmentos disponibles."

    return f"""
[DOCUMENTO PRINCIPAL EN FOCO]
Nombre de archivo: {filename}

Este es el documento al que el usuario se refiere cuando dice cosas como
"este", "esto", "ese documento", "el último documento", etc. Úsalo como
referencia principal para interpretar su mensaje actual.

Contenido relevante (fragmentos):
{context_text}
""".strip()


def build_global_context_block(other_items: List[Any]) -> str:
    """Summarize extra context without stealing focus from the attachment."""
    if not other_items:
        return ""

    parts: List[str] = []
    for item in other_items[:5]:
        source = _get_source(item) or "OTRO"
        filename = _get_filename(item) or "sin_nombre"
        text = _get_text_from_item(item) or ""
        preview = text[:500] if text else ""
        parts.append(f"[{source}] {filename}:\n{preview}".strip())
    return "\n\n".join(parts)


def _project_focus_description(
    state: "ConversationState" | None, project_context: Dict[str, Any] | None
) -> str:
    """Determine a human-readable description of the project in focus."""
    candidates: List[str] = []

    if state and state.business_objective:
        candidates.append(str(state.business_objective).strip())

    if project_context:
        project_name = project_context.get("project_name")
        if isinstance(project_name, str) and project_name.strip():
            candidates.append(project_name.strip())

        session_context = project_context.get("session_context")
        if isinstance(session_context, dict):
            session_objective = session_context.get("business_objective")
            if isinstance(session_objective, str) and session_objective.strip():
                candidates.append(session_objective.strip())
        elif isinstance(session_context, str) and session_context.strip():
            candidates.append(session_context.strip())

    for candidate in candidates:
        if candidate:
            return candidate

    return "un proyecto de software que estamos definiendo ahora"


def build_system_prompt(
    project_context: Dict[str, Any] | None,
    first_turn: bool,
    current_phase: str = "business_context",
    state: "ConversationState" | None = None,
) -> str:
    """Build system prompt with project context, retrieved context from Qdrant, phase awareness, and format instructions."""
    project_focus = _project_focus_description(state, project_context)
    base_prompt = OWNER_CONVERSATION_SYSTEM_PROMPT.format(project_focus=project_focus)
    context_lines: List[str] = [base_prompt]

    # Add phase-specific instructions
    if current_phase == "business_context":
        context_lines.append("\n" + PHASE_1_BUSINESS_CONTEXT_PROMPT)
    else:  # backlog_creation
        context_lines.append("\n" + PHASE_2_BACKLOG_CREATION_PROMPT)

    if project_context:
        project_name = project_context.get("project_name")
        session_context = project_context.get("session_context")
        current_phase = project_context.get("current_phase")
        retrieved_context = project_context.get("retrieved_context", [])
        has_document_context = project_context.get("has_document_context", False)
        context_priority = str(project_context.get("context_priority", "normal"))

        context_lines.append("\nContexto del proyecto:")
        if project_name:
            context_lines.append(f"- Proyecto: {project_name}")
        if current_phase:
            context_lines.append(f"- Fase: {current_phase}")

        if state and state.business_objective:
            context_lines.append(f"- Objetivo declarado: {state.business_objective}")

        use_recap = True
        if has_document_context and context_priority.upper() == "HIGH":
            use_recap = False

        if session_context and use_recap:
            context_lines.append(f"- Info: {session_context}")

        # Indicar el nivel de prioridad del contexto
        if has_document_context:
            context_lines.append(
                f"- PRIORIDAD DE CONTEXTO: {context_priority.upper()} (hay documentos disponibles)"
            )
        else:
            context_lines.append(f"- Prioridad de contexto: {context_priority}")

        # Add retrieved context from Qdrant if available
        retrieved_list = (
            retrieved_context
            if isinstance(retrieved_context, list)
            else []
        )

        if retrieved_list:
            primary_doc, related_items = get_primary_document(
                project_context, retrieved_list
            )
            other_items = [item for item in retrieved_list if item not in related_items]
            doc_context_block = build_document_context_block(primary_doc, related_items)
            global_context_block = build_global_context_block(other_items)

            focus_block = f"""
Eres el Owner Agent / Project Manager Agent.

Si el usuario usa expresiones vagas o deícticas como:
"esto", "este documento", "ese PDF", "el último documento", etc.,
DEBES interpretarlas por defecto como referencia al DOCUMENTO PRINCIPAL EN FOCO
descrito en la sección [DOCUMENTO PRINCIPAL EN FOCO], salvo que el usuario
nombre explícitamente otro archivo.

Primero intenta responder usando SOLO ese documento principal. Usa el resto del
contexto global solo como soporte adicional si es estrictamente necesario.
Aunque no parezca alineado con el backlog o con recaps previos, responde usando
el documento como fuente principal y solo recurre al backlog/recaps si necesitas
corroborar algo. No pidas aclaraciones del tipo "¿a qué documento te refieres?"
salvo que el usuario mencione explícitamente otro archivo.

{doc_context_block}

[CONTEXTO GLOBAL DEL PROYECTO]
{global_context_block or "Sin contexto adicional disponible."}
""".strip()

            context_lines.append("\n" + focus_block)

    # FINAL INSTRUCTION: This is the instruction that the LLM reads just before responding
    context_lines.append(
        "\nFORMATO: 2-3 oraciones conversacionales + 1 pregunta específica. Natural y fluido."
    )

    return "\n".join(context_lines)
