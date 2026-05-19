"""
GitHub Client - Main orchestrator for GitHub code pushing via MCP.

This module provides functions to:
1. Push generated code to a GitHub repository
2. Create pull requests
3. Handle branch creation and commits
"""

import logging
from typing import Any, Dict, List, Optional

import httpx

from .exceptions import (
    GitHubAuthenticationError,
    GitHubIntegrationError,
    GitHubPushError,
    GitHubRepositoryNotFoundError,
)

logger = logging.getLogger(__name__)

def _is_empty_repo_error(error_text: str, status_code: Optional[int] = None) -> bool:
    """Return True if error indicates an empty repo or missing default branch."""
    text = (error_text or "").lower()
    if "empty" in text:
        return True
    # GitHub returns 404 when default branch ref does not exist (empty repo).
    if "git/ref/heads" in text and "404" in text:
        return True
    if "failed to get branch reference" in text or "failed to get reference" in text:
        return True
    if status_code == 404 and "ref/heads" in text:
        return True
    return False


def _unwrap_mcp_response(payload: Any) -> Dict[str, Any]:
    """Normalize MCP Hub/Proxy responses to a result dict."""
    if not isinstance(payload, dict):
        return {"success": True, "result": payload, "error": ""}

    # MCP Hub wrapper format
    if "success" in payload and "result" in payload:
        return {
            "success": bool(payload.get("success")),
            "result": payload.get("result"),
            "error": payload.get("error") or "",
        }

    # Proxy format (direct tool response)
    if payload.get("isError") is True:
        return {"success": False, "result": payload, "error": "MCP tool returned isError"}

    return {"success": True, "result": payload, "error": ""}


