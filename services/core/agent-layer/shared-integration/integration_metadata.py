"""Shared integration metadata management for all agents.

This module provides reusable functions for updating project integration metadata
(Jira, Confluence, GitHub URLs) that are needed for cascading delete functionality.

Any agent (Owner, Architect, Developer, etc.) can use these functions to save
external resource URLs after creating them.
"""

import logging
import os
from typing import Optional
from uuid import UUID

import httpx

logger = logging.getLogger(__name__)


async def update_project_integration_metadata(
    project_id: str | UUID,
    jira_project_key: Optional[str] = None,
    confluence_space_key: Optional[str] = None,
    github_repo_url: Optional[str] = None,
) -> bool:
    """
    Update project metadata with integration keys for cascading delete support.
    
    This function is called by any agent after creating external resources
    (Jira projects, Confluence spaces, GitHub repos) to save the identifiers
    so they can be deleted when the project is removed.
    
    Args:
        project_id: UUID of the project in storage-service
        jira_project_key: Jira project key (e.g., "PROJ")
        confluence_space_key: Confluence space key (e.g., "PROJ")
        github_repo_url: GitHub repository URL (e.g., "https://github.com/user/repo")
    
    Returns:
        True if update was successful, False otherwise
        
    Example:
        # Called by Developer Agent after creating GitHub repo
        success = await update_project_integration_metadata(
            project_id="123e4567-e89b-12d3-a456-426614174000",
            github_repo_url="https://github.com/myorg/my-project"
        )
        
        # Called by Owner Agent after creating Jira/Confluence
        success = await update_project_integration_metadata(
            project_id="123e4567-e89b-12d3-a456-426614174000",
            jira_project_key="PROJ",
            confluence_space_key="PROJ"
        )
    """
    try:
        storage_service_url = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")
        
        if not any([jira_project_key, confluence_space_key, github_repo_url]):
            logger.info(
                "[IntegrationMetadata] No metadata to update | project_id=%s",
                project_id,
            )
            return True
        
        update_payload = {}
        if jira_project_key:
            update_payload["jira_project_key"] = jira_project_key
        if confluence_space_key:
            update_payload["confluence_space_key"] = confluence_space_key
        if github_repo_url:
            update_payload["github_repo_url"] = github_repo_url
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.patch(
                f"{storage_service_url}/v1/projects/{project_id}",
                json=update_payload
            )
            response.raise_for_status()
            
            logger.info(
                "[IntegrationMetadata] ✅ Updated project metadata | project_id=%s | jira=%s | confluence=%s | github=%s",
                project_id,
                bool(jira_project_key),
                bool(confluence_space_key),
                bool(github_repo_url),
            )
            return True
    except httpx.HTTPStatusError as e:
        logger.error(
            "[IntegrationMetadata] Failed to update metadata (HTTP %s): %s",
            e.response.status_code,
            e.response.text,
        )
        return False
    except Exception as e:
        logger.error(
            "[IntegrationMetadata] Failed to update metadata: %s",
            e,
        )
        return False
