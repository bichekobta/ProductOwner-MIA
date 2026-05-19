"""GitHub Client - Shared library for interacting with GitHub MCP."""

from .client import (
    push_code_to_github,
    create_github_pull_request,
    ensure_github_repository,
)
from .exceptions import GitHubIntegrationError

__all__ = [
    "push_code_to_github",
    "create_github_pull_request",
    "ensure_github_repository",
    "GitHubIntegrationError",
]
