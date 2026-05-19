"""Configuration for MCP Atlassian Server.

This module handles all configuration for the MCP server, including:
- Atlassian credentials (Jira and Confluence)
- Server settings
- Feature flags
"""

import os
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """MCP Server settings loaded from environment variables."""

    # ============================================
    # JIRA CONFIGURATION
    # ============================================
    jira_url: Optional[str] = Field(
        default=None,
        description="Jira URL (e.g., https://your-domain.atlassian.net)",
    )
    jira_username: Optional[str] = Field(
        default=None,
        description="Jira username/email (for Jira Cloud)",
        alias="ATLASSIAN_USERNAME",
    )
    jira_api_token: Optional[str] = Field(
        default=None,
        description="Jira API token (for Jira Cloud)",
        alias="ATLASSIAN_API_TOKEN",
    )
    jira_personal_token: Optional[str] = Field(
        default=None,
        description="Jira Personal Access Token (for Jira Server/Data Center)",
    )
    jira_ssl_verify: bool = Field(
        default=True,
        description="Verify SSL certificates for Jira Server/Data Center",
    )
    jira_projects_filter: Optional[str] = Field(
        default=None,
        description="Comma-separated list of Jira project keys to filter",
    )

    # ============================================
    # CONFLUENCE CONFIGURATION
    # ============================================
    confluence_url: Optional[str] = Field(
        default=None,
        description="Confluence URL (e.g., https://your-domain.atlassian.net/wiki)",
    )
    confluence_username: Optional[str] = Field(
        default=None,
        description="Confluence username/email",
        alias="ATLASSIAN_USERNAME",
    )
    confluence_api_token: Optional[str] = Field(
        default=None,
        description="Confluence API token",
        alias="ATLASSIAN_API_TOKEN",
    )
    confluence_personal_token: Optional[str] = Field(
        default=None,
        description="Confluence Personal Access Token (for Server/Data Center)",
    )
    confluence_ssl_verify: bool = Field(
        default=True,
        description="Verify SSL certificates for Confluence Server/Data Center",
    )
    confluence_spaces_filter: Optional[str] = Field(
        default=None,
        description="Comma-separated list of Confluence space keys to filter",
    )

    # ============================================
    # OAUTH 2.0 CONFIGURATION (Cloud only)
    # ============================================
    oauth_client_id: Optional[str] = Field(
        default=None,
        description="OAuth 2.0 client ID for Atlassian Cloud",
        alias="ATLASSIAN_OAUTH_CLIENT_ID",
    )
    oauth_client_secret: Optional[str] = Field(
        default=None,
        description="OAuth 2.0 client secret for Atlassian Cloud",
        alias="ATLASSIAN_OAUTH_CLIENT_SECRET",
    )
    oauth_redirect_uri: Optional[str] = Field(
        default=None,
        description="OAuth 2.0 redirect URI",
        alias="ATLASSIAN_OAUTH_REDIRECT_URI",
    )
    oauth_scope: Optional[str] = Field(
        default=None,
        description="OAuth 2.0 scopes (space-separated)",
        alias="ATLASSIAN_OAUTH_SCOPE",
    )
    oauth_cloud_id: Optional[str] = Field(
        default=None,
        description="Atlassian Cloud ID for OAuth 2.0",
        alias="ATLASSIAN_OAUTH_CLOUD_ID",
    )
    oauth_access_token: Optional[str] = Field(
        default=None,
        description="Pre-existing OAuth 2.0 access token",
        alias="ATLASSIAN_OAUTH_ACCESS_TOKEN",
    )

    # ============================================
    # GITHUB MCP CONFIGURATION
    # ============================================
    github_token: Optional[str] = Field(
        default=None,
        description="GitHub Personal Access Token",
        alias="GITHUB_TOKEN",
    )
    github_mcp_url: str = Field(
        default="http://mcp-proxy:8002",
        description="URL of the GitHub MCP proxy service",
        alias="GITHUB_MCP_URL",
    )

    # ============================================
    # CREDENTIALS VAULT CONFIGURATION
    # ============================================
    vault_service_url: str = Field(
        default="http://credentials-vault-service:8210",
        description="URL of the Credentials Vault service",
        alias="VAULT_SERVICE_URL",
    )
    vault_enabled: bool = Field(
        default=True,
        description="Enable vault credentials instead of environment variables",
        alias="VAULT_ENABLED",
    )
    vault_project_id: Optional[str] = Field(
        default=None,
        description="Default project ID for vault credential resolution",
        alias="VAULT_PROJECT_ID",
    )

    # ============================================
    # SERVER CONFIGURATION
    # ============================================
    host: str = Field(
        default="0.0.0.0",
        description="Host to bind to",
    )
    port: int = Field(
        default=8001,
        description="Port to listen on",
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR)",
    )

    # ============================================
    # FEATURE FLAGS
    # ============================================
    read_only: bool = Field(
        default=False,
        description="Run in read-only mode (disables all write operations)",
        alias="READ_ONLY_MODE",
    )
    enabled_tools: Optional[str] = Field(
        default=None,
        description="Comma-separated list of tools to enable (enables all if not specified)",
    )

    # ============================================
    # DEBUG
    # ============================================
    enable_debugpy: bool = Field(
        default=False,
        description="Enable remote debugging with debugpy",
    )
    debugpy_port: int = Field(
        default=5687,
        description="Port for debugpy remote debugging",
    )

    class Config:
        """Pydantic configuration."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        # Allow field population by both field name and alias
        populate_by_name = True

    def is_jira_configured(self) -> bool:
        """Check if Jira is properly configured.
        
        If vault is enabled, returns True (credentials will be resolved from vault).
        Otherwise, checks for environment variables.
        """
        # If vault is enabled, assume Jira can be configured via vault
        if self.vault_enabled:
            return True
        
        # Fallback to environment variable check
        if not self.jira_url:
            return False

        # Check authentication
        has_basic_auth = bool(self.jira_username and self.jira_api_token)
        has_personal_token = bool(self.jira_personal_token)
        has_oauth = bool(self.oauth_cloud_id and self.oauth_access_token)

        return has_basic_auth or has_personal_token or has_oauth

    def is_confluence_configured(self) -> bool:
        """Check if Confluence is properly configured.
        
        If vault is enabled, returns True (credentials will be resolved from vault).
        Otherwise, checks for environment variables.
        """
        # If vault is enabled, assume Confluence can be configured via vault
        if self.vault_enabled:
            return True
        
        # Fallback to environment variable check
        if not self.confluence_url:
            return False

        # Check authentication
        has_basic_auth = bool(self.confluence_username and self.confluence_api_token)
        has_personal_token = bool(self.confluence_personal_token)
        has_oauth = bool(self.oauth_cloud_id and self.oauth_access_token)

        return has_basic_auth or has_personal_token or has_oauth

    def get_jira_auth(self) -> tuple[str, str] | str | None:
        """Get Jira authentication credentials.

        Returns:
            - Tuple (username, token) for basic auth
            - String token for personal access token
            - None if no auth configured
        """
        if self.jira_username and self.jira_api_token:
            return (self.jira_username, self.jira_api_token)
        elif self.jira_personal_token:
            return self.jira_personal_token
        elif self.oauth_access_token:
            return f"Bearer {self.oauth_access_token}"
        return None

    def get_confluence_auth(self) -> tuple[str, str] | str | None:
        """Get Confluence authentication credentials.

        Returns:
            - Tuple (username, token) for basic auth
            - String token for personal access token
            - None if no auth configured
        """
        if self.confluence_username and self.confluence_api_token:
            return (self.confluence_username, self.confluence_api_token)
        elif self.confluence_personal_token:
            return self.confluence_personal_token
        elif self.oauth_access_token:
            return f"Bearer {self.oauth_access_token}"
        return None

    def is_github_configured(self) -> bool:
        """Check if GitHub is properly configured.
        
        Returns:
            bool: True if GITHUB_TOKEN is set or vault is enabled
        """
        has_token = self.github_token is not None and self.github_token != ""
        vault_enabled = self.vault_enabled
        return has_token or vault_enabled


# Global settings instance
settings = Settings()