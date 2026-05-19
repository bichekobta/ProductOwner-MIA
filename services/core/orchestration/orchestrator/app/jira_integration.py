"""Jira Integration Manager for IA-Factory.

Provides automated project creation, epic and user story generation,
and progress tracking integration with Jira via MCP Atlassian.
Integrates with SessionManager, HandoffManager, and QualityGatesManager.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

# Add project root to path for imports
project_root = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../../..")
)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from libs.common.config import ConfigManager
except ImportError:
    # Fallback for when common libs are not available
    class ConfigManager:
        @staticmethod
        def get_env(key: str, default: str = None, required: bool = False) -> str:
            value = os.getenv(key, default)
            if required and not value:
                raise ValueError(f"Required environment variable {key} not set")
            return value


class JiraIssueType(str, Enum):
    """Jira issue types for IA-Factory workflow."""

    EPIC = "Epic"
    STORY = "Story"
    TASK = "Task"
    BUG = "Bug"
    SUBTASK = "Sub-task"


class JiraIssuePriority(str, Enum):
    """Jira issue priorities."""

    HIGHEST = "Highest"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    LOWEST = "Lowest"


class JiraIssueStatus(str, Enum):
    """Jira issue statuses."""

    TODO = "To Do"
    IN_PROGRESS = "In Progress"
    DONE = "Done"
    BLOCKED = "Blocked"
    REVIEW = "In Review"


class JiraProjectConfig(BaseModel):
    """Jira project configuration."""

    project_key: str = Field(..., description="Jira project key")
    project_name: str = Field(..., description="Jira project name")
    project_type: str = Field(default="software", description="Jira project type")
    project_template_key: Optional[str] = Field(
        default="com.pyxis.greenhopper.jira:gh-scrum-template",
        description="Jira project template key (e.g., 'com.pyxis.greenhopper.jira:gh-scrum-template' for Scrum)"
    )
    lead_username: str = Field(..., description="Project lead username")
    description: Optional[str] = Field(None, description="Project description")


class JiraEpicConfig(BaseModel):
    """Jira epic configuration."""

    name: str = Field(..., description="Epic name")
    summary: str = Field(..., description="Epic summary")
    description: str = Field(..., description="Epic description")
    priority: JiraIssuePriority = Field(
        default=JiraIssuePriority.MEDIUM, description="Epic priority"
    )
    labels: List[str] = Field(default_factory=list, description="Epic labels")


class JiraStoryConfig(BaseModel):
    """Jira user story configuration."""

    summary: str = Field(..., description="Story summary")
    description: str = Field(..., description="Story description")
    acceptance_criteria: List[str] = Field(
        default_factory=list, description="Acceptance criteria"
    )
    story_points: Optional[int] = Field(None, description="Story points estimate")
    priority: JiraIssuePriority = Field(
        default=JiraIssuePriority.MEDIUM, description="Story priority"
    )
    labels: List[str] = Field(default_factory=list, description="Story labels")
    epic_link: Optional[str] = Field(None, description="Link to parent epic")


class JiraIssue(BaseModel):
    """Jira issue representation."""

    key: str = Field(..., description="Jira issue key")
    id: str = Field(..., description="Jira issue ID")
    summary: str = Field(..., description="Issue summary")
    issue_type: JiraIssueType = Field(..., description="Issue type")
    status: JiraIssueStatus = Field(..., description="Issue status")
    priority: JiraIssuePriority = Field(..., description="Issue priority")
    url: str = Field(..., description="Jira issue URL")
    created: datetime = Field(..., description="Creation timestamp")
    updated: datetime = Field(..., description="Last update timestamp")


class JiraProject(BaseModel):
    """Jira project representation."""

    key: str = Field(..., description="Project key")
    id: str = Field(..., description="Project ID")
    name: str = Field(..., description="Project name")
    url: str = Field(..., description="Project URL")
    lead: str = Field(..., description="Project lead")
    created: datetime = Field(..., description="Creation timestamp")


class JiraIntegrationResult(BaseModel):
    """Result of Jira integration operation."""

    success: bool = Field(..., description="Operation success status")
    message: str = Field(..., description="Operation message")
    data: Dict[str, Any] = Field(default_factory=dict, description="Operation data")
    errors: List[str] = Field(default_factory=list, description="Error messages")
    created_issues: List[JiraIssue] = Field(
        default_factory=list, description="Created Jira issues"
    )
    project: Optional[JiraProject] = Field(None, description="Created/updated project")
    timestamp: datetime = Field(
        default_factory=datetime.now, description="Operation timestamp"
    )


class JiraIntegrationManager:
    """Manages Jira integration for IA-Factory workflow automation.
    
    This manager now delegates all Jira operations to MCP Hub instead of
    making direct API calls. This provides better separation of concerns
    and makes the integration more maintainable.
    """

    def __init__(self, session_manager=None, mcp_client=None):
        """Initialize Jira Integration Manager.

        Args:
            session_manager: Optional SessionManager instance
            mcp_client: MCP client for Atlassian integration (required)
        """
        self.session_manager = session_manager
        
        # MCP Client is now required for all operations
        if mcp_client is None:
            from .mcp_client import get_mcp_client
            self.mcp_client = get_mcp_client()
        else:
            self.mcp_client = mcp_client

        # Jira configuration (for validation and defaults)
        self.jira_url = ConfigManager.get_env("JIRA_URL", "")
        self.default_project_key = ConfigManager.get_env(
            "JIRA_DEFAULT_PROJECT_KEY", "KAN"
        )

        # Feature flags
        self.jira_enabled = (
            ConfigManager.get_env("FEATURE_JIRA", "false").lower() == "true"
        )
        self.auto_create_projects = (
            ConfigManager.get_env("JIRA_AUTO_CREATE_PROJECTS", "true").lower() == "true"
        )
        self.auto_create_epics = (
            ConfigManager.get_env("JIRA_AUTO_CREATE_EPICS", "true").lower() == "true"
        )

        # Validation - just check if Jira URL is configured
        self.is_configured = bool(self.jira_url)

    def _env_bool(self, name: str, default: bool = False) -> bool:
        """Convert environment variable to boolean."""
        val = os.getenv(name)
        if val is None:
            return default
        return val.lower() == "true"

    async def create_project_from_session(
        self, session_id: str, project_config: Optional[JiraProjectConfig] = None
    ) -> JiraIntegrationResult:
        """Create Jira project from session data.

        Args:
            session_id: Session identifier
            project_config: Optional project configuration

        Returns:
            Jira integration result
        """
        if not self.is_configured or not self.jira_enabled:
            return JiraIntegrationResult(
                success=False,
                message="Jira integration not configured or disabled",
                errors=["JIRA_URL, ATLASSIAN_USERNAME, or ATLASSIAN_API_TOKEN not set"],
            )

        try:
            # Get session data
            if self.session_manager:
                session_data = await self.session_manager.get_session(session_id)
                project_name = session_data.project_name
            else:
                project_name = f"IA-Factory Project {session_id[:8]}"

            # Use provided config or create default
            if not project_config:
                project_config = JiraProjectConfig(
                    project_key=self.default_project_key,
                    project_name=project_name,
                    lead_username=self.jira_username,
                    description=f"IA-Factory automated project for session {session_id}",
                )

            # Create project via MCP if available
            if self.mcp_client:
                result = await self._create_project_via_mcp(project_config)
            else:
                result = await self._simulate_project_creation(project_config)

            return result

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"Failed to create project: {str(e)}",
                errors=[str(e)],
            )

    async def _create_project_via_mcp(
        self, config: JiraProjectConfig
    ) -> JiraIntegrationResult:
        """Create project via MCP Atlassian client."""
        try:
            # Note: Project creation typically requires admin permissions
            # For now, we'll focus on issue creation within existing projects
            return JiraIntegrationResult(
                success=True,
                message=f"Project creation simulated for {config.project_key}",
                data={"project_key": config.project_key, "simulated": True},
            )

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"MCP project creation failed: {str(e)}",
                errors=[str(e)],
            )

    async def _simulate_project_creation(
        self, config: JiraProjectConfig
    ) -> JiraIntegrationResult:
        """Simulate project creation for testing."""
        project = JiraProject(
            key=config.project_key,
            id=f"proj_{config.project_key.lower()}",
            name=config.project_name,
            url=f"{self.jira_url}/projects/{config.project_key}",
            lead=config.lead_username,
            created=datetime.now(),
        )

        return JiraIntegrationResult(
            success=True,
            message=f"Project {config.project_key} created successfully (simulated)",
            project=project,
            data={"simulated": True},
        )

    async def create_epic_from_requirements(
        self,
        session_id: str,
        requirements: Dict[str, Any],
        epic_config: Optional[JiraEpicConfig] = None,
    ) -> JiraIntegrationResult:
        """Create Jira epic from requirements data.

        Args:
            session_id: Session identifier
            requirements: Requirements data from Owner phase
            epic_config: Optional epic configuration

        Returns:
            Jira integration result
        """
        if not self.is_configured or not self.jira_enabled:
            return JiraIntegrationResult(
                success=False,
                message="Jira integration not configured or disabled",
            )

        try:
            # Extract epic information from requirements
            if not epic_config:
                project_name = requirements.get(
                    "project_name", f"Session {session_id[:8]}"
                )
                epic_config = JiraEpicConfig(
                    name=f"{project_name} - Development Epic",
                    summary=f"Epic for {project_name} development",
                    description=self._format_epic_description(requirements),
                    priority=JiraIssuePriority.HIGH,
                    labels=["ia-factory", "automated", session_id[:8]],
                )

            # Create epic via MCP or simulation
            if self.mcp_client:
                result = await self._create_epic_via_mcp(epic_config)
            else:
                result = await self._simulate_epic_creation(epic_config)

            return result

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"Failed to create epic: {str(e)}",
                errors=[str(e)],
            )

    def _format_epic_description(self, requirements: Dict[str, Any]) -> str:
        """Format epic description from requirements."""
        description_parts = [
            "h2. Project Overview",
            requirements.get("description", "IA-Factory automated project"),
            "",
            "h2. Key Requirements",
        ]

        # Add requirements if available
        req_list = requirements.get("requirements", [])
        if req_list:
            for i, req in enumerate(req_list[:5], 1):  # Limit to first 5
                description_parts.append(f"* {req}")
        else:
            description_parts.append("* Requirements to be defined")

        description_parts.extend(
            [
                "",
                "h2. Success Criteria",
                "* All user stories completed",
                "* Quality gates passed",
                "* Deployment successful",
                "",
                "_Generated automatically by IA-Factory_",
            ]
        )

        return "\n".join(description_parts)

    async def _create_epic_via_mcp(
        self, config: JiraEpicConfig
    ) -> JiraIntegrationResult:
        """Create epic via MCP Atlassian client."""
        try:
            # Prepare MCP arguments
            arguments = {
                "project_key": self.default_project_key,
                "issue_type": "Epic",
                "summary": config.summary,
                "description": config.description,
                "priority": config.priority.value,
            }

            # Add epic name (custom field)
            if hasattr(config, "name"):
                arguments["epic_name"] = config.name

            # Call MCP Hub create_jira_epic tool (new format)
            result = await self.mcp_client.create_jira_epic(
                project_key=self.default_project_key,
                summary=config.summary,
                description=config.description,
                labels=config.labels,
            )

            # Parse MCP Hub result
            epic = JiraIssue(
                key=result.get("key"),
                id=result.get("id"),
                summary=result.get("summary", config.summary),
                issue_type=JiraIssueType.EPIC,
                status=JiraIssueStatus.TODO,
                priority=config.priority,
                url=result.get("url", f"{self.jira_url}/browse/{result.get('key')}"),
                created=datetime.now(),
                updated=datetime.now(),
            )

            logger.info(f"✅ Epic created via MCP Hub: {epic.key}")

            return JiraIntegrationResult(
                success=True,
                message=f"Epic {epic.key} created successfully via MCP Hub",
                created_issues=[epic],
                data=result,
            )

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"MCP epic creation failed: {str(e)}",
                errors=[str(e)],
            )

    async def _simulate_epic_creation(
        self, config: JiraEpicConfig
    ) -> JiraIntegrationResult:
        """Simulate epic creation for testing."""
        epic = JiraIssue(
            key=f"{self.default_project_key}-EPIC-001",
            id="epic_001",
            summary=config.summary,
            issue_type=JiraIssueType.EPIC,
            status=JiraIssueStatus.TODO,
            priority=config.priority,
            url=f"{self.jira_url}/browse/{self.default_project_key}-EPIC-001",
            created=datetime.now(),
            updated=datetime.now(),
        )

        return JiraIntegrationResult(
            success=True,
            message=f"Epic {epic.key} created successfully (simulated)",
            created_issues=[epic],
            data={"simulated": True},
        )

    async def create_user_stories_from_requirements(
        self,
        session_id: str,
        requirements: Dict[str, Any],
        epic_key: Optional[str] = None,
    ) -> JiraIntegrationResult:
        """Create user stories from requirements data.

        Args:
            session_id: Session identifier
            requirements: Requirements data
            epic_key: Optional epic to link stories to

        Returns:
            Jira integration result
        """
        if not self.is_configured or not self.jira_enabled:
            return JiraIntegrationResult(
                success=False,
                message="Jira integration not configured or disabled",
            )

        try:
            # Extract user stories from requirements
            user_stories = requirements.get("user_stories", [])
            if not user_stories:
                # Generate basic stories from requirements
                user_stories = self._generate_stories_from_requirements(requirements)

            created_stories = []
            errors = []

            # Create each user story
            for i, story_data in enumerate(user_stories):
                try:
                    story_config = self._create_story_config(
                        story_data, i + 1, epic_key
                    )

                    if self.mcp_client:
                        result = await self._create_story_via_mcp(story_config)
                    else:
                        result = await self._simulate_story_creation(story_config)

                    if result.success and result.created_issues:
                        created_stories.extend(result.created_issues)
                    else:
                        errors.extend(result.errors)

                except Exception as e:
                    errors.append(f"Failed to create story {i+1}: {str(e)}")

            return JiraIntegrationResult(
                success=len(created_stories) > 0,
                message=f"Created {len(created_stories)} user stories",
                created_issues=created_stories,
                errors=errors,
                data={
                    "total_stories": len(user_stories),
                    "created": len(created_stories),
                },
            )

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"Failed to create user stories: {str(e)}",
                errors=[str(e)],
            )

    def _generate_stories_from_requirements(
        self, requirements: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate basic user stories from requirements."""
        req_list = requirements.get("requirements", [])
        stories = []

        for i, req in enumerate(req_list[:10], 1):  # Limit to 10 stories
            stories.append(
                {
                    "title": f"User Story {i}",
                    "description": f"As a user, I want {req.lower()} so that I can achieve my goals.",
                    "acceptance_criteria": [
                        f"Given the system is available",
                        f"When I {req.lower()}",
                        f"Then the system should respond appropriately",
                    ],
                }
            )

        # Add default stories if none found
        if not stories:
            stories = [
                {
                    "title": "Basic User Authentication",
                    "description": "As a user, I want to authenticate so that I can access the system securely.",
                    "acceptance_criteria": [
                        "User can login with valid credentials",
                        "Invalid credentials are rejected",
                        "Session is maintained appropriately",
                    ],
                },
                {
                    "title": "Core Functionality",
                    "description": "As a user, I want to use core features so that I can accomplish my tasks.",
                    "acceptance_criteria": [
                        "Core features are accessible",
                        "Features work as expected",
                        "Error handling is appropriate",
                    ],
                },
            ]

        return stories

    def _create_story_config(
        self, story_data: Dict[str, Any], story_num: int, epic_key: Optional[str]
    ) -> JiraStoryConfig:
        """Create story configuration from story data."""
        title = story_data.get("title", f"User Story {story_num}")
        description = story_data.get("description", "Story description to be defined")

        # Format acceptance criteria
        acceptance_criteria = story_data.get("acceptance_criteria", [])
        if acceptance_criteria:
            formatted_description = f"{description}\n\nh3. Acceptance Criteria\n"
            for criterion in acceptance_criteria:
                formatted_description += f"* {criterion}\n"
        else:
            formatted_description = description

        return JiraStoryConfig(
            summary=title,
            description=formatted_description,
            acceptance_criteria=acceptance_criteria,
            priority=JiraIssuePriority.MEDIUM,
            labels=["ia-factory", "user-story"],
            epic_link=epic_key,
        )

    async def _create_story_via_mcp(
        self, config: JiraStoryConfig
    ) -> JiraIntegrationResult:
        """Create user story via MCP Atlassian client."""
        try:
            arguments = {
                "project_key": self.default_project_key,
                "issue_type": "Story",
                "summary": config.summary,
                "description": config.description,
                "priority": config.priority.value,
            }

            # Add epic link if provided
            if config.epic_link:
                arguments["epic_link"] = config.epic_link

            # Call MCP tool
            result = await self.mcp_client.call_tool("jira_create_issue", arguments)

            if result.get("success"):
                issue_data = result.get("issue", {})
                story = JiraIssue(
                    key=issue_data.get("key", "STORY-001"),
                    id=issue_data.get("id", "2001"),
                    summary=config.summary,
                    issue_type=JiraIssueType.STORY,
                    status=JiraIssueStatus.TODO,
                    priority=config.priority,
                    url=issue_data.get("url", f"{self.jira_url}/browse/STORY-001"),
                    created=datetime.now(),
                    updated=datetime.now(),
                )

                return JiraIntegrationResult(
                    success=True,
                    message=f"Story {story.key} created successfully",
                    created_issues=[story],
                    data=result,
                )
            else:
                return JiraIntegrationResult(
                    success=False,
                    message="MCP story creation failed",
                    errors=[result.get("error", "Unknown error")],
                )

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"MCP story creation failed: {str(e)}",
                errors=[str(e)],
            )

    async def _simulate_story_creation(
        self, config: JiraStoryConfig
    ) -> JiraIntegrationResult:
        """Simulate story creation for testing."""
        story_num = hash(config.summary) % 1000
        story = JiraIssue(
            key=f"{self.default_project_key}-{story_num}",
            id=f"story_{story_num}",
            summary=config.summary,
            issue_type=JiraIssueType.STORY,
            status=JiraIssueStatus.TODO,
            priority=config.priority,
            url=f"{self.jira_url}/browse/{self.default_project_key}-{story_num}",
            created=datetime.now(),
            updated=datetime.now(),
        )

        return JiraIntegrationResult(
            success=True,
            message=f"Story {story.key} created successfully (simulated)",
            created_issues=[story],
            data={"simulated": True},
        )

    async def update_progress_from_handoff(
        self, session_id: str, handoff_data: Dict[str, Any]
    ) -> JiraIntegrationResult:
        """Update Jira progress from handoff data.

        Args:
            session_id: Session identifier
            handoff_data: Handoff completion data

        Returns:
            Jira integration result
        """
        if not self.is_configured or not self.jira_enabled:
            return JiraIntegrationResult(
                success=False,
                message="Jira integration not configured or disabled",
            )

        try:
            # Extract progress information
            from_agent = handoff_data.get("from_agent", "unknown")
            to_agent = handoff_data.get("to_agent", "unknown")
            status = handoff_data.get("status", "unknown")

            # Update relevant issues based on handoff
            updates = []
            if status == "completed":
                # Mark phase-related issues as done
                phase_update = await self._update_phase_issues(
                    session_id, from_agent, "Done"
                )
                updates.append(phase_update)

                # Start next phase issues
                next_phase_update = await self._update_phase_issues(
                    session_id, to_agent, "In Progress"
                )
                updates.append(next_phase_update)

            return JiraIntegrationResult(
                success=True,
                message=f"Progress updated for handoff {from_agent} → {to_agent}",
                data={"updates": updates, "handoff_status": status},
            )

        except Exception as e:
            return JiraIntegrationResult(
                success=False,
                message=f"Failed to update progress: {str(e)}",
                errors=[str(e)],
            )

    async def _update_phase_issues(
        self, session_id: str, phase: str, new_status: str
    ) -> Dict[str, Any]:
        """Update issues for a specific phase."""
        # This would search for issues related to the phase and update their status
        # For now, return a simulation
        return {
            "phase": phase,
            "new_status": new_status,
            "updated_issues": [],
            "simulated": True,
        }

    async def get_session_jira_summary(self, session_id: str) -> Dict[str, Any]:
        """Get Jira summary for a session.

        Args:
            session_id: Session identifier

        Returns:
            Jira summary data
        """
        try:
            # This would query Jira for session-related issues
            # For now, return a basic summary
            return {
                "session_id": session_id,
                "jira_enabled": self.jira_enabled,
                "jira_configured": self.is_configured,
                "project_key": self.default_project_key,
                "issues": {
                    "epics": 0,
                    "stories": 0,
                    "tasks": 0,
                    "completed": 0,
                },
                "last_updated": datetime.now().isoformat(),
                "simulated": True,
            }

        except Exception as e:
            return {
                "session_id": session_id,
                "error": str(e),
                "jira_enabled": self.jira_enabled,
                "jira_configured": self.is_configured,
            }

    def get_health_status(self) -> Dict[str, Any]:
        """Get Jira integration health status."""
        return {
            "jira_integration": {
                "enabled": self.jira_enabled,
                "configured": self.is_configured,
                "jira_url": self.jira_url or "Not configured",
                "username": self.jira_username or "Not configured",
                "default_project": self.default_project_key,
                "features": {
                    "auto_create_projects": self.auto_create_projects,
                    "auto_create_epics": self.auto_create_epics,
                },
                "mcp_client": "Available" if self.mcp_client else "Not available",
            }
        }
