"""Custom exceptions for GitHub integration."""


class GitHubIntegrationError(Exception):
    """Base exception for GitHub integration errors."""
    pass


class GitHubRepositoryNotFoundError(GitHubIntegrationError):
    """Raised when the target repository doesn't exist."""
    pass


class GitHubAuthenticationError(GitHubIntegrationError):
    """Raised when GitHub authentication fails."""
    pass


class GitHubPushError(GitHubIntegrationError):
    """Raised when pushing code to GitHub fails."""
    pass

