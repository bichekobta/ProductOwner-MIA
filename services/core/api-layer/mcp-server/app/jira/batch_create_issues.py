"""Jira Batch Create Issues Tool.

MCP tool for creating multiple Jira issues in a single operation.
"""

import logging
from typing import Any, Dict, List

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.batch_create_issues")


async def batch_create_jira_issues(
    project_key: str,
    issues: List[Dict[str, Any]],
    read_only: bool = False,
) -> Dict[str, Any]:
    """Create multiple Jira issues in batch.

    This is the main tool function that will be registered with the MCP server.

    Args:
        project_key: Jira project key (e.g., "KAN")
        issues: List of issue definitions, each with:
            - summary (required)
            - issue_type (optional, default: "Task") - "Epic", "Task", "Subtask"
            - description (optional)
            - parent_key (optional) - For Tasks/Subtasks
            - labels (optional)
            - priority (optional)
        read_only: If True, will not actually create (dry-run)

    Returns:
        Dictionary with batch creation results:
        {
            "total": 10,
            "created": 10,
            "failed": 0,
            "issues": [
                {"key": "KAN-10", "summary": "...", "url": "..."},
                ...
            ],
            "errors": []
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If batch creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create {len(issues)} issues in {project_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Batch issue creation is disabled."
        )

    # Validate inputs
    if not project_key or not project_key.strip():
        raise JiraError("project_key is required")

    if not issues or len(issues) == 0:
        raise JiraError("issues list cannot be empty")

    if len(issues) > 100:
        raise JiraError("Cannot create more than 100 issues at once")

    # Get Jira client
    client = get_jira_client()

    logger.info(f"Batch creating {len(issues)} issues in project {project_key}")

    created_issues = []
    errors = []

    # Create issues one by one (Jira API doesn't have true batch endpoint)
    for i, issue_def in enumerate(issues, 1):
        try:
            summary = issue_def.get("summary")
            if not summary:
                errors.append(f"Issue {i}: summary is required")
                continue

            issue_type = issue_def.get("issue_type", "Task").lower()
            description = issue_def.get("description", "")
            parent_key = issue_def.get("parent_key")
            labels = issue_def.get("labels", [])
            priority = issue_def.get("priority")

            # Create based on type
            if issue_type == "epic":
                result = await client.create_epic(
                    project_key=project_key.strip().upper(),
                    summary=summary,
                    description=description,
                    labels=labels,
                )
            elif issue_type == "subtask":
                if not parent_key:
                    errors.append(f"Issue {i}: parent_key required for subtask")
                    continue
                result = await client.create_subtask(
                    parent_key=parent_key.strip().upper(),
                    summary=summary,
                    description=description,
                    labels=labels,
                )
            else:  # Task (default)
                result = await client.create_task(
                    project_key=project_key.strip().upper(),
                    summary=summary,
                    description=description,
                    parent_key=parent_key.strip().upper() if parent_key else None,
                    labels=labels,
                    priority=priority,
                )

            created_issues.append(result)
            logger.info(f"  [{i}/{len(issues)}] Created: {result['key']}")

        except Exception as e:
            error_msg = f"Issue {i} ({issue_def.get('summary', 'unknown')}): {str(e)}"
            errors.append(error_msg)
            logger.error(f"  [{i}/{len(issues)}] Failed: {str(e)}")

    logger.info(
        f"✅ Batch creation completed: {len(created_issues)} created, {len(errors)} failed"
    )

    return {
        "total": len(issues),
        "created": len(created_issues),
        "failed": len(errors),
        "issues": created_issues,
        "errors": errors,
    }


# Tool metadata for MCP registration
TOOL_NAME = "batch_create_jira_issues"
TOOL_DESCRIPTION = "Create multiple Jira issues in batch (up to 100 issues)"
TOOL_PARAMETERS = [
    {
        "name": "project_key",
        "type": "string",
        "description": "Jira project key (e.g., 'KAN')",
        "required": True,
    },
    {
        "name": "issues",
        "type": "array",
        "description": "List of issue definitions (each with summary, issue_type, description, parent_key, labels, priority)",
        "required": True,
    },
]