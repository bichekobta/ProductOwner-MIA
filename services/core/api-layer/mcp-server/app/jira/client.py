"""Jira client using Atlassian Python API.

This module provides an async wrapper around the atlassian-python-api library
for Jira operations. It handles authentication, API calls, and error handling.

VAULT INTEGRATION:
When vault is enabled (default), credentials are resolved from the Credentials Vault
service with fallback to environment variables if vault resolution fails.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx
from atlassian import Jira

from ..config import settings
from ..exceptions import (
    JiraAuthenticationError,
    JiraError,
    JiraNotFoundError,
    JiraPermissionError,
)

logger = logging.getLogger("mcp-atlassian.jira.client")


class JiraClient:
    """Async wrapper for Atlassian Jira API.

    This client handles:
    - Authentication (API token, Personal Access Token, OAuth)
    - Issue creation (Epic, Task, Subtask)
    - Issue search (JQL)
    - Error handling and logging
    - Vault credentials resolution (when enabled)
    """

    def __init__(
        self,
        url: Optional[str] = None,
        auth: Optional[tuple[str, str] | str] = None,
        vault_credentials = None
    ):
        """Initialize Jira client with configuration.

        Priority:
        1. Vault credentials (if vault_credentials provided)
        2. Explicit url/auth parameters
        3. Settings from environment variables

        Args:
            url: Jira URL (optional, will use vault or settings)
            auth: Authentication (optional, will use vault or settings)
            vault_credentials: VaultCredentials object from vault_resolver
        """
        # Determine URL and auth based on priority
        if vault_credentials:
            # Use vault credentials
            self.url = vault_credentials.url
            self.auth = vault_credentials.get_auth()
            logger.info(
                f"Jira client using vault credentials | "
                f"source={vault_credentials.source} | "
                f"credential_id={vault_credentials.credential_id}"
            )
        elif url and auth:
            # Use explicit parameters
            self.url = url
            self.auth = auth
            logger.info("Jira client using explicit credentials")
        else:
            # Fallback to environment variables (legacy behavior)
            if not settings.is_jira_configured():
                raise JiraAuthenticationError(
                    "Jira is not properly configured. Check JIRA_URL and authentication credentials."
                )
            self.url = settings.jira_url
            self.auth = settings.get_jira_auth()
            logger.info("Jira client using environment variable credentials")

        # Validate we have credentials
        if not self.url or not self.auth:
            raise JiraAuthenticationError(
                "No Jira credentials available. Configure vault or environment variables."
            )

        # Initialize Atlassian Jira client
        if isinstance(self.auth, tuple):
            # Basic auth (username, token)
            username, token = self.auth
            self.jira = Jira(
                url=self.url,
                username=username,
                password=token,
                cloud=True,
            )
            logger.info(f"Jira client initialized with basic auth for {username}")
        elif isinstance(self.auth, str):
            # Personal Access Token or Bearer token
            if self.auth.startswith("Bearer "):
                # OAuth token
                token = self.auth.replace("Bearer ", "")
                self.jira = Jira(url=self.url, token=token, cloud=True)
                logger.info("Jira client initialized with OAuth token")
            else:
                # Personal Access Token
                self.jira = Jira(url=self.url, token=self.auth, cloud=False)
                logger.info("Jira client initialized with Personal Access Token")
        else:
            raise JiraAuthenticationError("Invalid Jira authentication configuration")

    def _get_account_id(self) -> str:
        """Get the current user's account ID.

        Returns:
            Account ID string

        Raises:
            JiraAuthenticationError: If unable to get user info
        """
        try:
            user_info = self.jira.myself()
            account_id = user_info.get("accountId")
            if not account_id:
                raise JiraAuthenticationError("Unable to get account ID from user info")
            return account_id
        except Exception as e:
            logger.error(f"Failed to get account ID: {str(e)}")
            raise JiraAuthenticationError(f"Failed to authenticate with Jira: {str(e)}")

    def _format_description_adf(self, text: str) -> Dict[str, Any]:
        """Format text as Atlassian Document Format (ADF).

        Args:
            text: Plain text description

        Returns:
            ADF formatted description
        """
        # Split text into paragraphs
        paragraphs = text.split("\n\n") if text else [""]
        
        content = []
        for para in paragraphs:
            if para.strip():
                content.append({
                    "type": "paragraph",
                    "content": [{"type": "text", "text": para.strip()}],
                })
        
        # If no content, add empty paragraph
        if not content:
            content = [{
                "type": "paragraph",
                "content": [{"type": "text", "text": ""}],
            }]
        
        return {
            "type": "doc",
            "version": 1,
            "content": content,
        }

    async def create_epic(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create an Epic in Jira.

        Args:
            project_key: Jira project key (e.g., "KAN")
            summary: Epic title/summary
            description: Epic description (optional)
            labels: List of labels to add (optional)

        Returns:
            Dictionary with created epic details:
            {
                "key": "KAN-123",
                "id": "10001",
                "url": "https://...",
                "summary": "Epic title"
            }

        Raises:
            JiraError: If epic creation fails
        """
        try:
            logger.info(f"Creating Epic in project {project_key}: {summary}")

            # Get available issue types for the project to find Epic type
            issue_types = await self.get_issue_types(project_key)
            
            # Find Epic issue type (try different names)
            epic_type = None
            epic_names = ["Epic", "Épica", "epic", "ÉPICA"]
            for issue_type in issue_types:
                type_name = issue_type.get("name", "")
                if type_name in epic_names:
                    epic_type = issue_type
                    break
            
            # If Epic not found, try to find by hierarchy level (Epics are usually level 1)
            if not epic_type:
                for issue_type in issue_types:
                    if issue_type.get("hierarchy_level") == 1 and not issue_type.get("subtask", False):
                        epic_type = issue_type
                        logger.info(f"Using issue type '{epic_type.get('name')}' as Epic (hierarchy level 1)")
                        break
            
            # If still not found, use the first available issue type (fallback)
            if not epic_type and issue_types:
                epic_type = issue_types[0]
                logger.warning(f"Epic type not found, using first available type: {epic_type.get('name')}")
            
            if not epic_type:
                raise JiraError(f"No issue types available for project {project_key}")

            # Build Epic payload using the found issue type
            # Use ID if available, otherwise use name
            # Note: 'reporter' field is automatically set by Jira to the authenticated user
            # and cannot be manually set in Jira Cloud, so we don't include it
            if epic_type.get("id"):
                issuetype_field = {"id": str(epic_type["id"])}
            else:
                issuetype_field = {"name": epic_type.get("name")}
            
            fields = {
                "project": {"key": project_key},
                "issuetype": issuetype_field,
                "summary": summary,
            }

            # Add description if provided
            if description:
                # Use plain text instead of ADF for projects configured with string type
                fields["description"] = description

            # Add labels if provided
            if labels:
                fields["labels"] = labels

            # Create issue
            result = self.jira.create_issue(fields=fields)

            epic_key = result.get("key")
            epic_id = result.get("id")

            logger.info(f"✅ Epic created: {epic_key}")

            return {
                "key": epic_key,
                "id": epic_id,
                "url": f"{self.url}/browse/{epic_key}",
                "summary": summary,
            }

        except Exception as e:
            logger.error(f"Failed to create Epic: {str(e)}")
            raise JiraError(f"Failed to create Epic: {str(e)}")

    async def create_task(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        parent_key: Optional[str] = None,
        labels: Optional[List[str]] = None,
        priority: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a Task in Jira.

        Args:
            project_key: Jira project key (e.g., "KAN")
            summary: Task title/summary
            description: Task description (optional)
            parent_key: Parent Epic key to link to (optional)
            labels: List of labels to add (optional)
            priority: Priority name (e.g., "High", "Medium", "Low")

        Returns:
            Dictionary with created task details:
            {
                "key": "KAN-124",
                "id": "10002",
                "url": "https://...",
                "summary": "Task title",
                "parent_key": "KAN-123"
            }

        Raises:
            JiraError: If task creation fails
        """
        try:
            logger.info(f"Creating Task in project {project_key}: {summary}")

            # Get available issue types for the project to find Task type
            issue_types = await self.get_issue_types(project_key)
            
            # Find Task issue type (try different names)
            task_type = None
            task_names = ["Task", "Tarea", "Story", "Historia", "User Story"]
            for issue_type in issue_types:
                type_name = issue_type.get("name", "")
                if type_name in task_names:
                    task_type = issue_type
                    break
            
            # If Task not found, try to find by hierarchy level (Tasks are usually level 0, not subtasks)
            # Skip Epic types (they're usually level 1)
            if not task_type:
                for issue_type in issue_types:
                    hierarchy_level = issue_type.get("hierarchy_level", 0)
                    if hierarchy_level == 0 and not issue_type.get("subtask", False):
                        task_type = issue_type
                        logger.info(f"Using issue type '{task_type.get('name')}' as Task (hierarchy level 0)")
                        break
            
            # If still not found, use the first non-subtask issue type (fallback)
            if not task_type and issue_types:
                for issue_type in issue_types:
                    if not issue_type.get("subtask", False):
                        task_type = issue_type
                        logger.warning(f"Task type not found, using: {task_type.get('name')}")
                        break
            
            if not task_type:
                raise JiraError(f"No suitable issue types available for Task in project {project_key}")

            # Build Task payload using the found issue type
            # Use ID if available, otherwise use name
            # Note: 'reporter' field is automatically set by Jira to the authenticated user
            # and cannot be manually set in Jira Cloud, so we don't include it
            if task_type.get("id"):
                issuetype_field = {"id": str(task_type["id"])}
            else:
                issuetype_field = {"name": task_type.get("name")}
            
            fields = {
                "project": {"key": project_key},
                "issuetype": issuetype_field,
                "summary": summary,
            }

            # Add description if provided
            if description:
                # Use plain text instead of ADF for projects configured with string type
                fields["description"] = description

            # Link to parent Epic if provided
            if parent_key:
                fields["parent"] = {"key": parent_key}
                logger.info(f"  Linking to parent Epic: {parent_key}")

            # Add labels if provided
            if labels:
                fields["labels"] = labels

            # Add priority if provided
            if priority:
                fields["priority"] = {"name": priority}

            # Create issue
            result = self.jira.create_issue(fields=fields)

            task_key = result.get("key")
            task_id = result.get("id")

            logger.info(f"✅ Task created: {task_key}")

            return {
                "key": task_key,
                "id": task_id,
                "url": f"{self.url}/browse/{task_key}",
                "summary": summary,
                "parent_key": parent_key,
            }

        except Exception as e:
            logger.error(f"Failed to create Task: {str(e)}")
            raise JiraError(f"Failed to create Task: {str(e)}")

    async def create_story(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        labels: Optional[List[str]] = None,
        priority: Optional[str] = None,
        story_points: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Create a User Story in Jira.

        Args:
            project_key: Jira project key (e.g., "KAN")
            summary: Story title/summary
            description: Story description (optional)
            labels: List of labels to add (optional)
            priority: Priority name (e.g., "High", "Medium", "Low")
            story_points: Story points estimation (optional)

        Returns:
            Dictionary with created story details:
            {
                "key": "KAN-124",
                "id": "10002",
                "url": "https://...",
                "summary": "Story title"
            }

        Raises:
            JiraError: If story creation fails
        """
        try:
            logger.info(f"Creating Story in project {project_key}: {summary}")

            # Get available issue types for the project to find Story type
            issue_types = await self.get_issue_types(project_key)
            
            # Find Story/Historia issue type (PRIORITIZE Story over Task)
            story_type = None
            story_names = ["Story", "Historia", "User Story", "Historia de Usuario"]
            
            for issue_type in issue_types:
                type_name = issue_type.get("name", "")
                if type_name in story_names:
                    story_type = issue_type
                    logger.info(f"Found Story type: {type_name}")
                    break
            
            # If Story not found, try to find by hierarchy level (Stories are usually level 0, not subtasks)
            # Skip Epic types (they're usually level 1)
            if not story_type:
                for issue_type in issue_types:
                    hierarchy_level = issue_type.get("hierarchy_level", 0)
                    if hierarchy_level == 0 and not issue_type.get("subtask", False):
                        story_type = issue_type
                        logger.info(f"Using issue type '{story_type.get('name')}' as Story (hierarchy level 0)")
                        break
            
            if not story_type:
                raise JiraError(f"No suitable issue types available for Story in project {project_key}")

            # Build Story payload using the found issue type
            if story_type.get("id"):
                issuetype_field = {"id": str(story_type["id"])}
            else:
                issuetype_field = {"name": story_type.get("name")}
            
            fields = {
                "project": {"key": project_key},
                "issuetype": issuetype_field,
                "summary": summary,
            }

            # Add description if provided
            if description:
                fields["description"] = description

            # Add labels if provided
            if labels:
                fields["labels"] = labels

            # Add priority if provided
            if priority:
                fields["priority"] = {"name": priority}

            # Add story points if provided (customfield_10016 is common for Story Points)
            # Note: This field ID may vary per Jira instance
            if story_points is not None:
                try:
                    fields["customfield_10016"] = story_points
                except Exception:
                    logger.warning(f"Could not set story points - field may not exist")

            # Create issue
            result = self.jira.create_issue(fields=fields)

            story_key = result.get("key")
            story_id = result.get("id")

            logger.info(f"✅ Story created: {story_key}")

            return {
                "key": story_key,
                "id": story_id,
                "url": f"{self.url}/browse/{story_key}",
                "summary": summary,
            }

        except Exception as e:
            logger.error(f"Failed to create Story: {str(e)}")
            raise JiraError(f"Failed to create Story: {str(e)}")

    async def create_subtask(
        self,
        parent_key: str,
        summary: str,
        description: str = "",
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a Subtask in Jira.

        Args:
            parent_key: Parent Task/Story key (e.g., "KAN-124")
            summary: Subtask title/summary
            description: Subtask description (optional)
            labels: List of labels to add (optional)

        Returns:
            Dictionary with created subtask details:
            {
                "key": "KAN-125",
                "id": "10003",
                "url": "https://...",
                "summary": "Subtask title",
                "parent_key": "KAN-124"
            }

        Raises:
            JiraError: If subtask creation fails
        """
        import asyncio
        
        try:
            logger.info(f"Creating Subtask under {parent_key}: {summary}")

            # Get parent issue to extract project with retry logic
            # Jira may need a moment to index newly created issues
            max_retries = 3
            retry_delay = 1.0  # Start with 1 second
            parent_issue = None
            project_key = None
            
            for attempt in range(max_retries):
                try:
                    # Execute synchronous Jira API call in thread to avoid blocking
                    parent_issue = await asyncio.to_thread(self.jira.issue, parent_key)
                    project_key = parent_issue["fields"]["project"]["key"]
                    logger.debug(f"✅ Successfully retrieved parent issue {parent_key} on attempt {attempt + 1}")
                    break
                except Exception as parent_error:
                    error_msg = str(parent_error).lower()
                    if attempt < max_retries - 1:
                        # Check if it's a "not found" or "permission" error
                        if "no existe" in error_msg or "not exist" in error_msg or "permission" in error_msg or "not found" in error_msg:
                            logger.warning(
                                f"⚠️  Parent issue {parent_key} not accessible (attempt {attempt + 1}/{max_retries}): {parent_error}. "
                                f"Waiting {retry_delay}s before retry..."
                            )
                            await asyncio.sleep(retry_delay)
                            retry_delay *= 2  # Exponential backoff
                        else:
                            # Non-retryable error, raise immediately
                            raise
                    else:
                        # Last attempt failed
                        logger.error(f"❌ Failed to retrieve parent issue {parent_key} after {max_retries} attempts: {parent_error}")
                        raise JiraError(
                            f"La incidencia padre '{parent_key}' no existe o no tienes permiso para verla. "
                            f"Error: {parent_error}. "
                            f"Verifica que la tarea padre se haya creado correctamente y que tengas permisos para acceder a ella."
                        ) from parent_error
            
            if not project_key:
                raise JiraError(f"No se pudo obtener el project_key de la issue padre {parent_key}")

            # Build Subtask payload
            # Note: 'reporter' field is automatically set by Jira to the authenticated user
            # and cannot be manually set in Jira Cloud, so we don't include it
            fields = {
                "project": {"key": project_key},
                "issuetype": {"name": "Sub-task"},
                "summary": summary,
                "parent": {"key": parent_key},
            }

            # Add description if provided
            if description:
                # Use plain text instead of ADF for projects configured with string type
                fields["description"] = description

            # Add labels if provided
            if labels:
                fields["labels"] = labels

            # Create issue
            result = self.jira.create_issue(fields=fields)

            subtask_key = result.get("key")
            subtask_id = result.get("id")

            logger.info(f"✅ Subtask created: {subtask_key}")

            return {
                "key": subtask_key,
                "id": subtask_id,
                "url": f"{self.url}/browse/{subtask_key}",
                "summary": summary,
                "parent_key": parent_key,
            }

        except Exception as e:
            logger.error(f"Failed to create Subtask: {str(e)}")
            raise JiraError(f"Failed to create Subtask: {str(e)}")

    async def search_issues(
        self, jql: str, max_results: int = 50, fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Search Jira issues using JQL.

        Args:
            jql: JQL query string (e.g., "project = KAN AND status = 'To Do'")
            max_results: Maximum number of results to return (default: 50)
            fields: List of fields to return (default: key, summary, status, type)

        Returns:
            List of matching issues with their details

        Raises:
            JiraError: If search fails
        """
        try:
            logger.info(f"Searching Jira with JQL: {jql}")

            # Default fields if not specified
            if not fields:
                fields = ["summary", "status", "issuetype", "priority", "assignee"]

            # Execute JQL search
            results = self.jira.jql(jql, limit=max_results, fields=",".join(fields))

            issues = []
            for issue in results.get("issues", []):
                issue_key = issue.get("key")
                issue_fields = issue.get("fields", {})

                issues.append(
                    {
                        "key": issue_key,
                        "id": issue.get("id"),
                        "summary": issue_fields.get("summary", ""),
                        "status": issue_fields.get("status", {}).get("name", ""),
                        "type": issue_fields.get("issuetype", {}).get("name", ""),
                        "priority": issue_fields.get("priority", {}).get("name", ""),
                        "assignee": issue_fields.get("assignee", {}).get("displayName")
                        if issue_fields.get("assignee")
                        else None,
                        "url": f"{self.url}/browse/{issue_key}",
                    }
                )

            logger.info(f"✅ Found {len(issues)} issues")
            return issues

        except Exception as e:
            logger.error(f"Failed to search issues: {str(e)}")
            raise JiraError(f"Failed to search issues: {str(e)}")

    async def get_issue(self, issue_key: str) -> Dict[str, Any]:
        """Get details of a specific Jira issue.

        Args:
            issue_key: Issue key (e.g., "KAN-123")

        Returns:
            Issue details

        Raises:
            JiraNotFoundError: If issue not found
            JiraError: If retrieval fails
        """
        try:
            logger.info(f"Getting issue: {issue_key}")

            issue = self.jira.issue(issue_key)

            return {
                "key": issue.get("key"),
                "id": issue.get("id"),
                "summary": issue["fields"].get("summary", ""),
                "status": issue["fields"].get("status", {}).get("name", ""),
                "type": issue["fields"].get("issuetype", {}).get("name", ""),
                "url": f"{self.url}/browse/{issue_key}",
            }

        except Exception as e:
            if "does not exist" in str(e).lower():
                raise JiraNotFoundError(f"Issue {issue_key} not found")
            logger.error(f"Failed to get issue: {str(e)}")
            raise JiraError(f"Failed to get issue: {str(e)}")

    async def update_issue(
        self, issue_key: str, fields: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update a Jira issue.

        Args:
            issue_key: Issue key to update
            fields: Fields to update

        Returns:
            Updated issue details

        Raises:
            JiraError: If update fails
        """
        try:
            logger.info(f"Updating issue: {issue_key}")

            self.jira.update_issue_field(issue_key, fields)

            logger.info(f"✅ Issue updated: {issue_key}")

            # Return updated issue
            return await self.get_issue(issue_key)

        except Exception as e:
            logger.error(f"Failed to update issue: {str(e)}")
            raise JiraError(f"Failed to update issue: {str(e)}")

    async def get_projects(self) -> List[Dict[str, Any]]:
        """Get list of accessible Jira projects.

        Returns:
            List of projects with key, name, and type

        Raises:
            JiraError: If retrieval fails
        """
        try:
            logger.info("Getting Jira projects")

            projects = self.jira.projects()

            result = []
            for project in projects:
                result.append(
                    {
                        "key": project.get("key"),
                        "id": project.get("id"),
                        "name": project.get("name"),
                        "type": project.get("projectTypeKey", "unknown"),
                    }
                )

            logger.info(f"✅ Found {len(result)} projects")
            return result

        except Exception as e:
            logger.error(f"Failed to get projects: {str(e)}")
            raise JiraError(f"Failed to get projects: {str(e)}")

    async def project_exists(self, project_key: str) -> bool:
        """Check if a Jira project exists.

        Args:
            project_key: Project key to check (e.g., "KAN")

        Returns:
            True if project exists, False otherwise
        """
        try:
            project_key_upper = project_key.strip().upper()
            projects = await self.get_projects()
            return any(
                p.get("key", "").upper() == project_key_upper
                for p in projects
            )
        except Exception as e:
            logger.warning(f"Could not verify project existence: {str(e)}")
            return False

    async def get_project_by_key(self, project_key: str) -> Optional[Dict[str, Any]]:
        """Get a Jira project by its key.

        Args:
            project_key: Project key (e.g., "KAN")

        Returns:
            Project dictionary with key, name, id, etc. or None if not found
        """
        try:
            project_key_upper = project_key.strip().upper()
            projects = await self.get_projects()
            return next(
                (p for p in projects if p.get("key", "").upper() == project_key_upper),
                None
            )
        except Exception as e:
            logger.warning(f"Could not get project by key: {str(e)}")
            return None

    async def find_unique_project_key(
        self, base_key: str, project_name: str, max_attempts: int = 10
    ) -> str:
        """Find a unique project key, appending a number if the base key is taken.

        If a project with the base key exists but has a different name,
        this will generate a unique key by appending numbers (e.g., PFV1, PFV2, etc.)
        
        If the base_key is a GUID (10 alphanumeric chars), it's assumed to be unique
        and no verification is performed (UUID4 collision probability is negligible).

        Args:
            base_key: Base project key (e.g., "PFV" or GUID like "A1B2C3D4E5")
            project_name: Project name to check against existing project
            max_attempts: Maximum number of attempts to find unique key

        Returns:
            Unique project key
        """
        base_key_upper = base_key.strip().upper()
        
        # 🚀 OPTIMIZATION: If key is a GUID (10 alphanumeric chars), assume it's unique
        # UUID4 collision probability is ~0 (36^10 = 3.6 × 10^15 combinations)
        # Pattern: exactly 10 chars, all alphanumeric uppercase
        import re
        is_guid = len(base_key_upper) == 10 and re.match(r'^[A-Z0-9]{10}$', base_key_upper)
        
        if is_guid:
            logger.info(
                f"🔑 GUID detected for project key '{base_key_upper}' - skipping uniqueness check "
                f"(collision probability is negligible)"
            )
            return base_key_upper
        
        # Check if base key exists (only for non-GUID keys)
        existing_project = await self.get_project_by_key(base_key_upper)
        
        if not existing_project:
            # Base key is available
            return base_key_upper
        
        # Check if existing project has the same name
        existing_name = existing_project.get("name", "")
        if existing_name.strip() == project_name.strip():
            # Same name and key - it's the same project
            logger.info(f"Project with key '{base_key_upper}' and name '{project_name}' already exists")
            return base_key_upper
        
        # Different name - need to generate unique key
        logger.info(
            f"Project key '{base_key_upper}' exists but with different name "
            f"('{existing_name}' vs '{project_name}'). Generating unique key..."
        )
        
        # Try to extract version number from project name (e.g., "v9" from "prueba-fabio v9")
        import re
        version_match = re.search(r'\bv?(\d+)\b', project_name, re.IGNORECASE)
        if version_match:
            version = version_match.group(1)
            # Try using version in key (e.g., PFV9)
            candidate_key = f"{base_key_upper}{version}"
            if not await self.project_exists(candidate_key):
                logger.info(f"Generated unique key with version: {candidate_key}")
                return candidate_key
        
        # Fallback: try sequential numbers
        for i in range(1, max_attempts + 1):
            candidate_key = f"{base_key_upper}{i}"
            if not await self.project_exists(candidate_key):
                logger.info(f"Generated unique key: {candidate_key}")
                return candidate_key
        
        # If all attempts failed, raise error
        raise JiraError(
            f"Could not generate unique project key after {max_attempts} attempts. "
            f"Base key: {base_key_upper}"
        )

    async def create_project(
        self,
        project_key: str,
        project_name: str,
        project_type: str = "software",
        project_template_key: Optional[str] = None,
        lead_account_id: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new Jira project.

        Args:
            project_key: Project key (e.g., "PFV")
            project_name: Project name (e.g., "Prueba Fabio v4")
            project_type: Project type (default: "software")
            project_template_key: Project template key for Scrum/Kanban (e.g., "com.pyxis.greenhopper.jira:gh-scrum-template")
            lead_account_id: Account ID of project lead (optional, uses current user if not provided)
            description: Project description (optional)

        Returns:
            Dictionary with created project details:
            {
                "key": "PFV",
                "id": "10001",
                "name": "Prueba Fabio v4",
                "url": "https://..."
            }

        Raises:
            JiraError: If project creation fails
        """
        try:
            project_key_upper = project_key.strip().upper()
            logger.info(f"Creating Jira project: {project_key_upper} - {project_name}")

            # Get account ID for project lead (use current user if not provided)
            if not lead_account_id:
                lead_account_id = self._get_account_id()

            # Build project creation payload
            project_data = {
                "key": project_key_upper,
                "name": project_name,
                "projectTypeKey": project_type,
                "leadAccountId": lead_account_id,
            }

            # Add project template key if provided (for Scrum/Kanban templates)
            if project_template_key:
                project_data["projectTemplateKey"] = project_template_key
                logger.info(f"Using project template: {project_template_key}")

            # Add description if provided
            if description:
                project_data["description"] = description

            # Create project using Jira API
            # Note: The atlassian library doesn't have a direct create_project method,
            # so we'll use the REST API directly
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None

                response = await client.post(
                    f"{self.url}/rest/api/2/project",
                    json=project_data,
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )

                if response.status_code == 201:
                    result = response.json()
                    logger.info(f"✅ Jira project created: {result.get('key')}")
                    return {
                        "key": result.get("key"),
                        "id": result.get("id"),
                        "name": result.get("name"),
                        "url": f"{self.url}/browse/{result.get('key')}",
                    }
                elif response.status_code == 400:
                    error_data = response.json()
                    error_msg = error_data.get("errors", {}).get("projectKey", "Project key already exists or is invalid")
                    if "already exists" in error_msg.lower() or "duplicate" in error_msg.lower():
                        logger.info(f"ℹ️  Project {project_key_upper} already exists")
                        # Try to get the existing project
                        projects = await self.get_projects()
                        existing = next(
                            (p for p in projects if p.get("key", "").upper() == project_key_upper),
                            None
                        )
                        if existing:
                            return {
                                "key": existing.get("key"),
                                "id": existing.get("id"),
                                "name": existing.get("name"),
                                "url": f"{self.url}/browse/{existing.get('key')}",
                            }
                    raise JiraError(f"Failed to create project: {error_msg}")
                else:
                    error_text = response.text
                    logger.error(f"Failed to create project: {error_text}")
                    raise JiraError(f"Failed to create project: HTTP {response.status_code} - {error_text}")

        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to create Jira project: {str(e)}")
            raise JiraError(f"Failed to create Jira project: {str(e)}")

    async def get_issue_types(self, project_key: str) -> List[Dict[str, Any]]:
        """Get available issue types for a project.

        Args:
            project_key: Project key (e.g., "KAN")

        Returns:
            List of issue types with id, name, and hierarchy level

        Raises:
            JiraError: If retrieval fails
        """
        try:
            logger.info(f"Getting issue types for project {project_key}")

            # Get project
            project = self.jira.project(project_key)

            # Get issue types from project
            issue_types = project.get("issueTypes", [])

            result = []
            for issue_type in issue_types:
                result.append(
                    {
                        "id": issue_type.get("id"),
                        "name": issue_type.get("name"),
                        "description": issue_type.get("description", ""),
                        "subtask": issue_type.get("subtask", False),
                        "hierarchy_level": issue_type.get("hierarchyLevel", 0),
                    }
                )

            logger.info(f"✅ Found {len(result)} issue types")
            return result

        except Exception as e:
            logger.error(f"Failed to get issue types: {str(e)}")
            raise JiraError(f"Failed to get issue types: {str(e)}")

    async def create_sprint(
        self,
        board_id: int,
        sprint_name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        goal: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a sprint in a Jira board.
        
        Args:
            board_id: ID of the Jira board
            sprint_name: Name of the sprint (e.g., "Sprint 1")
            start_date: Optional start date in ISO format (e.g., "2024-01-01T00:00:00.000Z")
            end_date: Optional end date in ISO format
            goal: Optional sprint goal description
            
        Returns:
            Dictionary with sprint details:
            {
                "id": 123,
                "name": "Sprint 1",
                "state": "future",
                "board_id": 1,
                "start_date": "...",
                "end_date": "..."
            }
            
        Raises:
            JiraError: If sprint creation fails
        """
        try:
            logger.info(f"Creating sprint '{sprint_name}' in board {board_id}")
            
            # Build sprint payload
            sprint_data = {
                "name": sprint_name,
                "originBoardId": board_id,
            }
            
            if start_date:
                sprint_data["startDate"] = start_date
            if end_date:
                sprint_data["endDate"] = end_date
            if goal:
                sprint_data["goal"] = goal
            
            # Use Jira Agile API to create sprint
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None
                
                response = await client.post(
                    f"{self.url}/rest/agile/1.0/sprint",
                    json=sprint_data,
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )
                
                if response.status_code == 201:
                    result = response.json()
                    logger.info(f"✅ Sprint created: {result.get('name')} (ID: {result.get('id')})")
                    return {
                        "id": result.get("id"),
                        "name": result.get("name"),
                        "state": result.get("state"),
                        "board_id": result.get("originBoardId"),
                        "start_date": result.get("startDate"),
                        "end_date": result.get("endDate"),
                        "goal": result.get("goal"),
                    }
                else:
                    error_text = response.text
                    logger.error(f"Failed to create sprint: {error_text}")
                    raise JiraError(f"Failed to create sprint: HTTP {response.status_code} - {error_text}")
                    
        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to create sprint: {str(e)}")
            raise JiraError(f"Failed to create sprint: {str(e)}")
    
    async def get_sprints(self, board_id: int) -> List[Dict[str, Any]]:
        """Get all sprints for a board.
        
        Args:
            board_id: ID of the Jira board
            
        Returns:
            List of sprints with id, name, state, and dates
            
        Raises:
            JiraError: If retrieval fails
        """
        try:
            logger.info(f"Getting sprints for board {board_id}")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None
                
                response = await client.get(
                    f"{self.url}/rest/agile/1.0/board/{board_id}/sprint",
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )
                
                if response.status_code == 200:
                    result = response.json()
                    sprints = result.get("values", [])
                    logger.info(f"✅ Found {len(sprints)} sprints")
                    return [
                        {
                            "id": sprint.get("id"),
                            "name": sprint.get("name"),
                            "state": sprint.get("state"),
                            "start_date": sprint.get("startDate"),
                            "end_date": sprint.get("endDate"),
                            "goal": sprint.get("goal"),
                        }
                        for sprint in sprints
                    ]
                else:
                    error_text = response.text
                    logger.error(f"Failed to get sprints: {error_text}")
                    raise JiraError(f"Failed to get sprints: HTTP {response.status_code} - {error_text}")
                    
        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to get sprints: {str(e)}")
            raise JiraError(f"Failed to get sprints: {str(e)}")
    
    async def start_sprint(
        self,
        sprint_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Start a sprint (move from future to active state).
        
        Args:
            sprint_id: ID of the sprint to start
            start_date: Optional start date in ISO format (defaults to now)
            end_date: Optional end date in ISO format (defaults to 2 weeks from start)
            
        Returns:
            Dictionary with updated sprint details
            
        Raises:
            JiraError: If starting sprint fails
        """
        try:
            logger.info(f"Starting sprint {sprint_id}")
            
            # Generate default dates if not provided
            from datetime import datetime, timedelta
            
            if not start_date:
                # Default: now
                now = datetime.utcnow()
                start_date = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            
            if not end_date:
                # Default: 2 weeks from start
                start_dt = datetime.strptime(start_date[:19], "%Y-%m-%dT%H:%M:%S")
                end_dt = start_dt + timedelta(days=14)
                end_date = end_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            
            # Build update payload
            update_data = {
                "state": "active",
                "startDate": start_date,
                "endDate": end_date
            }
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None
                
                response = await client.post(
                    f"{self.url}/rest/agile/1.0/sprint/{sprint_id}",
                    json=update_data,
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"✅ Sprint started: {result.get('name')} (ID: {result.get('id')})")
                    return {
                        "id": result.get("id"),
                        "name": result.get("name"),
                        "state": result.get("state"),
                        "start_date": result.get("startDate"),
                        "end_date": result.get("endDate"),
                    }
                else:
                    error_text = response.text
                    logger.error(f"Failed to start sprint: {error_text}")
                    raise JiraError(f"Failed to start sprint: HTTP {response.status_code} - {error_text}")
                    
        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to start sprint: {str(e)}")
            raise JiraError(f"Failed to start sprint: {str(e)}")

    async def get_boards(self, project_key: str) -> List[Dict[str, Any]]:
        """Get all boards for a project.
        
        Args:
            project_key: Project key (e.g., "KAN")
            
        Returns:
            List of boards with id, name, and type
            
        Raises:
            JiraError: If retrieval fails
        """
        try:
            logger.info(f"Getting boards for project {project_key}")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None
                
                response = await client.get(
                    f"{self.url}/rest/agile/1.0/board",
                    params={"projectKeyOrId": project_key},
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )
                
                if response.status_code == 200:
                    result = response.json()
                    boards = result.get("values", [])
                    logger.info(f"✅ Found {len(boards)} boards")
                    return [
                        {
                            "id": board.get("id"),
                            "name": board.get("name"),
                            "type": board.get("type"),
                        }
                        for board in boards
                    ]
                else:
                    error_text = response.text
                    logger.error(f"Failed to get boards: {error_text}")
                    raise JiraError(f"Failed to get boards: HTTP {response.status_code} - {error_text}")
                    
        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to get boards: {str(e)}")
            raise JiraError(f"Failed to get boards: {str(e)}")
    
    async def add_issues_to_sprint(
        self,
        sprint_id: int,
        issue_keys: List[str],
    ) -> Dict[str, Any]:
        """Add issues to a sprint.
        
        Args:
            sprint_id: ID of the sprint
            issue_keys: List of issue keys to add (e.g., ["KAN-1", "KAN-2"])
            
        Returns:
            Dictionary with result:
            {
                "sprint_id": 123,
                "added_count": 2,
                "issue_keys": ["KAN-1", "KAN-2"]
            }
            
        Raises:
            JiraError: If adding issues fails
        """
        try:
            logger.info(f"Adding {len(issue_keys)} issues to sprint {sprint_id}")
            
            # Use Jira Agile API to add issues to sprint
            async with httpx.AsyncClient(timeout=30.0) as client:
                auth = self.auth
                if isinstance(auth, tuple):
                    username, token = auth
                    auth_header = httpx.BasicAuth(username, token)
                elif isinstance(auth, str):
                    auth_header = {"Authorization": f"Bearer {auth}" if not auth.startswith("Bearer ") else auth}
                else:
                    auth_header = None
                
                response = await client.post(
                    f"{self.url}/rest/agile/1.0/sprint/{sprint_id}/issue",
                    json={"issues": issue_keys},
                    auth=auth_header if isinstance(auth_header, httpx.BasicAuth) else None,
                    headers=auth_header if not isinstance(auth_header, httpx.BasicAuth) else None,
                )
                
                if response.status_code == 204:
                    logger.info(f"✅ Added {len(issue_keys)} issues to sprint {sprint_id}")
                    return {
                        "sprint_id": sprint_id,
                        "added_count": len(issue_keys),
                        "issue_keys": issue_keys,
                    }
                else:
                    error_text = response.text
                    logger.error(f"Failed to add issues to sprint: {error_text}")
                    raise JiraError(f"Failed to add issues to sprint: HTTP {response.status_code} - {error_text}")
                    
        except JiraError:
            raise
        except Exception as e:
            logger.error(f"Failed to add issues to sprint: {str(e)}")
            raise JiraError(f"Failed to add issues to sprint: {str(e)}")

    async def link_task_to_epic(
        self, task_key: str, epic_key: str
    ) -> bool:
        """Link a task (Story) to an Epic using the appropriate Epic Link field.
        
        This method automatically detects the correct Epic Link field by querying
        the available fields and finding the one with type 'com.pyxis.greenhopper.jira:gh-epic-link'.
        
        Args:
            task_key: Task/Story issue key (e.g., "PROJ-123")
            epic_key: Epic issue key (e.g., "PROJ-100")
            
        Returns:
            True if linking succeeded, False if Epic Link field not found
            
        Raises:
            JiraError: If linking fails due to API error
        """
        try:
            logger.info(f"Linking task {task_key} to epic {epic_key}")
            
            # Get all fields to find the Epic Link field ID
            fields = self.jira.get_all_fields()
            
            # Find Epic Link field (type: com.pyxis.greenhopper.jira:gh-epic-link)
            epic_link_field_id = None
            for field in fields:
                field_type = field.get("schema", {}).get("custom", "")
                field_name = field.get("name", "").lower()
                
                # Look for either the specific custom field type or name containing "epic link"
                if (
                    field_type == "com.pyxis.greenhopper.jira:gh-epic-link"
                    or "epic link" in field_name
                ):
                    epic_link_field_id = field.get("id")
                    logger.info(f"Found Epic Link field: {epic_link_field_id} ({field.get('name')})")
                    break
            
            if not epic_link_field_id:
                logger.warning(f"Epic Link field not found in project - cannot link {task_key} to {epic_key}")
                return False
            
            # Update the task with the Epic Link
            update_fields = {epic_link_field_id: epic_key}
            
            response = self.jira.update_issue_field(
                key=task_key,
                fields=update_fields
            )
            
            logger.info(f"✅ Successfully linked task {task_key} to epic {epic_key}")
            return True
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to link task {task_key} to epic {epic_key}: {error_msg}")
            raise JiraError(f"Failed to link task to epic: {error_msg}")


# Singleton instance (for environment variable-based client)
_jira_client: Optional[JiraClient] = None


def get_jira_client(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    use_vault: bool = True
) -> JiraClient:
    """Get or create Jira client with vault credentials support.

    When use_vault=True (default), attempts to resolve credentials from vault
    with fallback to singleton instance using environment variables.

    When use_vault=False, returns singleton instance using environment variables.

    Args:
        project_id: Project ID for vault credential resolution
        user_id: User ID for vault credential resolution
        use_vault: Whether to use vault credentials (default: True)

    Returns:
        JiraClient instance

    Raises:
        JiraAuthenticationError: If Jira is not configured
    """
    global _jira_client

    # If vault is disabled or not requested, use singleton with env vars
    if not use_vault or not settings.vault_enabled:
        if _jira_client is None:
            _jira_client = JiraClient()
        return _jira_client

    # Try to resolve vault credentials
    try:
        # Import here to avoid circular dependency
        from ..vault_resolver import resolve_jira_credentials
        import asyncio

        # Resolve credentials from vault (async)
        # We use asyncio.run since this function might be called from sync context
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're already in an async context, can't use asyncio.run
                # Fall back to sync client for now
                logger.warning(
                    "Cannot resolve vault credentials in running event loop, "
                    "using environment variables"
                )
                if _jira_client is None:
                    _jira_client = JiraClient()
                return _jira_client
        except RuntimeError:
            # No event loop running
            pass

        vault_credentials = asyncio.run(
            resolve_jira_credentials(project_id=project_id, user_id=user_id)
        )

        if vault_credentials:
            # Create new client with vault credentials
            # Don't cache it as it's project/user-specific
            return JiraClient(vault_credentials=vault_credentials)
        else:
            # No vault credentials found, fallback to env vars
            logger.warning(
                f"No vault credentials found for project_id={project_id}, "
                f"user_id={user_id}, falling back to environment variables"
            )
            if _jira_client is None:
                _jira_client = JiraClient()
            return _jira_client

    except Exception as e:
        logger.error(
            f"Error resolving vault credentials: {e}, "
            f"falling back to environment variables",
            exc_info=True
        )
        # Fallback to singleton with env vars
        if _jira_client is None:
            _jira_client = JiraClient()
        return _jira_client


async def get_jira_client_async(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    use_vault: bool = True
) -> JiraClient:
    """Get or create Jira client with vault credentials support (async version).

    This is the preferred method to call from async contexts as it properly
    handles async vault credential resolution.

    Args:
        project_id: Project ID for vault credential resolution
        user_id: User ID for vault credential resolution
        use_vault: Whether to use vault credentials (default: True)

    Returns:
        JiraClient instance

    Raises:
        JiraAuthenticationError: If Jira is not configured
    """
    global _jira_client

    # If vault is disabled or not requested, use singleton with env vars
    if not use_vault or not settings.vault_enabled:
        if _jira_client is None:
            _jira_client = JiraClient()
        return _jira_client

    # Try to resolve vault credentials
    try:
        from ..vault_resolver import resolve_jira_credentials

        vault_credentials = await resolve_jira_credentials(
            project_id=project_id, user_id=user_id
        )

        if vault_credentials:
            # Create new client with vault credentials
            # Don't cache it as it's project/user-specific
            return JiraClient(vault_credentials=vault_credentials)
        else:
            # No vault credentials found, fallback to env vars
            logger.warning(
                f"No vault credentials found for project_id={project_id}, "
                f"user_id={user_id}, falling back to environment variables"
            )
            if _jira_client is None:
                _jira_client = JiraClient()
            return _jira_client

    except Exception as e:
        logger.error(
            f"Error resolving vault credentials: {e}, "
            f"falling back to environment variables",
            exc_info=True
        )
        # Fallback to singleton with env vars
        if _jira_client is None:
            _jira_client = JiraClient()
        return _jira_client
