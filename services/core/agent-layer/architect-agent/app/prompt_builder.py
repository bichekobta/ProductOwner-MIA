"""Prompt assembly for the architect agent."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from .llm import SYSTEM_PROMPT


def _format_list(items: Iterable[str], title: str) -> str:
    lines = "\n".join(f"- {item}" for item in items if item)
    return f"{title}:\n{lines}\n" if lines else ""


def build_messages(payload: Dict[str, Any]) -> List[Dict[str, str]]:
    project = payload.get("project", {})
    goal = payload.get("goal", "")
    feedback = payload.get("feedback", [])
    references = payload.get("references", [])
    context_chunks = payload.get("context_chunks", [])
    recent_docs = payload.get("recent_documents", [])
    similar_messages = payload.get("similar_messages", [])
    history = payload.get("history", [])

    project_section = ["Project Context:"]
    if project.get("name"):
        project_section.append(f"Name: {project['name']}")
    if project.get("summary"):
        project_section.append(f"Summary: {project['summary']}")
    project_section.append(_format_list(project.get("constraints", []), "Constraints"))
    project_section.append(_format_list(project.get("non_functional_requirements", []), "Non-Functional Requirements"))
    project_section.append(_format_list(project.get("functional_requirements", []), "Functional Requirements"))
    project_section.append(_format_list(project.get("tech_preferences", []), "Technology Preferences"))
    project_section.append(_format_list(project.get("risks", []), "Known Risks"))
    project_section.append(_format_list(project.get("stakeholders", []), "Stakeholders"))
    if project.get("repository_overview"):
        project_section.append(f"Repository: {project['repository_overview']}")
    if project.get("environment_notes"):
        project_section.append(f"Environment: {project['environment_notes']}")
    project_context_block = "\n".join(filter(None, project_section))

    feedback_block = "\n".join(
        f"- {item.get('author', 'stakeholder')}: {item['comment']}" for item in feedback if item.get("comment")
    )
    reference_block = "\n".join(
        f"- {ref['title']}: {ref.get('summary', '')}" for ref in references if ref.get("title")
    )

    retrieved_block_lines = []
    for chunk in context_chunks:
        payload_chunk = chunk.get("payload", {})
        content = payload_chunk.get("content") or payload_chunk.get("text")
        if not content:
            continue
        source = payload_chunk.get("title") or payload_chunk.get("document_id")
        retrieved_block_lines.append(f"[{source}] {content}")
    retrieved_block = "\n".join(retrieved_block_lines)

    doc_history_lines = []
    for doc in recent_docs:
        doc_history_lines.append(
            f"v{doc['version']} · {doc['title']}: {doc.get('summary') or doc.get('preview','')[:200]}"
        )
    doc_history_block = "\n".join(doc_history_lines)

    similar_messages_block = "\n".join(
        f"- ({msg.get('role')}) {msg.get('content')}" for msg in similar_messages if msg.get("content")
    )

    history_lines = []
    for message in history:
        history_lines.append(f"{message.get('role', 'participant')}: {message.get('content','')}")
    history_block = "\n".join(history_lines)

    user_sections = [
        f"Current Goal:\n{goal}\n",
        project_context_block,
        "\nRecent Stakeholder Feedback:\n" + feedback_block if feedback_block else "",
        "\nLinked References:\n" + reference_block if reference_block else "",
        "\nRetrieved Knowledge Chunks:\n" + retrieved_block if retrieved_block else "",
        "\nPrevious Architecture Versions:\n" + doc_history_block if doc_history_block else "",
        "\nArchitect Memory Matches:\n" + similar_messages_block if similar_messages_block else "",
        "\nConversation Snippets:\n" + history_block if history_block else "",
    ]

    user_prompt = (
        "You must respond with JSON following the schema: {\n"
        "  \"title\": str,\n"
        "  \"summary\": str,\n"
        "  \"document_markdown\": str,\n"
        "  \"highlights\": [str,...],\n"
        "  \"pending_questions\": [str,...],\n"
        "  \"decisions\": [str,...],\n"
        "  \"next_steps\": [str,...]\n"
        "}. Markdown must contain numbered sections, architecture rationale, risk mitigation, and at least one Mermaid diagram."
    )

    full_prompt = "\n".join(filter(None, user_sections)) + "\n\n" + user_prompt

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": full_prompt},
    ]

