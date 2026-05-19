"""Atlassian integration via MCP Hub for Jira, Confluence, and Bitbucket."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class AtlassianRetriever:
    """Client for retrieving data from Jira, Confluence and pushing to Bitbucket via MCP Hub."""

    def __init__(self, mcp_hub_url: Optional[str] = None, project_id: Optional[str] = None, user_id: Optional[str] = None):
        """Initialize Atlassian retriever.
        
        Args:
            mcp_hub_url: URL of MCP Hub service (default from env)
            project_id: Project ID for vault credential resolution (optional)
            user_id: User ID for vault credential resolution (optional)
        """
        self.mcp_hub_url = (mcp_hub_url or os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")).rstrip("/")
        self.project_id = project_id
        self.user_id = user_id
        logger.info(f"AtlassianRetriever initialized with MCP Hub: {self.mcp_hub_url} | project_id={project_id} | user_id={user_id}")

    def get_jira_tasks(
        self, 
        project_key: str,
        max_results: int = 50,
    ) -> List[Dict[str, Any]]:
        """Retrieve Jira tasks/issues for a project.
        
        Args:
            project_key: Jira project key (e.g., "PROJ")
            max_results: Maximum number of issues to retrieve
            
        Returns:
            List of Jira issues with relevant fields
        """
        try:
            logger.info(f"Fetching Jira tasks for project: {project_key}")
            
            arguments = {
                "jql": f"project = {project_key} ORDER BY created DESC",
                "max_results": max_results,
            }
            if self.project_id:
                arguments["project_id"] = self.project_id
            if self.user_id:
                arguments["user_id"] = self.user_id
            
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "search_jira_issues",  #  FIX: Use correct tool name from MCP Hub
                        "arguments": arguments
                    }
                )
                response.raise_for_status()
                result = response.json()
            
            if not result.get("success"):
                error_msg = result.get("error", "Unknown error fetching Jira tasks")
                logger.warning(f"Jira API error: {error_msg}")
                return []
            
            content = result.get("content", [])
            if isinstance(content, list) and content:
                text_content = content[0].get("text", "") if isinstance(content[0], dict) else str(content[0])
            else:
                text_content = str(content)
            
            issues = []
            if "issues" in result:
                raw_issues = result["issues"]
            elif text_content:
                import json
                try:
                    parsed = json.loads(text_content)
                    raw_issues = parsed.get("issues", [])
                except (json.JSONDecodeError, AttributeError):
                    raw_issues = []
            else:
                raw_issues = []
            
            for issue in raw_issues:
                fields = issue.get("fields", {})
                issues.append({
                    "key": issue.get("key"),
                    "id": issue.get("id"),
                    "summary": fields.get("summary", ""),
                    "description": fields.get("description", ""),
                    "status": fields.get("status", {}).get("name", ""),
                    "issue_type": fields.get("issuetype", {}).get("name", ""),
                    "priority": fields.get("priority", {}).get("name", ""),
                    "assignee": fields.get("assignee", {}).get("displayName") if fields.get("assignee") else None,
                    "created": fields.get("created", ""),
                })
            
            logger.info(f" Retrieved {len(issues)} Jira tasks from project {project_key}")
            return issues
            
        except httpx.HTTPError as exc:
            logger.error(f" HTTP error fetching Jira tasks: {exc}")
            return []
        except Exception as exc:
            logger.error(f" Error fetching Jira tasks: {exc}")
            return []

    def get_confluence_docs(
        self,
        space_key: str,
        project_name: Optional[str] = None,
        max_results: int = 25,
    ) -> List[Dict[str, Any]]:
        """Retrieve Confluence documentation pages for a space.
        
        Args:
            space_key: Confluence space key (e.g., "PROJ")
            project_name: Optional project name to filter pages
            max_results: Maximum number of pages to retrieve
            
        Returns:
            List of Confluence pages with content
        """
        try:
            logger.info(f"Fetching Confluence docs from space: {space_key}")
            
            arguments = {
                "query": f"space = {space_key} AND type = page ORDER BY lastModified DESC",  #  FIX: Use "query" not "cql"
                "space_key": space_key,  #  FIX: Add space_key as separate parameter
                "max_results": max_results,  #  FIX: Use "max_results" not "limit"
            }
            if self.project_id:
                arguments["project_id"] = self.project_id
            if self.user_id:
                arguments["user_id"] = self.user_id
            
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "search_confluence_pages",  #  FIX: Use correct tool name from MCP Hub
                        "arguments": arguments
                    }
                )
                response.raise_for_status()
                result = response.json()
            
            if not result.get("success"):
                error_msg = result.get("error", "Unknown error fetching Confluence docs")
                logger.warning(f"Confluence API error: {error_msg}")
                return []
            
            content = result.get("content", [])
            if isinstance(content, list) and content:
                text_content = content[0].get("text", "") if isinstance(content[0], dict) else str(content[0])
            else:
                text_content = str(content)
            
            pages = []
            if "results" in result:
                raw_pages = result["results"]
            elif text_content:
                import json
                try:
                    parsed = json.loads(text_content)
                    raw_pages = parsed.get("results", [])
                except (json.JSONDecodeError, AttributeError):
                    raw_pages = []
            else:
                raw_pages = []
            
            for page in raw_pages:
                page_title = page.get("title", "")
                
                if project_name and project_name.lower() not in page_title.lower():
                    continue
                
                page_id = page.get("id")
                page_content = self._get_confluence_page_content(page_id) if page_id else ""
                
                pages.append({
                    "id": page_id,
                    "title": page_title,
                    "url": page.get("_links", {}).get("webui", ""),
                    "excerpt": page.get("excerpt", ""),
                    "content": page_content,
                    "last_modified": page.get("lastModified", ""),
                })
            
            logger.info(f" Retrieved {len(pages)} Confluence docs from space {space_key}")
            return pages
            
        except httpx.HTTPError as exc:
            logger.error(f" HTTP error fetching Confluence docs: {exc}")
            return []
        except Exception as exc:
            logger.error(f" Error fetching Confluence docs: {exc}")
            return []

    def _get_confluence_page_content(self, page_id: str) -> str:
        """Get full content of a Confluence page.
        
        Args:
            page_id: Confluence page ID
            
        Returns:
            Page content in markdown or plain text
        """
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.post(
                    f"{self.mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "confluence_get_page",  #  FIX: Use "name" not "tool_name"
                        "arguments": {
                            "page_id": page_id,
                        }
                    }
                )
                response.raise_for_status()
                result = response.json()
            
            if not result.get("success"):
                return ""
            
            content = result.get("content", [])
            if isinstance(content, list) and content:
                text_content = content[0].get("text", "") if isinstance(content[0], dict) else str(content[0])
                return text_content
            
            return str(content)
            
        except Exception as exc:
            logger.warning(f"Could not fetch content for page {page_id}: {exc}")
            return ""

    def push_to_bitbucket(
        self,
        workspace: str,
        repo_slug: str,
        branch_name: str,
        commit_message: str,
        files_to_commit: List[Dict[str, str]],
        base_branch: str = "main",
    ) -> Dict[str, Any]:
        """Push code changes to Bitbucket repository.
        
        Args:
            workspace: Bitbucket workspace slug
            repo_slug: Repository slug
            branch_name: Name of the branch to create/update
            commit_message: Commit message
            files_to_commit: List of dicts with 'path' and 'content' keys
            base_branch: Base branch to branch from (default: main)
            
        Returns:
            Dict with success status and commit details
        """
        try:
            logger.info(f"Pushing code to Bitbucket: {workspace}/{repo_slug}:{branch_name}")
            
            
            with httpx.Client(timeout=60.0) as client:
                try:
                    create_branch_response = client.post(
                        f"{self.mcp_hub_url}/mcp/tools/call",
                        json={
                            "name": "bitbucket_create_branch",  #  FIX: Use "name" not "tool_name"
                            "arguments": {
                                "workspace": workspace,
                                "repo_slug": repo_slug,
                                "branch_name": branch_name,
                                "base_branch": base_branch,
                            }
                        }
                    )
                    create_branch_response.raise_for_status()
                    logger.info(f" Branch created: {branch_name}")
                except Exception as branch_exc:
                    logger.warning(f"Branch creation warning (may already exist): {branch_exc}")
                
                # Note: Bitbucket API typically requires individual file commits or using git directly
                
                commit_response = client.post(
                    f"{self.mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "bitbucket_commit_files",  #  FIX: Use "name" not "tool_name"
                        "arguments": {
                            "workspace": workspace,
                            "repo_slug": repo_slug,
                            "branch": branch_name,
                            "message": commit_message,
                            "files": files_to_commit,
                        }
                    }
                )
                commit_response.raise_for_status()
                commit_result = commit_response.json()
            
            if not commit_result.get("success"):
                error_msg = commit_result.get("error", "Unknown error pushing to Bitbucket")
                logger.error(f" Bitbucket commit error: {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                }
            
            logger.info(f" Code pushed successfully to {workspace}/{repo_slug}:{branch_name}")
            
            return {
                "success": True,
                "branch": branch_name,
                "commit_message": commit_message,
                "files_count": len(files_to_commit),
                "repository": f"{workspace}/{repo_slug}",
            }
            
        except httpx.HTTPError as exc:
            logger.error(f" HTTP error pushing to Bitbucket: {exc}")
            return {
                "success": False,
                "error": str(exc),
            }
        except Exception as exc:
            logger.error(f" Error pushing to Bitbucket: {exc}")
            return {
                "success": False,
                "error": str(exc),
            }

    def create_pull_request(
        self,
        workspace: str,
        repo_slug: str,
        source_branch: str,
        destination_branch: str,
        title: str,
        description: str,
    ) -> Dict[str, Any]:
        """Create a pull request in Bitbucket.
        
        Args:
            workspace: Bitbucket workspace slug
            repo_slug: Repository slug
            source_branch: Source branch name
            destination_branch: Destination branch name
            title: PR title
            description: PR description
            
        Returns:
            Dict with PR details
        """
        try:
            logger.info(f"Creating PR: {source_branch} → {destination_branch}")
            
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.mcp_hub_url}/mcp/tools/call",
                    json={
                        "name": "bitbucket_create_pullrequest",  #  FIX: Use "name" not "tool_name"
                        "arguments": {
                            "workspace": workspace,
                            "repo_slug": repo_slug,
                            "title": title,
                            "source_branch": source_branch,
                            "destination_branch": destination_branch,
                            "description": description,
                        }
                    }
                )
                response.raise_for_status()
                result = response.json()
            
            if not result.get("success"):
                error_msg = result.get("error", "Unknown error creating PR")
                logger.warning(f"PR creation error: {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                }
            
            logger.info(f" Pull request created successfully")
            
            return {
                "success": True,
                "pr_url": result.get("pr_url", ""),
                "pr_id": result.get("pr_id", ""),
            }
            
        except Exception as exc:
            logger.error(f" Error creating PR: {exc}")
            return {
                "success": False,
                "error": str(exc),
            }
