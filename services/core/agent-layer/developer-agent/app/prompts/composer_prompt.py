"""Composer node prompt builder.

Constructs the comprehensive development planning prompt for the composer node.
OPTIMIZED: Reduced prompt size by ~60% to improve LLM response time.
"""

from typing import Any, Dict, List


def build_composer_prompt(
    project_name: str,
    goal: str,
    constraints: List[str],
    recommended_stack: Any,
    quality_attributes: Any,
    risks: Any,
    actions: Any,
    jira_tasks: List[Dict[str, Any]],
    confluence_docs: List[Dict[str, Any]],
    context_chunks: List[Dict[str, Any]],
) -> str:
    """Build the composer prompt with all context.

    OPTIMIZED VERSION: Reduced redundancy and verbose instructions.
    Target: <6000 chars prompt for faster LLM response.
    """
    parts = []

    # Stack constraint (single mention, not repeated)
    stack_str = ""
    if recommended_stack:
        if isinstance(recommended_stack, list):
            stack_str = ", ".join(recommended_stack)
        else:
            stack_str = str(recommended_stack)
        parts.append(f"# MANDATORY STACK: {stack_str}\nALL code must use ONLY this stack. No exceptions.\n\n")

    # Core mission (condensed)
    parts.append(
        "# CREATE DEVELOPMENT PLAN\n\n"
        "Generate a COMPLETE, ACTIONABLE plan for the code generator.\n"
        "Include ONLY explicitly requested features. No scope expansion.\n\n"
    )

    # Project definition (compact)
    parts.append(f"## PROJECT\n**Name:** {project_name}\n**Goal:** {goal}\n")
    if constraints:
        parts.append(f"**Constraints:** {', '.join(constraints[:5])}\n")  # Limit to 5
    parts.append("\n")

    # Architecture info (condensed)
    if quality_attributes or risks or actions:
        parts.append("## ARCHITECTURE NOTES\n")
        if quality_attributes and isinstance(quality_attributes, list):
            parts.append(f"Quality: {', '.join(str(q) for q in quality_attributes[:3])}\n")
        if risks and isinstance(risks, list):
            parts.append(f"Risks: {', '.join(str(r) for r in risks[:3])}\n")
        if actions and isinstance(actions, list):
            parts.append(f"Actions: {', '.join(str(a) for a in actions[:3])}\n")
        parts.append("\n")

    # Jira tasks (condensed, max 10)
    if jira_tasks:
        parts.append("## JIRA REQUIREMENTS\n")
        for task in jira_tasks[:10]:
            desc = task.get('description', '')[:200]  # Truncate descriptions
            parts.append(f"- [{task.get('key')}] {task.get('summary')} ({task.get('priority', 'Medium')})\n")
            if desc:
                parts.append(f"  {desc}\n")
        parts.append("\n")

    # Confluence docs (condensed, max 5)
    if confluence_docs:
        parts.append("## DOCUMENTATION\n")
        for doc in confluence_docs[:5]:
            content = doc.get("content", doc.get("excerpt", ""))[:400]
            parts.append(f"**{doc.get('title')}:** {content}\n\n")

    # Qdrant context (condensed, max 6)
    if context_chunks:
        parts.append("## KNOWLEDGE BASE\n")
        for chunk in context_chunks[:6]:
            parts.append(f"- {chunk.get('text', '')[:300]}\n")
        parts.append("\n")

    # Instructions (HEAVILY condensed)
    parts.append(
        "---\n"
        "## OUTPUT FORMAT\n\n"
        "Return markdown with these EXACT sections:\n\n"
        "```\n"
        "# DEVELOPMENT PLAN: [Name]\n\n"
        "## 1. ARCHITECTURE OVERVIEW\n"
        "[Components, models, APIs, file structure]\n\n"
        "## 2. MVP ACCEPTANCE CRITERIA\n"
        "1. [Testable criterion]\n"
        "2. [Testable criterion]\n"
        "3. [Testable criterion]\n\n"
        "## 3. EXECUTABLE ITEMS\n\n"
        "### ITEM 1: [Title]\n"
        "**Goal:** [What to build and why]\n"
        "**Files to create/modify:**\n"
        "- path/file.ext (create) - purpose\n"
        "**Dependencies:** None\n"
        "**Validation:** [How to verify]\n\n"
        "[...more items...]\n\n"
        "### ITEM N: Infrastructure\n"
        "**Goal:** Create Docker + scripts\n"
        "**Files to create/modify:**\n"
        "- Dockerfile (create)\n"
        "- docker-compose.yml (create)\n"
        "- run.sh (create)\n"
        "- run.bat (create)\n"
        "- README.md (create)\n"
        "**Dependencies:** All previous\n"
        "**Validation:** docker compose up works\n"
        "```\n\n"
    )

    # Key rules (condensed to essentials)
    parts.append(
        "## RULES\n"
        "1. Use ONLY the mandatory stack specified above\n"
        "2. Section 3 MUST be titled exactly '## 3. EXECUTABLE ITEMS'\n"
        "3. Each item needs: Goal, Files, Dependencies, Validation\n"
        "4. LAST item MUST include: Dockerfile, docker-compose.yml, run.sh, run.bat, README.md\n"
        "5. Typical project: 5-10 items\n"
        "6. NO extra features beyond what's requested\n\n"
        "Begin planning now.\n"
    )

    return "".join(parts)


__all__ = ["build_composer_prompt"]
