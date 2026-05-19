#!/usr/bin/env python3
"""
Script to push existing workspace code directly to GitHub.
Bypasses feature flags and uses GitHub client directly.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add paths
sys.path.insert(0, str(Path(__file__).parent / "services/shared/github-client"))
sys.path.insert(0, str(Path(__file__).parent / "services/core/agent-layer/developer-agent"))

from github_client.client import push_code_to_github, ensure_github_repository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def collect_files(workspace_path: Path):
    """Collect all files from workspace."""
    files_to_commit = []

    # Skip these patterns
    skip_patterns = {
        ".git", "__pycache__", ".pytest_cache", "node_modules",
        ".venv", "venv", ".env", ".DS_Store", "*.pyc", ".artifacts"
    }

    for file_path in workspace_path.rglob("*"):
        if file_path.is_file():
            # Check if should skip
            should_skip = False
            for pattern in skip_patterns:
                if pattern in str(file_path):
                    should_skip = True
                    break

            if should_skip:
                continue

            # Get relative path
            rel_path = file_path.relative_to(workspace_path)

            # Read content
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()

                files_to_commit.append({
                    "path": str(rel_path),
                    "content": content,
                })
                logger.info(f"  ✓ {rel_path}")
            except Exception as e:
                logger.warning(f"  ⚠ Skipping {rel_path}: {e}")

    return files_to_commit


def main():
    parser = argparse.ArgumentParser(description="Push workspace to GitHub")
    parser.add_argument("--workspace", required=True, help="Workspace path")
    parser.add_argument("--owner", required=True, help="GitHub owner")
    parser.add_argument("--repo", required=True, help="GitHub repo")
    parser.add_argument("--branch", default="main", help="GitHub branch")
    parser.add_argument("--token", required=True, help="GitHub token")
    parser.add_argument("--message", default="feat: código generado por Developer Agent", help="Commit message")

    args = parser.parse_args()

    workspace_path = Path(args.workspace)
    if not workspace_path.exists():
        logger.error(f"Workspace not found: {workspace_path}")
        sys.exit(1)

    logger.info(f"Workspace: {workspace_path}")
    logger.info(f"Target: {args.owner}/{args.repo} (branch: {args.branch})")

    # Collect files
    logger.info("\nCollecting files...")
    files_to_commit = collect_files(workspace_path)
    logger.info(f"\n✓ Found {len(files_to_commit)} files to commit")

    if not files_to_commit:
        logger.error("No files to commit!")
        sys.exit(1)

    # Ensure repo exists
    logger.info(f"\nEnsuring repo exists: {args.owner}/{args.repo}")
    try:
        ensure_github_repository(
            token=args.token,
            owner=args.owner,
            repo=args.repo,
        )
        logger.info(f"✓ Repo ready: {args.owner}/{args.repo}")
    except Exception as e:
        logger.warning(f"Could not verify repo (may not exist yet): {e}")

    # Push files
    logger.info(f"\nPushing {len(files_to_commit)} files to GitHub...")
    try:
        result = push_code_to_github(
            files=files_to_commit,
            token=args.token,
            owner=args.owner,
            repo=args.repo,
            branch=args.branch,
            commit_message=args.message,
        )

        logger.info("\n" + "="*80)
        logger.info("✅ GITHUB PUSH SUCCESSFUL")
        logger.info("="*80)
        logger.info(f"Commit SHA: {result.get('commit_sha')}")
        logger.info(f"Branch: {result.get('branch')}")
        logger.info(f"Files committed: {result.get('files_count')}")

        if result.get("commit_url"):
            logger.info(f"\n🔗 View commit: {result.get('commit_url')}")

        if result.get("repo_url"):
            logger.info(f"🔗 View repo: {result.get('repo_url')}")

        logger.info("\n✅ SUCCESS")
        sys.exit(0)

    except Exception as exc:
        logger.error(f"\n❌ GITHUB PUSH FAILED: {exc}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
