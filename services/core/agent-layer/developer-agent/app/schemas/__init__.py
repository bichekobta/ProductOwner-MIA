"""Developer agent schemas module.

Defines all Pydantic models for request/response and internal state management.
Organized following owner-agent pattern for consistency.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict



class AgentRunInput(BaseModel):
    """Request model for the developer agent run endpoint."""

    model_config = ConfigDict(extra='ignore')

    session_id: str = Field(
        description="Session ID for authentication and tracking"
    )
    goal: str = Field(
        description="Development goal or objective"
    )
    constraints: List[str] = Field(
        default_factory=list,
        description="List of constraints or requirements"
    )
    qdrant: Dict[str, Any] = Field(
        description="Qdrant configuration for vector search"
    )
    atlassian: Dict[str, Any] = Field(
        default_factory=dict,
        description="Atlassian configuration (Jira, Confluence, Bitbucket)"
    )
    github: Dict[str, Any] = Field(
        default_factory=dict,
        description="GitHub configuration"
    )
    feature_flags: Dict[str, bool] = Field(
        default_factory=dict,
        description="Feature flags for enabling/disabling features"
    )
    project_id: str | None = Field(
        default=None,
        description="Project identifier"
    )
    project_name: str | None = Field(
        default=None,
        description="Project name"
    )
    minio_bucket: str | None = Field(
        default=None,
        description="MinIO bucket for artifact storage"
    )
    notification_email: str | None = Field(
        default=None,
        description="Email for kickoff and completion notifications"
    )
    mcp_provider: Literal["codex"] = Field(
        default="codex",
        description="MCP provider: 'codex' (OpenAI)"
    )
    architecture_details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Architecture details from Architect agent (recommended_stack, etc.)"
    )


class AgentRunOutput(BaseModel):
    """Response model for the developer agent run endpoint."""

    success: bool = Field(
        description="Whether the execution was successful"
    )
    summary: str = Field(
        description="Summary of the execution"
    )
    artifacts: Dict[str, Any] = Field(
        description="Generated artifacts (paths, metadata, etc.)"
    )
    logs: Dict[str, str] = Field(
        description="Logs from each node execution"
    )



class AgentState(BaseModel):
    """State model for the LangGraph workflow.

    This represents the complete state that flows through the graph nodes.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    session_id: str | None = None
    thread_id: str | None = None
    goal: str = ""
    constraints: List[str] = Field(default_factory=list)
    project_id: str | None = None
    user_id: str | None = None
    project_name: str = ""
    minio_bucket: str | None = None
    notification_email: str | None = None

    qdrant_config: Dict[str, Any] = Field(default_factory=dict)
    atlassian_config: Dict[str, Any] = Field(default_factory=dict)
    github_config: Dict[str, Any] = Field(default_factory=dict)
    feature_flags: Dict[str, bool] = Field(default_factory=dict)
    mcp_provider: str = "codex"

    architecture_details: Dict[str, Any] = Field(default_factory=dict)

    context_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    jira_tasks: List[Dict[str, Any]] = Field(default_factory=list)
    confluence_docs: List[Dict[str, Any]] = Field(default_factory=list)
    minio_docs: List[Dict[str, Any]] = Field(default_factory=list)

    development_plan: str = ""
    acceptance_criteria: List[str] = Field(default_factory=list)
    technical_specifications: Dict[str, Any] = Field(default_factory=dict)

    plan_items: List[Dict[str, Any]] = Field(default_factory=list)
    current_item_index: int = 0
    completed_items: List[str] = Field(default_factory=list)
    recovery_attempts: int = 0
    needs_recovery: bool = False

    logs: Dict[str, str] = Field(default_factory=dict)
    artifacts: Dict[str, Any] = Field(default_factory=dict)
    success: bool = False
    summary: str = ""



class PlanItemFile(BaseModel):
    """Model for a file in a plan item."""

    path: str = Field(description="File path")
    action: Literal["create", "update", "delete"] = Field(
        default="create",
        description="Action to perform on the file"
    )
    purpose: str = Field(
        default="",
        description="Purpose or description of the file"
    )


class PlanItem(BaseModel):
    """Model for a plan item in the development plan."""

    item_number: int = Field(description="Item number (1-indexed)")
    title: str = Field(description="Item title")
    goal: str = Field(description="Detailed goal description")
    files: List[PlanItemFile] = Field(
        default_factory=list,
        description="Files to create/modify"
    )
    dependencies: str = Field(
        default="None",
        description="Dependencies on other items"
    )
    validation: str = Field(
        default="",
        description="Validation criteria"
    )
    status: Literal["pending", "in_progress", "completed"] = Field(
        default="pending",
        description="Current status"
    )



class ValidationMetrics(BaseModel):
    """Model for validation metrics."""

    total_expected_files: int = Field(description="Total files expected")
    files_created: int = Field(description="Number of files created")
    files_missing: List[str] = Field(
        default_factory=list,
        description="List of missing files"
    )
    completeness_percentage: float = Field(
        description="Completeness percentage (0-100)"
    )
    critical_files_missing: List[str] = Field(
        default_factory=list,
        description="Critical files that are missing"
    )
    validation_passed: bool = Field(
        description="Whether validation passed threshold"
    )



class QdrantChunk(BaseModel):
    """Model for a Qdrant search result chunk."""

    id: str | int = Field(description="Chunk ID")
    score: float = Field(description="Similarity score")
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Chunk payload (content, metadata)"
    )


class JiraTask(BaseModel):
    """Model for a Jira task."""

    key: str = Field(description="Jira issue key")
    summary: str = Field(description="Issue summary")
    description: str | None = Field(default=None, description="Issue description")
    status: str = Field(description="Issue status")
    issue_type: str = Field(description="Issue type")
    priority: str | None = Field(default=None, description="Issue priority")
    assignee: str | None = Field(default=None, description="Issue assignee")


class ConfluenceDoc(BaseModel):
    """Model for a Confluence document."""

    id: str = Field(description="Page ID")
    title: str = Field(description="Page title")
    content: str = Field(description="Page content")
    space: str | None = Field(default=None, description="Space key")
    url: str | None = Field(default=None, description="Page URL")


class MinIOArtifact(BaseModel):
    """Model for a MinIO artifact."""

    key: str = Field(description="Object key")
    size: int = Field(description="Object size in bytes")
    content: str | None = Field(default=None, description="Object content")
    agent: str | None = Field(default=None, description="Source agent")
    priority: int = Field(default=0, description="Priority score")



__all__ = [
    "AgentRunInput",
    "AgentRunOutput",

    "AgentState",

    "PlanItem",
    "PlanItemFile",

    "ValidationMetrics",

    "QdrantChunk",
    "JiraTask",
    "ConfluenceDoc",
    "MinIOArtifact",
]