async def push_code_to_github(
    mcp_hub_url: str,
    owner: str,
    repo: str,
    branch_name: str,
    commit_message: str,
    files_to_commit: List[Dict[str, str]],
    base_branch: str = "main",
    session_id: str = "",
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Push generated code to GitHub repository.
    
    Args:
        mcp_hub_url: URL of the MCP Hub service
        owner: GitHub username or organization
        repo: Repository name
        branch_name: Name of the branch to create/update
        commit_message: Commit message
        files_to_commit: List of dicts with 'path' and 'content' keys
        base_branch: Base branch to create new branch from (default: 'main')
        session_id: Session ID for tracking
    
    Returns:
        Dict with:
        - success: bool
        - branch: str (branch name)
        - commit_sha: str (commit SHA)
        - repository_url: str
        - files_count: int
        - errors: List[str] (if any)
    
    Raises:
        GitHubIntegrationError: If push fails
    """
    logger.info(
        f"🚀 Starting GitHub push | owner={owner} | repo={repo} | "
        f"branch={branch_name} | files={len(files_to_commit)} | session={session_id[:8]}"
    )
    
    result = {
        "success": False,
        "branch": branch_name,
        "repository_url": f"https://github.com/{owner}/{repo}",
        "files_count": len(files_to_commit),
        "errors": [],
    }
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Step 1: Check if branch exists, create if not
            # For empty repositories, skip branch creation (push_files will create the branch)
            logger.info(f"📋 Step 1: Checking if branch {branch_name} exists")
            
            try:
                branch_args = {
                    "owner": owner,
                    "repo": repo,
                    "branch": branch_name,
                    "from_branch": base_branch,
                }
                if project_id:
                    branch_args["project_id"] = project_id
                if user_id:
                    branch_args["user_id"] = user_id
                
                branch_response = await client.post(
                    f"{mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "create_branch",
                        "arguments": branch_args,
                    }
                )
                branch_response.raise_for_status()
                logger.info(f"✅ Branch {branch_name} created")
            except httpx.HTTPStatusError as e:
                error_text = str(e)
                if "already exists" in error_text.lower():
                    logger.info(f"ℹ️ Branch {branch_name} already exists, will update")
                elif _is_empty_repo_error(error_text, e.response.status_code) or "409" in str(
                    e.response.status_code
                ):
                    # Repository is empty, skip branch creation - push_files will handle it
                    logger.info(
                        "ℹ️ Repository has no default branch, skipping branch creation (push_files will create it)"
                    )
                else:
                    # For other errors, log but continue - push_files might still work
                    logger.warning(f"⚠️ Branch creation failed: {e}, continuing with push_files")
            except Exception as e:
                # Non-HTTP errors, log but continue
                error_text = str(e).lower()
                if "empty" in error_text:
                    logger.info(f"ℹ️ Repository is empty, skipping branch creation")
                else:
                    logger.warning(f"⚠️ Branch creation error: {e}, continuing with push_files")
            
            # Step 2: Push all files in batch using push_files
            logger.info(f"📤 Step 2: Pushing {len(files_to_commit)} files to {branch_name}")
            
            # Format files for push_files MCP tool
            files_payload = [
                {"path": file["path"], "content": file["content"]}
                for file in files_to_commit
            ]
            
            push_args = {
                "owner": owner,
                "repo": repo,
                "branch": branch_name,
                "message": commit_message,
                "files": files_payload,
            }
            if project_id:
                push_args["project_id"] = project_id
            if user_id:
                push_args["user_id"] = user_id
            
            # Try push_files first (works for non-empty repos)
            try:
                push_response = await client.post(
                    f"{mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "push_files",
                        "arguments": push_args,
                    }
                )
                
                # Check response before raising - empty repos return 200 but with error in body
                if push_response.status_code >= 400:
                    response_text = push_response.text
                    if _is_empty_repo_error(response_text, push_response.status_code) or (
                        push_response.status_code == 409
                    ):
                        raise httpx.HTTPStatusError(
                            "Repository has no default branch",
                            request=push_response.request,
                            response=push_response
                        )
                    push_response.raise_for_status()
                
                push_data = push_response.json()
                normalized = _unwrap_mcp_response(push_data)
                if not normalized["success"]:
                    error_text = normalized["error"] or "MCP hub reported tool failure"
                    raise httpx.HTTPStatusError(
                        error_text,
                        request=push_response.request,
                        response=push_response,
                    )
                push_data = normalized["result"]
                
                # Also check response body for errors (MCP returns 200 even on errors)
                if isinstance(push_data, dict):
                    error_info = push_data.get("error", "")
                    if _is_empty_repo_error(str(error_info), push_response.status_code):
                        raise httpx.HTTPStatusError(
                            "Repository has no default branch",
                            request=push_response.request,
                            response=push_response
                        )
                
                # Extract commit SHA from response
                commit_sha = None
                if isinstance(push_data, dict):
                    content = push_data.get("content", [])
                    if content and isinstance(content, list):
                        first_item = content[0]
                        if isinstance(first_item, dict):
                            text_data = first_item.get("text")
                            if isinstance(text_data, dict):
                                commit_sha = text_data.get("sha")
                
                result["success"] = True
                result["commit_sha"] = commit_sha or "unknown"
                result["branch_url"] = f"https://github.com/{owner}/{repo}/tree/{branch_name}"
                
                logger.info(
                    f"✅ Successfully pushed {len(files_to_commit)} files | "
                    f"branch={branch_name} | commit_sha={commit_sha[:7] if commit_sha else 'N/A'}"
                )
            except httpx.HTTPStatusError as e:
                error_text = str(e)
                # Check if repository is empty or default branch missing
                if _is_empty_repo_error(error_text, e.response.status_code) or (
                    e.response.status_code == 409 and "empty" in e.response.text.lower()
                ):
                    logger.info(
                        "ℹ️ Repository has no default branch, using create_or_update_file for first commit"
                    )
                    # For empty repos, use create_or_update_file for each file
                    # IMPORTANT: Sort files by path depth to create directories first
                    # This ensures parent directories exist before creating files in subdirectories
                    files_sorted = sorted(files_payload, key=lambda f: f["path"].count("/"))
                    
                    commit_sha = None
                    errors = []
                    for idx, file_info in enumerate(files_sorted):
                        try:
                            file_args = {
                                "owner": owner,
                                "repo": repo,
                                "path": file_info["path"],
                                "content": file_info["content"],
                                # Use same message for all files to create single commit
                                "message": commit_message,
                                "branch": branch_name,
                            }
                            if project_id:
                                file_args["project_id"] = project_id
                            if user_id:
                                file_args["user_id"] = user_id
                            
                            logger.debug(f"📝 Creating file {idx + 1}/{len(files_payload)}: {file_info['path']}")
                            
                            file_response = await client.post(
                                f"{mcp_hub_url}/mcp/tools/call",
                                json={
                                    "name": "create_or_update_file",
                                    "arguments": file_args,
                                }
                            )
                            file_response.raise_for_status()
                            file_data = file_response.json()
                            normalized = _unwrap_mcp_response(file_data)
                            if not normalized["success"]:
                                error_text = normalized["error"] or "MCP hub reported tool failure"
                                raise httpx.HTTPStatusError(
                                    error_text,
                                    request=file_response.request,
                                    response=file_response,
                                )
                            file_data = normalized["result"]
                            
                            # Check for errors in response
                            if isinstance(file_data, dict):
                                error_info = file_data.get("error", "")
                                if error_info:
                                    errors.append(f"{file_info['path']}: {error_info}")
                                    logger.warning(f"⚠️ Error creating {file_info['path']}: {error_info}")
                                else:
                                    logger.debug(f"✅ Created {file_info['path']}")
                            
                            # Extract commit SHA from first successful file
                            if commit_sha is None and isinstance(file_data, dict):
                                content = file_data.get("content", [])
                                if content and isinstance(content, list):
                                    first_item = content[0]
                                    if isinstance(first_item, dict):
                                        text_data = first_item.get("text")
                                        if isinstance(text_data, dict):
                                            commit_sha = text_data.get("sha")
                        except Exception as e:
                            error_msg = f"{file_info['path']}: {str(e)}"
                            errors.append(error_msg)
                            logger.error(f"❌ Failed to create {file_info['path']}: {e}")
                            # Continue with other files even if one fails
                    
                    result["success"] = True
                    result["commit_sha"] = commit_sha or "unknown"
                    result["branch_url"] = f"https://github.com/{owner}/{repo}/tree/{branch_name}"
                    
                    logger.info(
                        f"✅ Successfully created {len(files_payload)} files in empty repository | "
                        f"branch={branch_name} | commit_sha={commit_sha[:7] if commit_sha else 'N/A'}"
                    )
                else:
                    # Re-raise if it's a different error
                    raise
            
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP error {e.response.status_code}: {e.response.text}"
        logger.error(f"❌ GitHub push failed: {error_msg}")
        result["errors"].append(error_msg)
        
        if "404 not found" in error_msg.lower():
            raise GitHubRepositoryNotFoundError(
                f"Repository {owner}/{repo} not found."
            ) from e

        if e.response.status_code == 401:
            raise GitHubAuthenticationError(
                "GitHub authentication failed. Check GITHUB_TOKEN."
            ) from e
        elif e.response.status_code == 404:
            raise GitHubRepositoryNotFoundError(
                f"Repository {owner}/{repo} not found."
            ) from e
        else:
            raise GitHubPushError(error_msg) from e
            
    except httpx.RequestError as e:
        error_msg = f"Request error: {str(e)}"
        logger.error(f"❌ GitHub push failed: {error_msg}")
        result["errors"].append(error_msg)
        raise GitHubIntegrationError(error_msg) from e
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.error(f"❌ GitHub push failed: {error_msg}", exc_info=True)
        result["errors"].append(error_msg)
        raise GitHubIntegrationError(error_msg) from e
    
    return result


async def ensure_github_repository(
    mcp_hub_url: str,
    owner: str,
    repo: str,
    *,
    description: Optional[str] = None,
    private: bool = True,
    auto_init: bool = True,
    gitignore_template: Optional[str] = None,
    license_template: Optional[str] = None,
    organization: Optional[str] = None,
    session_id: str = "",
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Ensure the GitHub repository exists via MCP create_repository tool."""

    payload: Dict[str, Any] = {
        "name": repo,
        "description": description
        or f"Repository generated by IA-Factory (session {session_id or 'n/a'})",
        "private": private,
        "autoInit": auto_init,
    }
    if organization:
        payload["organization"] = organization
    # Pass project_id and user_id for vault credential resolution
    if project_id:
        payload["project_id"] = project_id
    if user_id:
        payload["user_id"] = user_id

    logger.info(
        "🛠️ Ensuring GitHub repository exists | owner=%s | repo=%s | private=%s",
        owner,
        repo,
        private,
    )

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={"name": "create_repository", "arguments": payload},
            )
            if response.status_code >= 400:
                response.raise_for_status()
            response_data = _unwrap_mcp_response(response.json())
            if not response_data["success"]:
                error_msg = response_data["error"] or "MCP hub reported tool failure"
                if "already exists" in error_msg.lower():
                    logger.info(
                        "ℹ️ Repository already exists: https://github.com/%s/%s",
                        owner,
                        repo,
                    )
                    return {"created": False, "already_exists": True}
                raise GitHubIntegrationError(error_msg)
            logger.info("✅ Repository ensured: https://github.com/%s/%s", owner, repo)
            return {"created": True}
    except httpx.HTTPStatusError as exc:
        text = exc.response.text.lower()
        if exc.response.status_code in {409, 422} and (
            "already exists" in text or "name already exists" in text or "exists" in text
        ):
            logger.info("ℹ️ Repository already exists: https://github.com/%s/%s", owner, repo)
            return {"created": False, "already_exists": True}
        error_msg = f"Failed to ensure repository: {exc.response.status_code} {exc.response.text}"
        logger.error("❌ %s", error_msg)
        raise GitHubIntegrationError(error_msg) from exc
    except Exception as exc:
        logger.error("❌ Unexpected error ensuring repository: %s", exc)
        raise GitHubIntegrationError(str(exc)) from exc


