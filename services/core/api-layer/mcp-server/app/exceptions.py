"""Custom exceptions for MCP Atlassian Server."""


class MCPAtlassianError(Exception):
    """Base exception for MCP Atlassian errors."""

    pass


class AuthenticationError(MCPAtlassianError):
    """Raised when authentication fails."""

    pass


class ConfigurationError(MCPAtlassianError):
    """Raised when configuration is invalid or missing."""

    pass


class JiraError(MCPAtlassianError):
    """Base exception for Jira-related errors."""

    pass


class JiraAuthenticationError(AuthenticationError, JiraError):
    """Raised when Jira authentication fails."""

    pass


class JiraNotFoundError(JiraError):
    """Raised when a Jira resource is not found."""

    pass


class JiraPermissionError(JiraError):
    """Raised when user lacks permission for Jira operation."""

    pass


class ConfluenceError(MCPAtlassianError):
    """Base exception for Confluence-related errors."""

    pass


class ConfluenceAuthenticationError(AuthenticationError, ConfluenceError):
    """Raised when Confluence authentication fails."""

    pass


class ConfluenceNotFoundError(ConfluenceError):
    """Raised when a Confluence resource is not found."""

    pass


class ConfluencePermissionError(ConfluenceError):
    """Raised when user lacks permission for Confluence operation."""

    pass


class ToolExecutionError(MCPAtlassianError):
    """Raised when a tool execution fails."""

    pass


class ReadOnlyModeError(MCPAtlassianError):
    """Raised when attempting a write operation in read-only mode."""

    pass