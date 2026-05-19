"""Jira Get Issue Tool.

MCP tool for getting details of a specific Jira issue.
"""

import logging
from typing import Any, Dict

from ..exceptions import JiraError, JiraNotFoundError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.get_issue")


async def get_jira_issue(issue_key: str) -> Dict[str, Any]:
    """Get details of a specific Jira issue.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key (e.g., "KAN-123")

    Returns:
        Dictionary with issue details:
        {
            "key": "KAN-123",
            "id": "10001",
            "summary": "Issue title",
            "description": "Issue description",
            "status": "To Do",
            "type": "Task",
            "priority": "Medium",
            "assignee": "John Doe",
            "reporter": "Jane Smith",
            "created": "2025-10-05T10:00:00Z",
            "updated": "2025-10-05T12:00:00Z",
            "labels": ["backend", "api"],
            "url": "https://..."
        }

    Raises:
        JiraNotFoundError: If issue not found
        JiraError: If retrieval fails
    """
    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    # Get Jira client
    client = get_jira_client()

    # Get issue
    logger.info(f"Getting issue: {issue_key}")
    
    try:
        issue = client.jira.issue(issue_key.strip().upper())
        
        fields = issue.get("fields", {})
        
        # Extract assignee
        assignee = fields.get("assignee")
        assignee_name = assignee.get("displayName") if assignee else None
        
        # Extract reporter
        reporter = fields.get("reporter")
        reporter_name = reporter.get("displayName") if reporter else None
        
        # Extract description (handle ADF format)
        description_obj = fields.get("description")
        description = ""
        if description_obj and isinstance(description_obj, dict):
            # Extract text from ADF format
            content = description_obj.get("content", [])
            text_parts = []
            for block in content:
                if block.get("type") == "paragraph":
                    para_content = block.get("content", [])
                    for item in para_content:
                        if item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
            description = "\n".join(text_parts)
        elif isinstance(description_obj, str):
            description = description_obj
        
        result = {
            "key": issue.get("key"),
            "id": issue.get("id"),
            "summary": fields.get("summary", ""),
            "description": description,
            "status": fields.get("status", {}).get("name", ""),
            "type": fields.get("issuetype", {}).get("name", ""),
            "priority": fields.get("priority", {}).get("name") if fields.get("priority") else None,
            "assignee": assignee_name,
            "reporter": reporter_name,
            "created": fields.get("created"),
            "updated": fields.get("updated"),
            "labels": fields.get("labels", []),
            "url": f"{client.url}/browse/{issue.get('key')}",
        }
        
        # Add parent info if exists (full object with key and summary)
        parent = fields.get("parent")
        if parent:
            parent_fields = parent.get("fields", {})
            result["parent"] = {
                "key": parent.get("key"),
                "summary": parent_fields.get("summary", ""),
                "type": parent_fields.get("issuetype", {}).get("name", ""),
            }
        
        logger.info(f"✅ Issue retrieved: {issue_key}")
        return result
        
    except Exception as e:
        if "does not exist" in str(e).lower() or "issue does not exist" in str(e).lower():
            raise JiraNotFoundError(f"Issue {issue_key} not found")
        logger.error(f"Failed to get issue: {str(e)}")
        raise JiraError(f"Failed to get issue: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "get_jira_issue"
TOOL_DESCRIPTION = "Get details of a specific Jira issue"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key (e.g., 'KAN-123')",
        "required": True,
    },
]