async def create_github_pull_request(
    mcp_hub_url: str,
    owner: str,
    repo: str,
    title: str,
    head_branch: str,
    base_branch: str = "main",
    body: str = "",
    draft: bool = False,
    session_id: str = "",
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a pull request on GitHub.
    
    Args:
        mcp_hub_url: URL of the MCP Hub service
        owner: GitHub username or organization
        repo: Repository name
        title: PR title
        head_branch: Source branch (the branch with changes)
        base_branch: Target branch (default: 'main')
        body: PR description
        draft: Create as draft PR
        session_id: Session ID for tracking
    
    Returns:
        Dict with:
        - success: bool
        - pr_url: str
        - pr_number: int
        - errors: List[str] (if any)
    
    Raises:
        GitHubIntegrationError: If PR creation fails
    """
    logger.info(
        f"🔀 Creating GitHub PR | owner={owner} | repo={repo} | "
        f"head={head_branch} | base={base_branch} | session={session_id[:8]}"
    )
    
    result = {
        "success": False,
        "errors": [],
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            pr_args = {
                "owner": owner,
                "repo": repo,
                "title": title,
                "head": head_branch,
                "base": base_branch,
                "body": body,
                "draft": draft,
            }
            if project_id:
                pr_args["project_id"] = project_id
            if user_id:
                pr_args["user_id"] = user_id
            
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "create_pull_request",
                    "arguments": pr_args,
                }
            )
            response.raise_for_status()
            pr_data = response.json()
            normalized = _unwrap_mcp_response(pr_data)
            if not normalized["success"]:
                error_msg = normalized["error"] or "MCP hub reported tool failure"
                raise httpx.HTTPStatusError(error_msg, request=response.request, response=response)
            pr_data = normalized["result"]
            
            # Extract PR info from response
            pr_url = None
            pr_number = None
            
            if isinstance(pr_data, dict):
                content = pr_data.get("content", [])
                if content and isinstance(content, list):
                    first_item = content[0]
                    if isinstance(first_item, dict):
                        text_data = first_item.get("text")
                        if isinstance(text_data, dict):
                            pr_url = text_data.get("html_url")
                            pr_number = text_data.get("number")
            
            result["success"] = True
            result["pr_url"] = pr_url or f"https://github.com/{owner}/{repo}/pulls"
            result["pr_number"] = pr_number
            
            logger.info(
                f"✅ Pull request created | PR #{pr_number} | {pr_url}"
            )
            
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP error {e.response.status_code}: {e.response.text}"
        logger.error(f"❌ GitHub PR creation failed: {error_msg}")
        result["errors"].append(error_msg)
        raise GitHubIntegrationError(error_msg) from e
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.error(f"❌ GitHub PR creation failed: {error_msg}", exc_info=True)
        result["errors"].append(error_msg)
        raise GitHubIntegrationError(error_msg) from e
    
    return result
