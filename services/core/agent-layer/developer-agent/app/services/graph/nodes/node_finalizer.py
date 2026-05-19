"""Finalizer node for developer agent.

Handles VCS integration, MinIO upload, workspace cleanup, and notifications.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services.workspace.workspace_snapshot import build_workspace_snapshot
from app.services.workspace.workspace_uploader import upload_files_from_memory, upload_workspace_tree
from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import (
    _emit,
    _resolve_notification_email,
    _bucket_from_project,
    _attach_workspace_snapshot,
    _cleanup_workspace_dir,
    _upload_workspace_artifacts,
    _run_async_task,
)
from app.email_templates import build_success_email
from app.documentation_builders import build_code_documentation, build_plan_documentation
from app.observability.metrics import observe_node_duration
from app.observability.run_metrics import record_node_duration

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def finalizer(state: AgentState) -> Dict[str, Any]:
    """
    Finalize code generation: push to VCS, snapshot workspace, upload to MinIO.

    Responsibilities:
    - Push code to GitHub or Bitbucket (if enabled)
    - Create pull requests (optional)
    - Build workspace snapshot
    - Upload workspace artifacts to MinIO
    - Cleanup workspace directory
    """
    import os
    from pathlib import Path

    from app.services.retrieval.atlassian_retriever import AtlassianRetriever

    start_time = time.perf_counter()

    def _finalize_response(payload: Dict[str, Any], ok: bool) -> Dict[str, Any]:
        duration = time.perf_counter() - start_time
        observe_node_duration(
            node="finalizer",
            duration=duration,
            success=ok,
        )
        record_node_duration(state.get("thread_id"), "finalizer", duration, ok)
        return payload

    logger.info(
        "[DeveloperGraph] Finalizer node started | thread=%s | project_id=%s",
        state.get("thread_id"),
        state.get("project_id"),
    )

    artifacts = state.get("artifacts", {})
    logs = state.get("logs", {})
    summary = state.get("summary") or "Developer run completed"
    success = state.get("success", False)

    feature_flags = state.get("feature_flags", {})
    github_enabled = feature_flags.get("github", False)
    bitbucket_enabled = feature_flags.get("bitbucket", False)

    vault_enabled = os.getenv("VAULT_ENABLED", "true").lower() == "true"
    if not github_enabled and not bitbucket_enabled and vault_enabled:
        try:
            import httpx

            vault_service_url = os.getenv(
                "VAULT_SERVICE_URL", "http://credentials-vault-service:8210"
            )
            params = {"type": "github"}
            project_id = state.get("project_id")
            if project_id:
                try:
                    from uuid import UUID

                    UUID(project_id)
                    params["project_id"] = project_id
                except ValueError:
                    logger.warning(
                        "[Finalizer] Ignoring non-UUID project_id for vault lookup: %s",
                        project_id,
                    )
            if state.get("user_id"):
                params["user_id"] = state.get("user_id")

            with httpx.Client(timeout=5.0) as client:
                response = client.get(
                    f"{vault_service_url}/v1/mcp/resolve", params=params
                )
                if response.status_code == 200:
                    credentials = response.json()
                    if credentials.get("personal_token") or credentials.get(
                        "api_token"
                    ):
                        github_enabled = True
                        logger.info(
                            "Auto-enabled GitHub (credentials found in vault)"
                        )
        except Exception as e:
            logger.debug(f"Could not auto-detect GitHub credentials: {e}")

    logger.info(
        "[DeveloperGraph] VCS flags | github=%s | bitbucket=%s",
        github_enabled,
        bitbucket_enabled,
    )

    def _finalize_result(
        files_for_snapshot: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        _attach_workspace_snapshot(
            artifacts,
            project_id=state.get("project_id"),
            files_to_commit=files_for_snapshot,
        )
        _upload_workspace_artifacts(
            state, artifacts, logs, files_to_commit=files_for_snapshot
        )
        return _finalize_response({
            "logs": logs,
            "artifacts": artifacts,
            "success": success,
            "summary": summary,
        }, ok=success)

    if not github_enabled and not bitbucket_enabled:
        logger.info(
            "[DeveloperGraph]   No VCS enabled | github=%s | bitbucket=%s | Proceeding with MinIO upload & cleanup",
            github_enabled,
            bitbucket_enabled,
        )
        logs["vcs"] = "No VCS enabled (GitHub/Bitbucket); skipping push but uploading to MinIO"
        _emit(
            "developer.finalizer_vcs_skipped",
            {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "reason": "no_vcs_enabled"},
        )
        logger.info(
            "[DeveloperGraph]  Executing MinIO upload and workspace snapshot (no VCS) | thread=%s",
            state.get("thread_id"),
        )
        files_for_snapshot = None
        if artifacts.get("files_changed"):
            workspace_dir = (
                os.path.join(
                    os.getenv("WORKSPACE_DIR", "/workspace"),
                    state.get("project_id", ""),
                )
                if state.get("project_id")
                else os.getenv("WORKSPACE_DIR", "/workspace")
            )
            files_for_snapshot = []
            for file_path in artifacts.get("files_changed", []):
                full_path = Path(workspace_dir) / file_path
                if full_path.exists():
                    try:
                        content = full_path.read_text(encoding="utf-8")
                        files_for_snapshot.append(
                            {"path": file_path, "content": content}
                        )
                    except Exception:
                        pass
        return _finalize_result(files_for_snapshot=files_for_snapshot)

    try:
        base_workspace_dir = os.getenv("WORKSPACE_DIR", "/workspace")
        project_id = state.get("project_id")

        if project_id:
            workspace_dir = os.path.join(base_workspace_dir, project_id)
        else:
            workspace_dir = base_workspace_dir

        files_to_commit: List[Dict[str, str]] = []

        def get_minimal_content_for_file(file_path: Path) -> str:
            """
             Get appropriate minimal content based on file type.

            Returns language-appropriate minimal content to avoid empty file errors.
            """
            file_name = file_path.name
            suffix = file_path.suffix.lower()

            if suffix == ".py":
                if file_name == "__init__.py":
                    return '"""Python package marker."""\n'
                else:
                    return '"""Module placeholder."""\n'

            elif suffix in {".js", ".jsx", ".ts", ".tsx"}:
                return "// File placeholder\n"

            elif suffix == ".java":
                return "// Java file placeholder\n"

            elif suffix in {".c", ".cpp", ".h", ".hpp"}:
                return "// C/C++ file placeholder\n"

            elif suffix == ".go":
                return "// Go file placeholder\n"

            elif suffix == ".rs":
                return "// Rust file placeholder\n"

            elif suffix in {".css", ".scss", ".sass"}:
                return "/* Stylesheet placeholder */\n"

            elif suffix == ".html":
                return "<!-- HTML placeholder -->\n"

            elif suffix == ".md":
                return "# Placeholder\n"

            elif suffix in {".yaml", ".yml"}:
                return "# YAML placeholder\n"

            elif suffix == ".json":
                return "{}\n"

            elif suffix in {".sh", ".bash"}:
                return "#!/bin/bash\n# Script placeholder\n"

            else:
                return "# Placeholder\n"

        def fix_empty_files(workspace_path: Path) -> Dict[str, int]:
            """
             ROBUSTNESS LAYER: Fix ALL empty files in workspace.

            Codex sometimes generates empty files which fail when pushed to GitHub
            with error: "missing required parameter: content".

            This function finds and fixes them BEFORE collection by writing minimal
            language-appropriate content.

            Args:
                workspace_path: Root path to scan

            Returns:
                Dict with statistics: {"total_fixed": int, "by_type": {...}}
            """
            stats = {"total_fixed": 0, "by_type": {}}

            logger.info(
                f"[DeveloperGraph] Scanning for empty files in {workspace_path}"
            )

            exclude_dirs = {
                "node_modules",
                "__pycache__",
                ".git",
                ".venv",
                "venv",
                "env",
                "dist",
                "build",
                "target",
                ".pytest_cache",
                ".mypy_cache",
                ".artifacts",
                ".mcp",
                ".next",
                ".idea",
                ".vscode",
            }

            code_extensions = {
                ".py",
                ".js",
                ".jsx",
                ".ts",
                ".tsx",
                ".java",
                ".go",
                ".rs",
                ".cpp",
                ".c",
                ".h",
                ".hpp",
                ".cs",
                ".php",
                ".rb",
                ".swift",
                ".kt",
                ".scala",
                ".r",
                ".sql",
                ".sh",
                ".bash",
                ".css",
                ".scss",
                ".sass",
                ".html",
                ".md",
                ".yaml",
                ".yml",
                ".json",
            }

            for root, dirs, files in os.walk(workspace_path):
                dirs[:] = [d for d in dirs if d not in exclude_dirs]

                for file in files:
                    file_path = Path(root) / file

                    if file_path.suffix.lower() not in code_extensions:
                        continue

                    try:
                        content = file_path.read_text(encoding="utf-8")
                        if not content.strip():
                            minimal_content = get_minimal_content_for_file(file_path)
                            file_path.write_text(minimal_content, encoding="utf-8")

                            relative_path = file_path.relative_to(workspace_path)
                            file_type = file_path.suffix.lower() or "no_extension"

                            logger.warning(
                                f"[DeveloperGraph] Fixed empty file: {relative_path} | "
                                f"Type: {file_type} | Added minimal content for GitHub compatibility"
                            )

                            stats["total_fixed"] += 1
                            stats["by_type"][file_type] = (
                                stats["by_type"].get(file_type, 0) + 1
                            )

                    except UnicodeDecodeError:
                        continue
                    except Exception as e:
                        logger.error(f"Error processing {file_path}: {e}")

            if stats["total_fixed"] > 0:
                logger.info(
                    f"[DeveloperGraph] Fixed {stats['total_fixed']} empty file(s) | "
                    f"By type: {stats['by_type']}"
                )
            else:
                logger.info("[DeveloperGraph] No empty files found")

            return stats

        def collect_workspace_files(
            workspace_path: Path, exclude_dirs: List[str] = None
        ) -> List[Dict[str, str]]:
            """Recopila archivos del proyecto generados (excluye artifacts y archivos temporales)."""
            if exclude_dirs is None:
                exclude_dirs = [
                    ".artifacts",
                    ".git",
                    "__pycache__",
                    ".pytest_cache",
                    "node_modules",
                    ".mcp",
                    ".next",
                    ".venv",
                    "venv",
                    "env",
                    "dist",
                    "build",
                    ".idea",
                    ".vscode",
                ]

            code_extensions = {
                ".js",
                ".jsx",
                ".ts",
                ".tsx",
                ".py",
                ".java",
                ".cpp",
                ".c",
                ".h",
                ".html",
                ".css",
                ".scss",
                ".sass",
                ".json",
                ".xml",
                ".yaml",
                ".yml",
                ".md",
                ".txt",
                ".sh",
                ".bat",
                ".ps1",
                ".go",
                ".rs",
                ".rb",
                ".php",
                ".vue",
                ".svelte",
                ".dart",
                ".swift",
                ".kt",
                ".sql",
                ".graphql",
                ".dockerfile",
                ".env.example",
                ".gitignore",
                ".eslintrc",
                ".prettierrc",
            }

            files_to_upload = []
            workspace_path = Path(workspace_path).resolve()

            logger.info(
                f"[DeveloperGraph] Scanning workspace for generated code: {workspace_path}"
            )

            for root, dirs, files in os.walk(workspace_path):
                dirs[:] = [d for d in dirs if d not in exclude_dirs]

                for file in files:
                    file_path = Path(root) / file

                    if file.startswith(".") and file not in [
                        ".gitignore",
                        ".env.example",
                        ".eslintrc",
                        ".prettierrc",
                    ]:
                        continue

                    if (
                        file_path.suffix.lower() not in code_extensions
                        and file_path.name not in [".gitignore", ".env.example"]
                    ):
                        continue

                    try:
                        relative_path = file_path.relative_to(workspace_path)
                        relative_path_str = str(relative_path).replace("\\", "/")

                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                content = f.read()

                            if not content.strip():
                                logger.error(
                                    f"CRITICAL: Empty file escaped pre-validation: {relative_path_str} | "
                                    f"Applying emergency fix"
                                )
                                from pathlib import Path as PathLib

                                content = get_minimal_content_for_file(
                                    PathLib(relative_path_str)
                                )
                                try:
                                    file_path.write_text(content, encoding="utf-8")
                                    logger.info(
                                        f"Emergency fix applied to {relative_path_str}"
                                    )
                                except Exception as write_err:
                                    logger.error(
                                        f"Failed to write emergency fix: {write_err}"
                                    )

                            files_to_upload.append(
                                {"path": relative_path_str, "content": content}
                            )

                        except UnicodeDecodeError:
                            logger.debug(f"Skipping binary file: {relative_path_str}")
                            continue
                        except Exception as e:
                            logger.warning(f"Error reading {relative_path_str}: {e}")
                            continue

                        # VALIDATION: Check for binary garbage (hallucinated base64)
                        if content:
                            non_printable = sum(1 for c in content[:500] if ord(c) < 32 and c not in '\t\n\r')
                            total_chars = min(len(content), 500)
                            if total_chars > 0 and (non_printable / total_chars) > 0.05:
                                logger.error(
                                    f"[Finalizer] BINARY GARBAGE detected in {relative_path_str} | "
                                    f"non_printable={non_printable}/{total_chars} ({non_printable/total_chars*100:.1f}%) - SKIPPING"
                                )
                                continue

                    except ValueError:
                        continue

            logger.info(
                f"[DeveloperGraph] Found {len(files_to_upload)} code files to upload to GitHub"
            )
            return files_to_upload

        workspace_path_obj = Path(workspace_dir)
        if workspace_path_obj.exists():
            empty_files_stats = fix_empty_files(workspace_path_obj)
            if empty_files_stats["total_fixed"] > 0:
                logs["empty_files_fixed"] = (
                    f"Fixed {empty_files_stats['total_fixed']} empty file(s): {empty_files_stats['by_type']}"
                )
            files_to_commit = collect_workspace_files(workspace_path_obj)

        if not files_to_commit:
            files_changed = artifacts.get("files_changed", [])
            logger.info(
                f"[DeveloperGraph] Fallback: Using files_changed from artifacts ({len(files_changed)} files)"
            )
            for file_path in files_changed:
                full_path = Path(workspace_dir) / file_path
                if full_path.exists():
                    try:
                        content = full_path.read_text(encoding="utf-8")
                        files_to_commit.append(
                            {
                                "path": file_path,
                                "content": content,
                            }
                        )
                    except Exception as read_exc:
                        logs[f"vcs_read_error_{file_path}"] = str(read_exc)

        if not files_to_commit:
            logs["vcs"] = "No files to commit; skipped push"
            _emit(
                "developer.finalizer_vcs_skipped",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "reason": "no_files"},
            )
            return _finalize_result(files_for_snapshot=None)

        validated_files = []
        empty_files_fixed = 0
        empty_files_by_type = {}

        for file_info in files_to_commit:
            content = file_info.get("content", "")
            path = file_info.get("path", "")

            if not content.strip():
                from pathlib import Path as PathLib

                file_path = PathLib(path)
                content = get_minimal_content_for_file(file_path)
                file_type = file_path.suffix.lower() or "no_extension"

                logger.warning(
                    f"[DeveloperGraph] Final validation: fixing empty {path} (type: {file_type})"
                )
                empty_files_fixed += 1
                empty_files_by_type[file_type] = (
                    empty_files_by_type.get(file_type, 0) + 1
                )

            validated_files.append({"path": path, "content": content})

        files_to_commit = validated_files

        if empty_files_fixed > 0:
            logger.warning(
                f"[DeveloperGraph] Final validation fixed {empty_files_fixed} empty file(s) | "
                f"By type: {empty_files_by_type}"
            )
            logs["final_validation_fixes"] = (
                f"Fixed {empty_files_fixed} empty file(s) at final validation: {empty_files_by_type}"
            )

        if not files_to_commit:
            logs["vcs"] = "No valid files after validation; skipped push"
            logger.error("All files were invalid/empty after validation")
            return _finalize_result(files_for_snapshot=None)

        branch_name = "main"

        project_name = state.get("project_name", "")
        jira_tasks = state.get("jira_tasks", [])

        if project_name:
            commit_message = f"feat: código generado para {project_name}"
        elif jira_tasks:
            first_task_key = jira_tasks[0].get("key", "dev")
            commit_message = (
                f"feat: generated code - {first_task_key}"  # English for Jira
            )
        else:
            commit_message = summary or "feat: código generado por Developer Agent"

        # Generate documentation before pushing to VCS
        # CRITICAL FIX: Also generate docs when force_completion is set
        if files_to_commit and (success or state.get("force_completion")):
            try:
                logger.info("[DeveloperGraph] Generating project documentation...")

                docs_dir = workspace_path_obj / "docs"
                docs_dir.mkdir(parents=True, exist_ok=True)

                # Generate code documentation
                code_docs = build_code_documentation(
                    workspace_dir=str(workspace_path_obj),
                    project_name=state.get("project_name", "Project"),
                    technical_specifications=state.get("technical_specifications", {}),
                    files_to_commit=files_to_commit,
                )

                for filename, content in code_docs.items():
                    doc_file = docs_dir / filename
                    doc_file.write_text(content, encoding="utf-8")
                    logger.info(f"[Documentation] Created {filename} ({len(content)} chars)")

                # Generate development plan documentation
                plan_doc = build_plan_documentation(
                    project_name=state.get("project_name", "Project"),
                    development_plan=state.get("development_plan", ""),
                    plan_items=state.get("plan_items", []),
                    completed_items=state.get("completed_items", []),
                    technical_specifications=state.get("technical_specifications", {}),
                    files_to_commit=files_to_commit,
                )

                plan_file = docs_dir / "DEVELOPMENT_PLAN.md"
                plan_file.write_text(plan_doc, encoding="utf-8")
                logger.info(f"[Documentation] Created DEVELOPMENT_PLAN.md ({len(plan_doc)} chars)")

                # Add documentation files to files_to_commit
                doc_files_added = 0
                for doc_file_path in docs_dir.glob("*.md"):
                    try:
                        doc_content = doc_file_path.read_text(encoding="utf-8")
                        relative_path = str(doc_file_path.relative_to(workspace_path_obj))

                        # Check if not already in files_to_commit
                        if not any(f.get("path") == relative_path for f in files_to_commit):
                            files_to_commit.append({
                                "path": relative_path,
                                "content": doc_content,
                            })
                            doc_files_added += 1
                    except Exception as doc_read_exc:
                        logger.warning(f"[Documentation] Failed to add {doc_file_path.name}: {doc_read_exc}")

                logs["documentation"] = f"Generated {len(code_docs) + 1} documentation files in /docs folder"
                logs["documentation_files_added"] = str(doc_files_added)  # Convert to string for schema compatibility
                logger.info(f"[DeveloperGraph] Documentation generated successfully ({doc_files_added} files added to commit)")

            except Exception as doc_exc:
                logger.warning(f"[DeveloperGraph] Documentation generation failed: {doc_exc}", exc_info=True)
                logs["documentation_error"] = str(doc_exc)
                # Don't fail the entire process if documentation fails

        _emit(
            "developer.finalizer_push_started",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "branch": branch_name,
                "files_count": len(files_to_commit),
                "vcs": "github" if github_enabled else "bitbucket",
            },
        )

        if github_enabled:
            from github_client import (
                GitHubIntegrationError,
                create_github_pull_request,
                ensure_github_repository,
                push_code_to_github,
            )

            github_config = state.get("github_config", {})

            github_owner = github_config.get("owner")

            github_repo = github_config.get("repo")
            resolved_token = None

            logger.info(
                "[Finalizer] GitHub config from request | owner=%s | repo=%s | project_id=%s",
                github_owner, github_repo, state.get("project_id")
            )

            # Always try to resolve from vault if no owner is configured
            if not github_owner:
                try:
                    import httpx

                    vault_service_url = os.getenv(
                        "VAULT_SERVICE_URL", "http://credentials-vault-service:8210"
                    )
                    vault_enabled = os.getenv("VAULT_ENABLED", "true").lower() == "true"

                    logger.info(
                        "[Finalizer] Resolving GitHub credentials from vault | url=%s | enabled=%s",
                        vault_service_url, vault_enabled
                    )

                    if vault_enabled:
                        params = {"type": "github"}
                        project_id = state.get("project_id")
                        if project_id:
                            try:
                                from uuid import UUID

                                UUID(project_id)
                                params["project_id"] = project_id
                            except ValueError:
                                logger.warning(
                                    "[Finalizer] Ignoring non-UUID project_id for vault lookup: %s",
                                    project_id,
                                )
                        if state.get("user_id"):
                            params["user_id"] = state.get("user_id")

                        with httpx.Client(timeout=10.0) as client:
                            response = client.get(
                                f"{vault_service_url}/v1/mcp/resolve", params=params
                            )
                            logger.info(
                                "[Finalizer] Vault response | status=%s | params=%s",
                                response.status_code, params
                            )
                            if response.status_code == 200:
                                credentials = response.json()
                                github_owner = credentials.get("username")
                                resolved_token = credentials.get(
                                    "personal_token"
                                ) or credentials.get("api_token")

                                logger.info(
                                    "[Finalizer] Vault credentials | username=%s | has_token=%s",
                                    github_owner, bool(resolved_token)
                                )

                                if not github_owner and resolved_token:
                                    # Try to get username from GitHub API using token
                                    try:
                                        gh_headers = {
                                            "Authorization": f"token {resolved_token}",
                                            "Accept": "application/vnd.github.v3+json",
                                        }
                                        gh_response = client.get(
                                            "https://api.github.com/user",
                                            headers=gh_headers,
                                            timeout=10.0,
                                        )
                                        logger.info(
                                            "[Finalizer] GitHub API response | status=%s",
                                            gh_response.status_code
                                        )
                                        if gh_response.status_code == 200:
                                            user_data = gh_response.json()
                                            github_owner = user_data.get("login")
                                            logger.info(
                                                "[Finalizer] Resolved GitHub owner from API: %s",
                                                github_owner
                                            )
                                        else:
                                            logger.warning(
                                                "[Finalizer] GitHub API failed | status=%s | body=%s",
                                                gh_response.status_code, gh_response.text[:200]
                                            )
                                    except Exception as gh_error:
                                        logger.warning(
                                            "[Finalizer] Could not get GitHub username from API: %s",
                                            gh_error
                                        )

                                if github_owner:
                                    logger.info(
                                        "[Finalizer] GitHub owner resolved: %s",
                                        github_owner
                                    )
                                else:
                                    logger.warning(
                                        "[Finalizer] GitHub credentials found but no username available"
                                    )
                            else:
                                logger.warning(
                                    "[Finalizer] Vault returned non-200 | status=%s | body=%s",
                                    response.status_code, response.text[:200]
                                )
                    else:
                        logger.warning("[Finalizer] Vault is disabled, cannot resolve GitHub owner")
                except Exception as e:
                    logger.error("[Finalizer] Error resolving GitHub owner from vault: %s", e, exc_info=True)

            if not github_repo:
                project_name = state.get("project_name", "")
                if project_name:
                    import re

                    github_repo = re.sub(r"[^a-zA-Z0-9_-]", "-", project_name.lower())
                    github_repo = re.sub(r"-+", "-", github_repo).strip("-")
                    github_repo = github_repo[:100]
                    if not github_repo:
                        github_repo = (
                            f"project-{state.get('project_id', 'unknown')[:8]}"
                        )
                    logger.info(f"Auto-generated GitHub repo name: {github_repo}")

            if not github_owner or not github_repo:
                logger.error(
                    "[Finalizer] SKIPPING GitHub push - missing config | owner=%s | repo=%s",
                    github_owner, github_repo
                )
                logs["vcs"] = (
                    f"GitHub config missing (owner={github_owner}, repo={github_repo}); skipped push"
                )
                _emit(
                    "developer.finalizer_vcs_skipped",
                    {
                        "thread_id": state.get("thread_id"),
                        "session_id": state.get("session_id"),
                        "reason": "github_config_missing",
                    },
                )
                return _finalize_result()

            artifacts["github_repository"] = f"{github_owner}/{github_repo}"
            artifacts["github_branch"] = branch_name

            try:
                mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
                session_id = state.get("thread_id", "")
                if github_owner and not github_config.get("organization"):
                    try:
                        import httpx

                        headers = {"Accept": "application/vnd.github.v3+json"}
                        if resolved_token:
                            headers["Authorization"] = f"token {resolved_token}"
                        with httpx.Client(timeout=10.0) as client:
                            owner_response = client.get(
                                f"https://api.github.com/users/{github_owner}",
                                headers=headers,
                            )
                            if owner_response.status_code == 200:
                                owner_type = owner_response.json().get("type")
                                if owner_type == "Organization":
                                    github_config["organization"] = github_owner
                                    logger.info(
                                        "Detected GitHub org owner; using organization=%s",
                                        github_owner,
                                    )
                    except Exception as org_exc:
                        logger.debug(
                            "Unable to detect GitHub owner type: %s", org_exc
                        )

                repo_description = (
                    github_config.get("description")
                    or f"Auto-generated project for {state.get('project_name') or github_repo}"
                )

                logger.info(" Pre-validating GitHub push parameters...")

                MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
                oversized_files = []
                for file_info in files_to_commit:
                    content = file_info.get("content", "")
                    if len(content.encode("utf-8")) > MAX_FILE_SIZE:
                        oversized_files.append(
                            f"{file_info.get('path')} ({len(content) / (1024 * 1024):.1f}MB)"
                        )

                if oversized_files:
                    logger.warning(
                        f"Found {len(oversized_files)} oversized files (GitHub limit: 100MB):"
                    )
                    for file_path in oversized_files[:5]:
                        logger.warning(f"   - {file_path}")
                    files_to_commit = [
                        f
                        for f in files_to_commit
                        if len(f.get("content", "").encode("utf-8")) <= MAX_FILE_SIZE
                    ]
                    logger.info(
                        f"Filtered to {len(files_to_commit)} files within size limit"
                    )

                if not files_to_commit:
                    raise ValueError("No valid files to commit after size validation")

                if not mcp_hub_url:
                    raise ValueError("MCP_HUB_URL is not configured")

                logger.info(
                    f"Pre-validation passed | files={len(files_to_commit)} | owner={github_owner} | repo={github_repo}"
                )

                # ============================================================
                # PASO 1: CREAR/VALIDAR REPOSITORIO (Con fallbacks)
                # ============================================================
                logger.info(f"[PASO 1] Validando/Creando repositorio: {github_owner}/{github_repo}...")
                repo_exists = False
                
                try:
                    repo_result = _run_async_task(
                        ensure_github_repository(
                            mcp_hub_url=mcp_hub_url,
                            owner=github_owner,
                            repo=github_repo,
                            description=repo_description,
                            private=github_config.get("private", True),
                            auto_init=github_config.get("auto_init", True),
                            gitignore_template=github_config.get("gitignore_template"),
                            license_template=github_config.get("license_template"),
                            organization=github_config.get("organization"),
                            session_id=session_id,
                            project_id=state.get("project_id"),
                            user_id=state.get("user_id"),
                        )
                    )
                    repo_exists = True
                    logger.info(f"✅ Repositorio CREADO: {github_owner}/{github_repo}")
                    
                except Exception as e:
                    error_msg = str(e).lower()
                    
                    # FALLBACK: Si ya existe, continuar
                    if "already exists" in error_msg or "409" in error_msg:
                        repo_exists = True
                        logger.info(f"✅ Repositorio YA EXISTE: {github_owner}/{github_repo}")
                    else:
                        # Error real, parar
                        logger.error(f"❌ Error creando repositorio: {e}")
                        raise GitHubIntegrationError(
                            f"Cannot create or access GitHub repository {github_owner}/{github_repo}: {e}"
                        )
                
                # Validar que el repositorio está disponible
                if not repo_exists:
                    error = f"Repository {github_owner}/{github_repo} could not be created or accessed"
                    logger.error(f"❌ {error}")
                    raise GitHubIntegrationError(error)
                
                logger.info(f"✅ PASO 1 COMPLETO: Repositorio está listo")
                
                # ============================================================
                # PASO 2: CREAR RAMA (Con fallbacks)
                # ============================================================
                logger.info(f"[PASO 2] Creando rama: {branch_name}...")
                branch_exists = False
                
                try:
                    branch_args = {
                        "owner": github_owner,
                        "repo": github_repo,
                        "branch": branch_name,
                        "from_branch": "main",
                    }
                    if state.get("project_id"):
                        branch_args["project_id"] = state.get("project_id")
                    if state.get("user_id"):
                        branch_args["user_id"] = state.get("user_id")
                    
                    async_client = httpx.AsyncClient(timeout=120.0)
                    branch_response = _run_async_task(
                        async_client.post(
                            f"{mcp_hub_url}/mcp/tools/call",
                            json={"name": "create_branch", "arguments": branch_args},
                        )
                    )
                    branch_exists = True
                    logger.info(f"✅ Rama CREADA: {branch_name}")
                    
                except Exception as e:
                    error_msg = str(e).lower()
                    
                    # FALLBACK: Si ya existe, continuar
                    if "already exists" in error_msg or "422" in error_msg or "reference already exists" in error_msg:
                        branch_exists = True
                        logger.info(f"✅ Rama YA EXISTE: {branch_name}")
                    else:
                        # Error real, parar
                        logger.error(f"❌ Error creando rama: {e}")
                        raise GitHubIntegrationError(
                            f"Cannot create branch {branch_name}: {e}"
                        )
                
                # Validar que la rama está disponible
                if not branch_exists:
                    error = f"Branch {branch_name} could not be created"
                    logger.error(f"❌ {error}")
                    raise GitHubIntegrationError(error)
                
                logger.info(f"✅ PASO 2 COMPLETO: Rama está lista")
                
                # ============================================================
                # PASO 3: HACER PUSH A GITHUB
                # ============================================================
                logger.info(f"[PASO 3] Haciendo push a GitHub...")
                max_push_retries = 3
                push_result = None
                last_push_error = None

                for push_attempt in range(max_push_retries):
                    try:
                        logger.info(
                            f"Pushing to GitHub (attempt {push_attempt + 1}/{max_push_retries}) | "
                            f"owner={github_owner} | repo={github_repo} | branch={branch_name} | files={len(files_to_commit)}"
                        )

                        push_result = _run_async_task(
                            push_code_to_github(
                                mcp_hub_url=mcp_hub_url,
                                owner=github_owner,
                                repo=github_repo,
                                branch_name=branch_name,
                                commit_message=commit_message,
                                files_to_commit=files_to_commit,
                                base_branch="main",
                                session_id=session_id,
                                project_id=state.get("project_id"),
                                user_id=state.get("user_id"),
                            )
                        )

                        if push_result.get("success"):
                            logger.info(
                                f"✅ Push EXITOSO en intento {push_attempt + 1}"
                            )
                            logger.info(f"📊 {push_result.get('files_count', len(files_to_commit))} archivos subidos")
                            logger.info(f"🔗 {push_result.get('repository_url', f'https://github.com/{github_owner}/{github_repo}')}")
                            break
                        else:
                            last_push_error = push_result.get("errors", ["Unknown error"])
                            if push_attempt < max_push_retries - 1:
                                wait_time = 2**push_attempt  # Exponential backoff: 1s, 2s, 4s
                                logger.warning(
                                    f"Push falló (intento {push_attempt + 1}/{max_push_retries}): {last_push_error}. "
                                    f"Reintentando en {wait_time}s..."
                                )
                                time.sleep(wait_time)
                            else:
                                logger.error(
                                    f"Push falló después de {max_push_retries} intentos: {last_push_error}"
                                )

                    except GitHubIntegrationError as push_exc:
                        last_push_error = [str(push_exc)]
                        error_msg = str(push_exc).lower()
                        
                        if "authentication" in error_msg or "401" in error_msg:
                            logger.error(
                                f"Authentication error - not retrying: {push_exc}"
                            )
                            raise
                        
                        # FALLBACK: Si es error retornable, reintentar
                        if "404" in error_msg or "reference already exists" in error_msg or "already exists" in error_msg:
                            if push_attempt < max_push_retries - 1:
                                wait_time = 2**push_attempt
                                logger.warning(
                                    f"Push retornable (intento {push_attempt + 1}/{max_push_retries}): {push_exc}. "
                                    f"Reintentando en {wait_time}s..."
                                )
                                time.sleep(wait_time)
                            else:
                                logger.error(
                                    f"Push falló después de {max_push_retries} intentos: {last_push_error}"
                                )
                        else:
                            # Error fatal
                            logger.error(f"Error fatal en push: {push_exc}")
                            raise

                    except Exception as push_exc:
                        last_push_error = [str(push_exc)]
                        if push_attempt < max_push_retries - 1:
                            wait_time = 2**push_attempt
                            logger.warning(
                                f"Error en push (intento {push_attempt + 1}/{max_push_retries}): {push_exc}. "
                                f"Reintentando en {wait_time}s..."
                            )
                            time.sleep(wait_time)
                        else:
                            logger.error(
                                f"Push falló después de {max_push_retries} intentos: {push_exc}"
                            )
                            raise GitHubIntegrationError(f"GitHub push failed: {push_exc}")

                # Validar que el push fue exitoso
                if not push_result or not push_result.get("success"):
                    error = f"GitHub push failed after {max_push_retries} attempts: {last_push_error}"
                    logger.error(f"❌ {error}")
                    raise GitHubIntegrationError(error)
                
                logger.info(f"✅ PASO 3 COMPLETO: Push exitoso")
                logs["vcs"] = (
                    f"Code pushed to GitHub: {github_owner}/{github_repo}:{branch_name}"
                )
                artifacts["github_branch"] = branch_name
                artifacts["github_repository"] = f"{github_owner}/{github_repo}"
                artifacts["github_branch_url"] = push_result.get("branch_url")
                artifacts["github_commit_sha"] = push_result.get("commit_sha")

                auto_create_pr = github_config.get("auto_create_pr", False)

                # IMPORTANTE: Crear snapshot ANTES del cleanup usando files_to_commit
                if not artifacts.get("workspace_snapshot"):
                    _attach_workspace_snapshot(
                        artifacts,
                        project_id=state.get("project_id"),
                        files_to_commit=files_to_commit,
                    )

                # IMPORTANTE: Pasar files_to_commit para subir desde memoria si el workspace ya fue eliminado
                logger.info(
                    "[DeveloperGraph] Uploading workspace to MinIO before cleanup..."
                )
                minio_upload_success = False
                try:
                    _upload_workspace_artifacts(
                        state, artifacts, logs, files_to_commit=files_to_commit
                    )
                    minio_upload_success = True
                    logger.info(
                        "[DeveloperGraph] Workspace uploaded to MinIO successfully"
                    )
                except Exception as minio_exc:
                    logger.error(
                        f"[DeveloperGraph] Failed to upload to MinIO: {minio_exc}"
                    )
                    logs["minio_upload_error"] = str(minio_exc)

                if minio_upload_success:
                    if project_id:
                        workspace_dir = os.path.join(base_workspace_dir, project_id)
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=True
                        )
                    else:
                        workspace_dir = base_workspace_dir
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=False
                        )
                else:
                    logger.warning(
                        "[DeveloperGraph] Workspace NOT cleaned - MinIO upload failed. Files remain accessible."
                    )
                    logs["workspace_cleanup"] = (
                        "Skipped - MinIO upload failed, files remain for frontend access"
                    )

                finalizer_payload = {
                    "thread_id": state.get("thread_id"),
                    "session_id": state.get("session_id"),
                    "success": True,
                    "vcs": "github",
                    "branch": branch_name,
                    "repository": f"{github_owner}/{github_repo}",
                    "files_count": len(files_to_commit),
                    "branch_url": push_result.get("branch_url"),
                    "commit_sha": push_result.get("commit_sha"),
                    "pr_created": auto_create_pr,
                }

                if auto_create_pr and artifacts.get("github_pr_url"):
                    finalizer_payload["pr_url"] = artifacts.get("github_pr_url")
                    finalizer_payload["pr_number"] = artifacts.get(
                        "github_pr_number"
                    )

                _emit("developer.finalizer_completed", finalizer_payload)

                notification_email = state.get("notification_email") or _resolve_notification_email(
                    state.get("session_id")
                )
                if notification_email:
                    try:
                        from app.services.utils.email_notifications import send_notification_email

                        project_name = state.get("project_name", "Proyecto")
                        branch_url = push_result.get("branch_url", "")
                        files_count = len(files_to_commit)
                        commit_sha = push_result.get("commit_sha", "")[:7]  # Short SHA

                        repo_url = branch_url.rsplit("/tree/", 1)[0] if branch_url else ""
                        if not repo_url and artifacts.get("github_repo_url"):
                            repo_url = artifacts["github_repo_url"]

                        pr_url = artifacts.get("github_pr_url", "")
                        pr_number = artifacts.get("github_pr_number", "")

                        email_data = build_success_email(
                            project_name=project_name,
                            files_count=files_count,
                            commit_sha=commit_sha,
                            repo_url=repo_url,
                            branch_name=branch_name,
                            pr_url=pr_url or None,
                            pr_number=pr_number or None,
                        )

                        sent = send_notification_email(
                            notification_email,
                            email_data["subject"],
                            email_data["text_body"],
                            email_data["html_body"]
                        )
                        logs["notification_email_completion"] = "sent" if sent else "failed"
                        logger.info(
                            "[Finalizer] Completion email %s | email=%s",
                            "sent" if sent else "failed",
                            notification_email
                        )
                    except Exception as email_exc:
                        logger.warning(
                            "[Finalizer] Failed to send completion email | error=%s",
                            str(email_exc)
                        )
                        logs["notification_email_completion"] = f"error: {str(email_exc)}"

                return _finalize_result(files_for_snapshot=files_to_commit)

            except GitHubIntegrationError as github_exc:
                error_msg = str(github_exc)
                logger.error(f"GitHub integration error: {error_msg}")
                logs["vcs"] = f"GitHub integration error: {error_msg}"
                logs["vcs_error"] = error_msg

                logger.warning(
                    " GitHub integration error - attempting MinIO fallback..."
                )
                fallback_uploaded = False
                try:
                    _upload_workspace_artifacts(
                        state, artifacts, logs, files_to_commit=files_to_commit
                    )
                    logs["vcs_fallback"] = (
                        "Code saved to MinIO as backup after GitHub integration error"
                    )
                    logger.info("Code successfully saved to MinIO as fallback")
                    fallback_uploaded = True
                except Exception as minio_exc:
                    logger.error(f"MinIO fallback failed: {minio_exc}")
                    logs["vcs_fallback_error"] = str(minio_exc)
                if fallback_uploaded:
                    base_workspace_dir = os.getenv("WORKSPACE_DIR", "/workspace")
                    if project_id:
                        workspace_dir = os.path.join(base_workspace_dir, project_id)
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=True
                        )
                    else:
                        _cleanup_workspace_dir(
                            base_workspace_dir, logs, remove_entire_dir=False
                        )

                _emit(
                    "developer.finalizer_error",
                    {
                        "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                        "vcs": "github",
                        "error": error_msg,
                    },
                )

                if not artifacts.get("workspace_snapshot") and files_to_commit:
                    _attach_workspace_snapshot(
                        artifacts,
                        project_id=state.get("project_id"),
                        files_to_commit=files_to_commit,
                    )

                return _finalize_result(files_for_snapshot=files_to_commit)

            except Exception as github_exc:
                error_msg = str(github_exc)
                logger.error(f"Unexpected GitHub error: {error_msg}", exc_info=True)
                logs["vcs"] = f"Unexpected GitHub error: {error_msg}"
                logs["vcs_error"] = error_msg

                logger.warning(" Unexpected error - attempting MinIO fallback...")
                fallback_uploaded = False
                try:
                    _upload_workspace_artifacts(
                        state, artifacts, logs, files_to_commit=files_to_commit
                    )
                    logs["vcs_fallback"] = (
                        "Code saved to MinIO as backup after unexpected error"
                    )
                    logger.info("Code successfully saved to MinIO as fallback")
                    fallback_uploaded = True
                except Exception as minio_exc:
                    logger.error(f"MinIO fallback failed: {minio_exc}")
                    logs["vcs_fallback_error"] = str(minio_exc)
                if fallback_uploaded:
                    base_workspace_dir = os.getenv("WORKSPACE_DIR", "/workspace")
                    if project_id:
                        workspace_dir = os.path.join(base_workspace_dir, project_id)
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=True
                        )
                    else:
                        _cleanup_workspace_dir(
                            base_workspace_dir, logs, remove_entire_dir=False
                        )

                _emit(
                    "developer.finalizer_error",
                    {
                        "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                        "vcs": "github",
                        "error": error_msg,
                    },
                )

                if not artifacts.get("workspace_snapshot") and files_to_commit:
                    _attach_workspace_snapshot(
                        artifacts,
                        project_id=state.get("project_id"),
                        files_to_commit=files_to_commit,
                    )

            return _finalize_result(files_for_snapshot=files_to_commit)

        if bitbucket_enabled:
            atlassian_config = state.get("atlassian_config", {})
            workspace = atlassian_config.get("bitbucket_workspace")
            repo_slug = atlassian_config.get("repo_slug")

            if not workspace or not repo_slug:
                logs["vcs"] = (
                    "Bitbucket config missing (workspace/repo_slug); skipped push"
                )
                _emit(
                    "developer.finalizer_vcs_skipped",
                    {
                        "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                        "reason": "bitbucket_config_missing",
                    },
                )
                return _finalize_result()

            atlassian = AtlassianRetriever()
            push_result = atlassian.push_to_bitbucket(
                workspace=workspace,
                repo_slug=repo_slug,
                branch_name=branch_name,
                commit_message=commit_message,
                files_to_commit=files_to_commit,
                base_branch=atlassian_config.get("base_branch", "main"),
            )

            if push_result.get("success"):
                logs["vcs"] = (
                    f"Code pushed to Bitbucket: {workspace}/{repo_slug}:{branch_name}"
                )
                artifacts["bitbucket_branch"] = branch_name
                artifacts["bitbucket_repository"] = f"{workspace}/{repo_slug}"

                create_pr = atlassian_config.get("auto_create_pr", False)
                if create_pr:
                    pr_result = atlassian.create_pull_request(
                        workspace=workspace,
                        repo_slug=repo_slug,
                        source_branch=branch_name,
                        destination_branch=atlassian_config.get("base_branch", "main"),
                        title=commit_message,
                        description=f"Automated PR for {first_task_key}\n\nGenerated by Developer Agent",
                    )
                    if pr_result.get("success"):
                        logs["vcs_pr"] = f"PR created: {pr_result.get('pr_url')}"
                        artifacts["pull_request_url"] = pr_result.get("pr_url")
                        artifacts["pull_request_id"] = pr_result.get("pr_id")

                logger.info(
                    "[DeveloperGraph] Uploading workspace to MinIO before cleanup..."
                )
                minio_upload_success = False
                try:
                    _upload_workspace_artifacts(
                        state, artifacts, logs, files_to_commit=files_to_commit
                    )
                    minio_upload_success = True
                    logger.info(
                        "[DeveloperGraph] Workspace uploaded to MinIO successfully"
                    )
                except Exception as minio_exc:
                    logger.error(
                        f"[DeveloperGraph] Failed to upload to MinIO: {minio_exc}"
                    )
                    logs["minio_upload_error"] = str(minio_exc)

                if minio_upload_success:
                    if project_id:
                        workspace_dir = os.path.join(base_workspace_dir, project_id)
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=True
                        )
                    else:
                        workspace_dir = base_workspace_dir
                        _cleanup_workspace_dir(
                            workspace_dir, logs, remove_entire_dir=False
                        )
                else:
                    logger.warning(
                        "[DeveloperGraph] Workspace NOT cleaned - MinIO upload failed. Files remain accessible."
                    )
                    logs["workspace_cleanup"] = (
                        "Skipped - MinIO upload failed, files remain for frontend access"
                    )

                _emit(
                    "developer.finalizer_completed",
                    {
                        "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                        "success": True,
                        "vcs": "bitbucket",
                        "branch": branch_name,
                        "repository": f"{workspace}/{repo_slug}",
                        "files_count": len(files_to_commit),
                    },
                )
            else:
                error_msg = push_result.get("error", "Unknown error")
                logs["vcs"] = f"Failed to push to Bitbucket: {error_msg}"
                logs["vcs_error"] = error_msg
                _emit(
                    "developer.finalizer_failed",
                    {
                        "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                        "vcs": "bitbucket",
                        "error": error_msg,
                    },
                )

    except Exception as exc:
        logs["vcs"] = f"VCS error: {exc}"
        logs["vcs_error"] = str(exc)
        _emit(
            "developer.finalizer_error",
            {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "error": str(exc)},
        )

    files_for_snapshot = None
    if "files_to_commit" in locals() and files_to_commit:
        files_for_snapshot = files_to_commit

    return _finalize_result(files_for_snapshot=files_for_snapshot)
