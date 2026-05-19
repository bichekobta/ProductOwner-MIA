"""Atlassian Client - Shared integration library for IA Factory."""

from .client import create_atlassian_artifacts
from .confluence import create_confluence_documentation
from .exceptions import AtlassianIntegrationError
from .jira import create_jira_epics_and_stories

__version__ = "0.1.0"

__all__ = [
    "create_atlassian_artifacts",
    "create_confluence_documentation",
    "create_jira_epics_and_stories",
    "AtlassianIntegrationError",
]

