"""Jira Get Project Issues Tool.

MCP tool for listing all issues in a Jira project.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.get_project_issues")


async def get_jira_project_issues(
    project_key: str,
    status: Optional[str] = None,
    issue_type: Optional[str] = None,
    max_results: int = 100,
) -> Dict[str, Any]:
    """Get all issues from a Jira project.

    This is the main tool function that will be registered with the MCP server.

    Args:
        project_key: Jira project key (e.g., "KAN")
        status: Filter by status (optional, e.g., "To Do", "In Progress", "Done")
        issue_type: Filter by type (optional, e.g., "Epic", "Task", "Subtask")
        max_results: Maximum results to return (default: 100, max: 500)

    Returns:
        Dictionary with project issues:
        {
            "project_key": "KAN",
            "total": 25,
            "issues": [
                {
                    "key": "KAN-1",
                    "summary": "...",
                    "status": "To Do",
                    "type": "Task",
                    "url": "..."
                }
            ],
            "stats": {
                "by_status": {"To Do": 10, "In Progress": 5, "Done": 10},
                "by_type": {"Epic": 3, "Task": 20, "Subtask": 2}
            }
        }

    Raises:
        JiraError: If retrieval fails
    """
    # Validate inputs
    if not project_key or not project_key.strip():
        raise JiraError("project_key is required")

    # Limit max_results
    if max_results > 500:
        logger.warning(f"max_results {max_results} exceeds limit, capping at 500")
        max_results = 500

    # Get Jira client
    client = get_jira_client()

    # Build JQL query
    jql_parts = [f"project = {project_key.strip().upper()}"]

    if status:
        jql_parts.append(f'status = "{status}"')

    if issue_type:
        jql_parts.append(f'type = "{issue_type}"')

    # Join with AND, then add ORDER BY separately (not part of AND chain)
    jql = " AND ".join(jql_parts) + " ORDER BY created DESC"

    logger.info(f"Getting project issues: {jql}")

    try:
        # Search issues
        issues = await client.search_issues(jql=jql, max_results=max_results)

        # Calculate stats
        stats = {"by_status": {}, "by_type": {}}

        for issue in issues:
            # Count by status
            issue_status = issue.get("status", "Unknown")
            stats["by_status"][issue_status] = (
                stats["by_status"].get(issue_status, 0) + 1
            )

            # Count by type
            issue_type_val = issue.get("type", "Unknown")
            stats["by_type"][issue_type_val] = (
                stats["by_type"].get(issue_type_val, 0) + 1
            )

        logger.info(f"✅ Found {len(issues)} issues in project {project_key}")

        return {
            "project_key": project_key.strip().upper(),
            "total": len(issues),
            "issues": issues,
            "stats": stats,
        }

    except Exception as e:
        logger.error(f"Failed to get project issues: {str(e)}")
        raise JiraError(f"Failed to get project issues: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "get_jira_project_issues"
TOOL_DESCRIPTION = "Get all issues from a Jira project with optional filters"
TOOL_PARAMETERS = [
    {
        "name": "project_key",
        "type": "string",
        "description": "Jira project key (e.g., 'KAN')",
        "required": True,
    },
    {
        "name": "status",
        "type": "string",
        "description": "Filter by status (optional, e.g., 'To Do', 'In Progress', 'Done')",
        "required": False,
    },
    {
        "name": "issue_type",
        "type": "string",
        "description": "Filter by type (optional, e.g., 'Epic', 'Task', 'Subtask')",
        "required": False,
    },
    {
        "name": "max_results",
        "type": "number",
        "description": "Maximum results to return (default: 100, max: 500)",
        "required": False,
    },
]