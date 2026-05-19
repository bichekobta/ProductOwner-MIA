#!/usr/bin/env python3
"""
Script to run ONLY the finalizer node for an existing workspace.
This bypasses retriever → composer → coder → validator and goes straight to finalizer.

Usage:
    python run_finalizer_only.py --project-id <PROJECT_ID>
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Add developer-agent to path
sys.path.insert(0, str(Path(__file__).parent / "services/core/agent-layer/developer-agent"))

from app.services.graph.nodes.node_finalizer import finalizer
from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import set_progress_emitter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def create_minimal_state(
    project_id: str,
    project_name: str,
    workspace_path: str,
    notification_email: str,
    github_config: dict,
    atlassian_config: dict,
) -> AgentState:
    """Create minimal state required by finalizer."""

    session_id = f"manual-finalizer-{project_id[:8]}"
    thread_id = f"finalizer-only-{project_id[:8]}"

    state: AgentState = {
        # Required fields
        "session_id": session_id,
        "thread_id": thread_id,
        "project_id": project_id,
        "project_name": project_name,
        "user_id": None,
        "minio_bucket": f"project-{project_id}",
        "mcp_provider": "codex",

        # Goal and constraints (minimal)
        "goal": f"Finalize and upload code for {project_name}",
        "constraints": [],

        # Configs
        "qdrant_config": {},
        "atlassian_config": atlassian_config,
        "github_config": github_config,
        "feature_flags": {
            "jira": bool(os.getenv("FEATURE_JIRA", "").lower() == "true"),
            "bitbucket": bool(os.getenv("FEATURE_BITBUCKET", "").lower() == "true"),
        },
        "architecture_details": {},

        # Context (empty since we skip retriever)
        "spec": "",
        "tasks": [],
        "context_chunks": [],
        "jira_tasks": [],
        "confluence_docs": [],
        "minio_docs": [],

        # Plan (fake plan to indicate work is done)
        "development_plan": "Code already generated in workspace. Finalizing...",
        "acceptance_criteria": [],
        "technical_specifications": {},
        "plan_items": [
            {
                "item_number": 1,
                "title": "Existing code finalization",
                "goal": "Finalize existing code",
                "files": [],
                "status": "completed",
            }
        ],
        "current_item_index": 1,  # All items completed
        "completed_items": ["Existing code finalization"],

        # Recovery fields (not needed for finalizer only)
        "recovery_attempts": 0,
        "needs_recovery": False,
        "previous_missing_files": [],
        "force_completion": True,  # Force finalizer to proceed

        # Logs and artifacts (minimal)
        "logs": {
            "manual_finalizer": "Running finalizer on existing workspace",
        },
        "artifacts": {
            "workspace_path": workspace_path,
        },

        # Success state
        "success": True,  # Indicate work is complete
        "summary": f"Finalizing code for {project_name}",
    }

    return state


def main():
    parser = argparse.ArgumentParser(description="Run finalizer only on existing workspace")
    parser.add_argument("--project-id", required=True, help="Project UUID")
    parser.add_argument("--project-name", default="Project", help="Project name")
    parser.add_argument("--workspace", help="Workspace path (default: /workspace/{project_id})")
    parser.add_argument("--email", required=True, help="Notification email")
    parser.add_argument("--github-owner", help="GitHub owner/org")
    parser.add_argument("--github-repo", help="GitHub repo name")
    parser.add_argument("--github-branch", default="main", help="GitHub branch")
    parser.add_argument("--atlassian-space", help="Atlassian space key")
    parser.add_argument("--atlassian-project", help="Atlassian project key")

    args = parser.parse_args()

    # Workspace path
    workspace_path = args.workspace or f"/workspace/{args.project_id}"

    # Verify workspace exists
    if not Path(workspace_path).exists():
        logger.error(f"Workspace not found: {workspace_path}")
        sys.exit(1)

    logger.info(f"Found workspace at: {workspace_path}")

    # GitHub config
    github_config = {}
    if args.github_owner and args.github_repo:
        github_config = {
            "owner": args.github_owner,
            "repo": args.github_repo,
            "base_branch": args.github_branch,
            "auto_create_pr": False,
            "draft_pr": False,
        }
        logger.info(f"GitHub config: {args.github_owner}/{args.github_repo} (branch: {args.github_branch})")
    else:
        logger.warning("No GitHub config provided. Will skip GitHub push.")

    # Atlassian config
    atlassian_config = {}
    if args.atlassian_space and args.atlassian_project:
        atlassian_config = {
            "space_key": args.atlassian_space,
            "project_key": args.atlassian_project,
            "base_branch": args.github_branch,
        }
        logger.info(f"Atlassian config: space={args.atlassian_space}, project={args.atlassian_project}")

    # Create minimal state
    logger.info("Creating minimal state for finalizer...")
    state = create_minimal_state(
        project_id=args.project_id,
        project_name=args.project_name,
        workspace_path=workspace_path,
        notification_email=args.email,
        github_config=github_config,
        atlassian_config=atlassian_config,
    )

    # Setup progress emitter (noop)
    def noop_emitter(event_type: str, payload: dict):
        logger.info(f"[Event] {event_type}: {json.dumps(payload, indent=2)}")

    set_progress_emitter(noop_emitter)

    # Run finalizer
    logger.info("=" * 80)
    logger.info("RUNNING FINALIZER NODE")
    logger.info("=" * 80)

    try:
        result = finalizer(state)

        logger.info("=" * 80)
        logger.info("FINALIZER COMPLETED")
        logger.info("=" * 80)
        logger.info(f"Success: {result.get('success')}")
        logger.info(f"Summary: {result.get('summary')}")

        if result.get("logs"):
            logger.info("\nLogs:")
            for key, value in result.get("logs", {}).items():
                logger.info(f"  {key}: {value}")

        if result.get("artifacts"):
            logger.info("\nArtifacts:")
            for key, value in result.get("artifacts", {}).items():
                if not isinstance(value, (dict, list)):
                    logger.info(f"  {key}: {value}")

        if result.get("success"):
            logger.info("\n✅ FINALIZER SUCCEEDED")
            sys.exit(0)
        else:
            logger.error("\n❌ FINALIZER FAILED")
            sys.exit(1)

    except Exception as exc:
        logger.error(f"❌ ERROR running finalizer: {exc}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
