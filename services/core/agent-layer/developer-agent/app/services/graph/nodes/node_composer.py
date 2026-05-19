"""Composer node for developer agent.

Transforms context into detailed development plan.
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any, Dict, List

from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import _emit, _resolve_notification_email
from app.observability.metrics import observe_external_call, observe_node_duration
from app.observability.run_metrics import record_node_duration
from app.prompts.composer_prompt import build_composer_prompt
from app.email_templates import build_start_email

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def composer(state: AgentState) -> Dict[str, Any]:
    """
    COMPOSER NODE: Transform retrieved context into a detailed development plan.

    This node is critical for ensuring the coder receives comprehensive, structured instructions.
    It uses an LLM to analyze all retrieved context and create a complete project specification.

    Responsibilities:
    1. Consolidate context from all sources (Qdrant, Jira, Confluence, MinIO, Architecture)
    2. Generate detailed technical specifications
    3. Create acceptance criteria based on requirements
    4. Build a structured development plan with clear instructions
    5. Ensure no information is lost in translation to the coder

    Flow: retriever → COMPOSER → coder
    """
    import httpx

    start_time = time.perf_counter()
    success = False

    logger.info(
        "[DeveloperGraph] Composer node started | thread=%s | project_id=%s",
        state.get("thread_id"),
        state.get("project_id"),
    )

    _emit(
        "developer.composer_started",
        {
            "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
            "goal": state.get("goal", "")[:100],
        },
    )

    logs = state.get("logs", {})

    technical_specifications = {}
    acceptance_criteria = []
    development_plan = ""
    recommended_stack = []

    goal = state.get("goal", "")
    constraints = state.get("constraints", [])
    project_name = state.get("project_name", "Unknown Project")

    context_chunks = state.get("context_chunks", [])
    jira_tasks = state.get("jira_tasks", [])
    confluence_docs = state.get("confluence_docs", [])
    minio_docs = []

    mcp_provider = state.get("mcp_provider", "codex").lower()
    if mcp_provider != "codex":
        mcp_provider = "codex"

    mcp_name = "Codex MCP"
    prompt_parts = [
        f"You are {mcp_name}. Implement the tasks based on the provided specification, constraints, and context.\n",
        f"## SPECIFICATION\n{goal}\n",
        f"## CONSTRAINTS\n{', '.join(constraints) if constraints else 'None'}\n",
    ]
    
    architecture_details = state.get("architecture_details", {})
    recommended_stack = architecture_details.get("recommended_stack", [])
    quality_attributes = architecture_details.get("quality_attributes", [])
    risks = architecture_details.get("risks", [])
    actions = architecture_details.get("actions", [])


    logger.info(
        "[Composer] Context summary | qdrant=%s | jira=%s | confluence=%s | minio=%s | stack=%s",
        len(context_chunks),
        len(jira_tasks),
        len(confluence_docs),
        len(minio_docs),
        len(recommended_stack) if isinstance(recommended_stack, list) else (1 if recommended_stack else 0),
    )

    composer_prompt = build_composer_prompt(
        project_name=project_name,
        goal=goal,
        constraints=constraints,
        recommended_stack=recommended_stack,
        quality_attributes=quality_attributes,
        risks=risks,
        actions=actions,
        jira_tasks=jira_tasks,
        confluence_docs=confluence_docs,
        context_chunks=context_chunks,
    )


    logger.info(
        "[Composer] Generated composer prompt | length=%s chars",
        len(composer_prompt),
    )

    try:
        _emit(
            "developer.composer_generating",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "prompt_length": len(composer_prompt),
            },
        )

        model = "deepseek-chat"  # Fast and cost-effective for planning
        
        logger.info(
            "[Composer] Calling LLM Gateway (DeepSeek) for plan generation | model=%s | timeout=300s",
            model,
        )

        llm_start = time.perf_counter()
        def _call_llm_gateway_api(
            prompt_text: str,
            model_name: str,
            temperature_value: float,
            max_tokens_value: int,
        ) -> Dict[str, Any]:
            llm_gateway_url = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an expert software developer. "
                        "Generate production-ready, complete code following best practices."
                    ),
                },
                {"role": "user", "content": prompt_text},
            ]
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": temperature_value,
                "max_completion_tokens": max_tokens_value,
            }

            logger.info(
                "[LLM-Gateway] Calling LLM Gateway | model=%s | prompt_length=%d | url=%s",
                model_name,
                len(prompt_text),
                llm_gateway_url,
            )

            with httpx.Client(timeout=300) as client:
                response = client.post(
                    f"{llm_gateway_url}/chat/completions", json=payload
                )
                response.raise_for_status()
                return response.json()

        # OPTIMIZATION: Reduced from 8000 to 4000 tokens
        # Plans typically need 2000-3000 tokens; 4000 provides buffer
        # This significantly reduces DeepSeek response time
        llm_response = _call_llm_gateway_api(
            prompt_text=composer_prompt,
            model_name=model,
            temperature_value=0.2,  # Lower for more consistent output
            max_tokens_value=4000,  # Reduced from 8000 - plans don't need more
        )
        observe_external_call(
            service="llm_gateway",
            operation="composer_plan",
            duration=time.perf_counter() - llm_start,
            success=True,
        )

        choices = llm_response.get("choices", [])
        if not choices:
            raise RuntimeError("No response from LLM Gateway")

        development_plan = choices[0].get("message", {}).get("content", "")

        if not development_plan or len(development_plan) < 500:
            raise RuntimeError(
                f"LLM generated insufficient plan (length: {len(development_plan)})"
            )

        logger.info(
            "[Composer] Plan generated successfully | length=%s chars | tokens=%s | model=%s",
            len(development_plan),
            llm_response.get("usage", {}).get("total_tokens", 0),
            llm_response.get("model", model),
        )

        logs["composer"] = (
            f"Generated comprehensive development plan ({len(development_plan)} chars, "
            f"model: {llm_response.get('model', model)})"
        )


        acceptance_criteria = []
        try:
            import re

            ac_section = re.search(
                r"## 2\. ACCEPTANCE CRITERIA\s*(.*?)(?=##|\Z)",
                development_plan,
                re.DOTALL | re.IGNORECASE,
            )
            if ac_section:
                ac_text = ac_section.group(1)
                criteria_lines = re.findall(
                    r"^[\s]*[-*\d]+\.?\s+(.+)$", ac_text, re.MULTILINE
                )
                acceptance_criteria = [c.strip() for c in criteria_lines if c.strip()]
        except Exception:
            logger.warning("[Composer] Could not extract acceptance criteria: {e}")

        if not acceptance_criteria:
            acceptance_criteria = (
                constraints if constraints else ["Code must be functional and complete"]
            )

        logger.info(
            "[Composer] Extracted %s acceptance criteria",
            len(acceptance_criteria),
        )

        plan_items = []
        try:
            items_section = re.search(
                r"## 3\. EXECUTABLE ITEMS.*?\n\n(.*?)(?=## 4\.|\Z)",
                development_plan,
                re.DOTALL | re.IGNORECASE,
            )

            if items_section:
                items_text = items_section.group(1)

                item_blocks = re.split(r'### ITEM \d+:', items_text)

                for idx, item_block in enumerate(item_blocks[1:], 1):  # Skip first empty split
                    item_lines = item_block.strip().split('\n')

                    title = item_lines[0].strip() if item_lines else f"Item {idx}"

                    goal_match = re.search(r'\*\*Goal:\*\*\s*(.+)', item_block)
                    goal = goal_match.group(1).strip() if goal_match else ""

                    files = []
                    files_section = re.search(
                        r'\*\*Files to create/modify:\*\*\s*(.*?)(?=\*\*|$)',
                        item_block,
                        re.DOTALL
                    )
                    if files_section:
                        file_lines = files_section.group(1).strip().split('\n')
                        for line in file_lines:
                            line = line.strip()
                            if line.startswith('-'):
                                file_match = re.match(r'-\s*([^\s]+)\s*\(([^)]+)\)\s*-\s*(.+)', line)
                                if file_match:
                                    files.append({
                                        "path": file_match.group(1).strip(),
                                        "action": file_match.group(2).strip(),
                                        "purpose": file_match.group(3).strip()
                                    })

                    deps_match = re.search(r'\*\*Dependencies:\*\*\s*(.+)', item_block)
                    dependencies = deps_match.group(1).strip() if deps_match else "None"

                    validation_match = re.search(r'\*\*Validation:\*\*\s*(.+)', item_block)
                    validation = validation_match.group(1).strip() if validation_match else ""

                    plan_items.append({
                        "item_number": idx,
                        "title": title,
                        "goal": goal,
                        "files": files,
                        "dependencies": dependencies,
                        "validation": validation,
                        "status": "pending"  # pending | in_progress | completed
                    })

                logger.info(
                    "[Composer] Extracted %s executable items from plan",
                    len(plan_items),
                )

                for item in plan_items[:3]:
                    logger.info(
                        "[Composer] Item %s: %s | files=%s",
                        item["item_number"],
                        item["title"],
                        len(item["files"])
                    )
            else:
                raise ValueError("EXECUTABLE ITEMS section missing from composer plan")

        except Exception as e:
            logger.error(f"[Composer] Error extracting executable items: {e}", exc_info=True)
            raise

        technical_specifications = {
            "stack": recommended_stack,
            "quality_attributes": quality_attributes,
            "risks": risks,
            "actions": actions,
            "jira_tasks_count": len(jira_tasks),
            "confluence_docs_count": len(confluence_docs),
            "context_sources": {
                "qdrant": len(context_chunks),
                "jira": len(jira_tasks),
                "confluence": len(confluence_docs),
        "minio": 0,
            },
        }

        _emit(
            "developer.composer_completed",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "plan_length": len(development_plan),
                "acceptance_criteria_count": len(acceptance_criteria),
                "plan_items_count": len(plan_items),
                "model": llm_response.get("model", model),
            },
        )

        logger.info(
            "[Composer] Composer node completed successfully | plan_length=%s | criteria=%s | items=%s",
            len(development_plan),
            len(acceptance_criteria),
            len(plan_items),
        )

        notification_email = state.get("notification_email") or _resolve_notification_email(
            state.get("session_id")
        )
        if notification_email:
            try:
                from app.services.utils.email_notifications import send_notification_email

                logger.info(
                    "[Composer] Sending kickoff email | to=%s | items=%s",
                    notification_email,
                    len(plan_items),
                )

                estimated_minutes = len(plan_items) * 15
                estimated_hours = estimated_minutes // 60
                estimated_mins_remainder = estimated_minutes % 60

                if estimated_hours > 0:
                    time_estimate = f"{estimated_hours} hora{'s' if estimated_hours > 1 else ''}"
                    if estimated_mins_remainder > 0:
                        time_estimate += f" y {estimated_mins_remainder} minutos"
                else:
                    time_estimate = f"{estimated_minutes} minutos"

                email_data = build_start_email(
                    project_name=project_name,
                    plan_items=plan_items,
                    time_estimate=time_estimate,
                )

                sent = send_notification_email(
                    notification_email,
                    email_data["subject"],
                    email_data["text_body"],
                    email_data["html_body"]
                )

                logs["notification_email_kickoff"] = "sent" if sent else "failed"

                logger.info(
                    "[Composer] Kickoff email status | to=%s | sent=%s",
                    notification_email,
                    sent,
                )
            except Exception as email_exc:
                logger.warning(
                    "[Composer] Failed to send kickoff email | error=%s",
                    str(email_exc),
                    exc_info=True,
                )
                logs["notification_email_kickoff"] = f"error: {str(email_exc)}"

        success = True
        return {
            "development_plan": development_plan,
            "acceptance_criteria": acceptance_criteria,
            "technical_specifications": technical_specifications,
            "plan_items": plan_items,
            "current_item_index": 0,  # Start with first item
            "completed_items": [],  # No items completed yet
            "logs": logs,
        }

    except Exception as exc:
        observe_external_call(
            service="llm_gateway",
            operation="composer_plan",
            duration=0.0,
            success=False,
        )
        error_msg = f"Composer failed: {str(exc)}"
        logger.error(f"[Composer] {error_msg}", exc_info=True)

        logs["composer_error"] = error_msg

        _emit(
            "developer.composer_failed",
            {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": error_msg},
        )
        raise
    finally:
        duration = time.perf_counter() - start_time
        observe_node_duration(
            node="composer",
            duration=duration,
            success=success,
        )
        record_node_duration(state.get("thread_id"), "composer", duration, success)
