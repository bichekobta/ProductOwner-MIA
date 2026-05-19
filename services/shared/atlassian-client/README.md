# Atlassian Client

Shared library for Atlassian integration (Confluence & Jira) used across IA Factory agents.

## Features

- **Confluence**: Create and update documentation pages
- **Jira**: Create epics, user stories, and manage issues
- **Module Grouping**: Intelligent requirement analysis and organization

## Usage

```python
from atlassian_client.jira import create_jira_epics_and_stories
from atlassian_client.confluence import create_confluence_documentation

# Create Confluence page
confluence_result = await create_confluence_documentation(
    mcp_hub_url="http://mcp-hub:8001",
    space_key="PROJ",
    title="Requirements Doc",
    deliverables=deliverables,
    session_id=session_id
)

# Create multiple Jira epics with stories
jira_result = await create_jira_epics_and_stories(
    mcp_hub_url="http://mcp-hub:8001",
    project_key="PROJ",
    project_name="My Project",
    deliverables=deliverables,
    session_id=session_id
)
```

## Installation

This package is installed automatically in agent Docker images via:

```dockerfile
RUN pip install -e /shared/atlassian-client
```

## Architecture

- `confluence.py`: Confluence-specific operations
- `jira.py`: Jira-specific operations (epics, stories, linking)
- `analyzer.py`: Requirement analysis and module grouping
- `client.py`: Main integration orchestrator

