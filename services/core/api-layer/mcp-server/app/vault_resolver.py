"""Credentials Vault Resolver for MCP Server.

This module provides utilities to resolve credentials from the Credentials Vault
service instead of using environment variables directly.
"""

import logging
from typing import Any, Dict, Optional
from uuid import UUID

import httpx

from .config import settings

logger = logging.getLogger("mcp-atlassian.vault_resolver")


class VaultCredentials:
    """Resolved credentials from vault."""

    def __init__(self, data: Dict[str, Any]):
        """Initialize from vault response."""
        self.credential_id = UUID(data["credential_id"])
        self.url = data.get("url")
        self.username = data.get("username")
        self.api_token = data.get("api_token")
        self.personal_token = data.get("personal_token")
        self.oauth_client_id = data.get("oauth_client_id")
        self.oauth_client_secret = data.get("oauth_client_secret")
        self.oauth_access_token = data.get("oauth_access_token")
        self.oauth_cloud_id = data.get("oauth_cloud_id")
        self.oauth_scope = data.get("oauth_scope")
        self.metadata = data.get("metadata", {})
        self.source = data.get("source", "unknown")
        self.expires_at = data.get("expires_at")

    def get_auth(self) -> tuple[str, str] | str | None:
        """Get authentication credentials in format compatible with Jira client.

        Returns:
            - Tuple (username, token) for basic auth
            - String token for personal access token
            - None if no auth configured
        """
        if self.username and self.api_token:
            return (self.username, self.api_token)
        elif self.personal_token:
            return self.personal_token
        elif self.oauth_access_token:
            return f"Bearer {self.oauth_access_token}"
        return None


async def resolve_jira_credentials(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None
) -> Optional[VaultCredentials]:
    """Resolve Jira credentials from vault.

    Resolution priority:
    1. Project-specific credentials (if project_id provided)
    2. User-specific credentials (if user_id provided)
    3. Global credentials

    Args:
        project_id: Project ID for project-specific credentials
        user_id: User ID for user-specific credentials

    Returns:
        VaultCredentials if found, None otherwise

    Raises:
        httpx.HTTPError: If vault service is unreachable
    """
    if not settings.vault_enabled:
        logger.debug("Vault disabled, using environment variables")
        return None

    # Use default project_id from settings if not provided
    if not project_id and settings.vault_project_id:
        project_id = settings.vault_project_id

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Build query parameters
            params = {"type": "jira"}
            if project_id:
                params["project_id"] = project_id
            if user_id:
                params["user_id"] = user_id

            url = f"{settings.vault_service_url}/v1/mcp/resolve"

            logger.info(
                f"Resolving Jira credentials from vault | "
                f"project_id={project_id} | user_id={user_id} | url={url}"
            )

            response = await client.get(url, params=params)

            if response.status_code == 404:
                logger.warning(
                    f"No Jira credentials found in vault | "
                    f"project_id={project_id} | user_id={user_id}"
                )
                return None

            response.raise_for_status()
            data = response.json()

            credentials = VaultCredentials(data)
            logger.info(
                f"✅ Jira credentials resolved from vault | "
                f"source={credentials.source} | credential_id={credentials.credential_id}"
            )

            return credentials

    except httpx.HTTPStatusError as e:
        logger.error(
            f"❌ HTTP error resolving Jira credentials from vault: "
            f"{e.response.status_code} - {e.response.text}"
        )
        raise
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error resolving Jira credentials from vault: {e}")
        raise
    except Exception as e:
        logger.error(
            f"❌ Unexpected error resolving Jira credentials from vault: {e}",
            exc_info=True
        )
        raise


async def resolve_confluence_credentials(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None
) -> Optional[VaultCredentials]:
    """Resolve Confluence credentials from vault.

    Resolution priority:
    1. Project-specific credentials (if project_id provided)
    2. User-specific credentials (if user_id provided)
    3. Global credentials

    Args:
        project_id: Project ID for project-specific credentials
        user_id: User ID for user-specific credentials

    Returns:
        VaultCredentials if found, None otherwise

    Raises:
        httpx.HTTPError: If vault service is unreachable
    """
    if not settings.vault_enabled:
        logger.debug("Vault disabled, using environment variables")
        return None

    # Use default project_id from settings if not provided
    if not project_id and settings.vault_project_id:
        project_id = settings.vault_project_id

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Build query parameters
            params = {"type": "confluence"}
            if project_id:
                params["project_id"] = project_id
            if user_id:
                params["user_id"] = user_id

            url = f"{settings.vault_service_url}/v1/mcp/resolve"

            logger.info(
                f"Resolving Confluence credentials from vault | "
                f"project_id={project_id} | user_id={user_id} | url={url}"
            )

            response = await client.get(url, params=params)

            if response.status_code == 404:
                logger.warning(
                    f"No Confluence credentials found in vault | "
                    f"project_id={project_id} | user_id={user_id}"
                )
                return None

            response.raise_for_status()
            data = response.json()

            credentials = VaultCredentials(data)
            logger.info(
                f"✅ Confluence credentials resolved from vault | "
                f"source={credentials.source} | credential_id={credentials.credential_id}"
            )

            return credentials

    except httpx.HTTPStatusError as e:
        logger.error(
            f"❌ HTTP error resolving Confluence credentials from vault: "
            f"{e.response.status_code} - {e.response.text}"
        )
        raise
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error resolving Confluence credentials from vault: {e}")
        raise
    except Exception as e:
        logger.error(
            f"❌ Unexpected error resolving Confluence credentials from vault: {e}",
            exc_info=True
        )
        raise


async def resolve_github_credentials(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None
) -> Optional[VaultCredentials]:
    """Resolve GitHub credentials from vault.

    Resolution priority:
    1. Project-specific credentials (if project_id provided)
    2. User-specific credentials (if user_id provided)
    3. Global credentials

    Args:
        project_id: Project ID for project-specific credentials
        user_id: User ID for user-specific credentials

    Returns:
        VaultCredentials if found, None otherwise

    Raises:
        httpx.HTTPError: If vault service is unreachable
    """
    if not settings.vault_enabled:
        logger.debug("Vault disabled, using environment variables")
        return None

    # Use default project_id from settings if not provided
    if not project_id and settings.vault_project_id:
        project_id = settings.vault_project_id

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Build query parameters
            params = {"type": "github"}
            if project_id:
                params["project_id"] = project_id
            if user_id:
                params["user_id"] = user_id

            url = f"{settings.vault_service_url}/v1/mcp/resolve"

            logger.info(
                f"Resolving GitHub credentials from vault | "
                f"project_id={project_id} | user_id={user_id} | url={url}"
            )

            response = await client.get(url, params=params)

            if response.status_code == 404:
                logger.warning(
                    f"No GitHub credentials found in vault | "
                    f"project_id={project_id} | user_id={user_id}"
                )
                return None

            response.raise_for_status()
            data = response.json()

            credentials = VaultCredentials(data)
            logger.info(
                f"✅ GitHub credentials resolved from vault | "
                f"source={credentials.source} | credential_id={credentials.credential_id}"
            )

            return credentials

    except httpx.HTTPStatusError as e:
        logger.error(
            f"❌ HTTP error resolving GitHub credentials from vault: "
            f"{e.response.status_code} - {e.response.text}"
        )
        raise
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error resolving GitHub credentials from vault: {e}")
        raise
    except Exception as e:
        logger.error(
            f"❌ Unexpected error resolving GitHub credentials from vault: {e}",
            exc_info=True
        )
        raise
