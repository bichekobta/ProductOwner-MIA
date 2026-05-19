from __future__ import annotations

import logging
from typing import Any, Dict, List, TypedDict

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class AgentState(TypedDict):
    """State model for the LangGraph workflow.

    This represents the complete state that flows through the graph nodes.
    Moved from graph.py for better organization.
    """

    goal: str
    constraints: List[str]
    qdrant_config: Dict[str, Any]
    feature_flags: Dict[str, bool]
    atlassian_config: Dict[
        str, Any
    ]  # space_key, project_key, repo_slug, bitbucket_workspace
    github_config: Dict[str, Any]  # owner, repo, base_branch, auto_create_pr, draft_pr
    project_name: str  # Project name for filtering Confluence docs
    spec: str
    tasks: List[Dict[str, Any]]
    context_chunks: List[Dict[str, Any]]  # De Qdrant
    jira_tasks: List[Dict[str, Any]]  # Tareas de Jira
    confluence_docs: List[Dict[str, Any]]  # Documentos de Confluence
    minio_docs: List[Dict[str, Any]]
    session_id: str | None
    thread_id: str | None
    project_id: str | None
    user_id: str | None
    minio_bucket: str | None
    mcp_provider: str  # "codex"
    architecture_details: Dict[str, Any]
    development_plan: str
    acceptance_criteria: List[str]
    technical_specifications: Dict[str, Any]
    plan_items: List[Dict[str, Any]]
    current_item_index: int
    completed_items: List[str]
    logs: Dict[str, str]
    artifacts: Dict[str, Any]
    success: bool
    summary: str

    # Recovery and validation fields (CRITICAL for recovery loop)
    recovery_attempts: int  # Counter for recovery cycles (0, 1, 2, 3)
    needs_recovery: bool  # Flag indicating if recovery is needed
    previous_missing_files: List[str]  # Track missing files between recovery attempts
    force_completion: bool  # Flag to force completion after max recovery attempts
    needs_retry: bool  # Flag from coder to retry current item
    abort_coding: bool  # Flag from coder to stop retries and move to validation
    item_retry_counts: Dict[str, int]  # Retry count per item/phase


__all__ = ["AgentState"]
