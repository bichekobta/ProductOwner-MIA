"""Session Manager for IA-Factory Project Sessions.

Manages project session lifecycle, state transitions, and context sharing
between agents following the functional specifications (FN-001, FN-002).
"""

from __future__ import annotations

import logging
import os
import re
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
import uuid

import httpx
from pydantic import BaseModel

# Add project root to path for imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../.."))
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

try:
    from .config import settings
except ImportError:
    # Fallback if config module not available
    class Settings:
        MCP_HUB_URL = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
    settings = Settings()


# Session data models
class ProjectSessionData(BaseModel):
    """Project session data structure."""

    session_id: str
    project_id: str  # UUID of the project in storage-service
    project_name: str
    current_phase: str
    status: str
    context: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class SessionManager:
    """Manages project session lifecycle and state transitions."""

    def __init__(self):
        """Initialize session manager with storage service connection."""
        self.logger = logging.getLogger(__name__)
        self.storage_url = self._get_storage_url()
        self.client = httpx.AsyncClient(timeout=30.0)
        self._storage_available = True
        self._memory_sessions: Dict[str, ProjectSessionData] = {}

    def _get_storage_url(self) -> str:
        """Get storage service URL from configuration."""
        try:
            return ConfigManager.get_env("STORAGE_SERVICE_URL", "http://localhost:8206")
        except Exception:
            return os.getenv("STORAGE_SERVICE_URL", "http://localhost:8206")

    def _handle_storage_failure(self, operation: str, error: Exception) -> None:
        """Mark storage as unavailable and log the failure."""
        if self._storage_available:
            self.logger.warning(
                "Storage service unavailable during %s: %s. Falling back to in-memory session store.",
                operation,
                error,
            )
        self._storage_available = False

    @staticmethod
    def _now() -> datetime:
        return datetime.utcnow()

    def _create_in_memory_session(
        self, session_id: str, project_name: str, initial_context: Optional[Dict[str, Any]], project_id: Optional[str] = None
    ) -> ProjectSessionData:
        context = initial_context.copy() if initial_context else {}
        timestamp = self._now()
        # Use session_id as project_id if not provided (in-memory fallback)
        effective_project_id = project_id or session_id
        session = ProjectSessionData(
            session_id=session_id,
            project_id=effective_project_id,
            project_name=project_name,
            current_phase="owner",
            status="active",
            context=context,
            created_at=timestamp,
            updated_at=timestamp,
        )
        self._memory_sessions[session_id] = session
        return session

    def _update_in_memory_session(
        self,
        session: ProjectSessionData,
        current_phase: Optional[str],
        status: Optional[str],
        context_update: Optional[Dict[str, Any]],
    ) -> ProjectSessionData:
        updated = session.model_dump()
        if current_phase:
            updated["current_phase"] = current_phase
        if status:
            updated["status"] = status
        if context_update is not None:
            updated_context = updated.get("context", {}).copy()
            updated_context.update(context_update)
            updated["context"] = updated_context
        updated["updated_at"] = self._now()
        new_session = ProjectSessionData(**updated)
        self._memory_sessions[new_session.session_id] = new_session
        return new_session

    def _get_in_memory_session(self, session_id: str) -> ProjectSessionData:
        session = self._memory_sessions.get(session_id)
        if not session:
            raise Exception(f"Session {session_id} not found")
        return session

    def _generate_shared_guid_key(self, project_name: str) -> tuple[str, str]:
        """
        Generate shared GUID-based keys for both Jira project_key and Confluence space_key.
        
        Both keys use the SAME value to ensure they match exactly.
        Since Jira requires project_key to start with a letter (A-Z), if the GUID
        starts with a number, we replace it with a letter for BOTH keys.
        
        Args:
            project_name: Project name (not used for key generation, kept for compatibility)
            
        Returns:
            Tuple of (space_key, project_key) - both are IDENTICAL
        """
        # Generate a single UUID4 (random UUID) - shared for both keys
        guid = str(uuid.uuid4())
        
        # Remove hyphens and convert to uppercase
        guid_clean = guid.replace("-", "").upper()
        
        # Take first 10 characters (both Jira and Confluence have 10-char limit)
        base_key = guid_clean[:10]
        
        # Both keys must be identical
        # Jira requires project_key to start with a letter (A-Z)
        # So if base_key starts with a number, replace it with a letter for BOTH
        shared_key = base_key
        if shared_key[0].isdigit():
            digit_to_letter = {
                '0': 'A', '1': 'B', '2': 'C', '3': 'D', '4': 'E',
                '5': 'F', '6': 'G', '7': 'H', '8': 'I', '9': 'J'
            }
            first_char = digit_to_letter.get(shared_key[0], 'A')
            shared_key = first_char + shared_key[1:]
            self.logger.info(
                f"🔧 Fixed key to start with letter for both Jira and Confluence | "
                f"original_first_char='{base_key[0]}' | fixed='{first_char}'"
            )
        
        # Both keys are identical
        space_key = shared_key
        project_key = shared_key
        
        self.logger.info(
            f"🔑 Generated identical keys from GUID | name='{project_name}' | "
            f"space_key='{space_key}' | project_key='{project_key}' | full_guid='{guid}'"
        )
        
        return space_key, project_key

    def _generate_space_key_from_name(self, project_name: str) -> str:
        """
        Generate Confluence space key using a shared GUID.
        
        This function now delegates to _generate_shared_guid_key to ensure
        space_key and project_key are based on the same GUID.
        
        Args:
            project_name: Project name (not used for key generation, kept for compatibility)
            
        Returns:
            Space key (uppercase alphanumeric, max 10 chars, GUID-based)
        """
        space_key, _ = self._generate_shared_guid_key(project_name)
        return space_key

    def _generate_project_key_from_name(self, project_name: str) -> str:
        """
        Generate Jira project key using a shared GUID.
        
        This function now delegates to _generate_shared_guid_key to ensure
        space_key and project_key are based on the same GUID.
        
        ⚠️ IMPORTANT: Jira requires project keys to start with a letter (A-Z).
        This function ensures the first character is always a letter.
        
        Args:
            project_name: Project name (not used for key generation, kept for compatibility)
            
        Returns:
            Project key (uppercase alphanumeric, max 10 chars, GUID-based, starts with letter)
        """
        _, project_key = self._generate_shared_guid_key(project_name)
        return project_key

    def _enrich_context_with_atlassian(
        self, context: Optional[Dict[str, Any]], project_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Enrich session context with Atlassian configuration.
        
        Generates space_key automatically from project name if not provided.
        Does NOT read space_key from vault - it's generated locally.
        """
        enriched_context = context.copy() if context else {}
        
        # Add Atlassian configuration if not already present
        if "atlassian" not in enriched_context:
            # Generate both space_key and project_key from the same GUID if project_name is available
            # This ensures they match (only difference: project_key must start with a letter)
            space_key = ""
            project_key = ""
            if project_name:
                space_key, project_key = self._generate_shared_guid_key(project_name)
            
            # Fallback to env vars only if not generated
            if not space_key:
                space_key = os.getenv("CONFLUENCE_SPACE_KEY", "")
            if not project_key:
                project_key = os.getenv("JIRA_PROJECT_KEY", "")
            
            atlassian_config = {
                "space_key": space_key,
                "project_key": project_key,
                "bitbucket_workspace": os.getenv("BITBUCKET_WORKSPACE", ""),
                "repo_slug": os.getenv("BITBUCKET_REPO_SLUG", ""),
                "base_branch": "main",
                "auto_create_pr": False,
            }
            
            # Only add non-empty values
            enriched_context["atlassian"] = {
                k: v for k, v in atlassian_config.items() if v
            }
            
            if enriched_context["atlassian"]:
                self.logger.info(
                    "✅ Added Atlassian config to session context | space_key=%s | project_key=%s",
                    atlassian_config.get("space_key", "N/A"),
                    atlassian_config.get("project_key", "N/A")
                )
        
        return enriched_context

    async def _initialize_project_folders(self, project_id: str) -> None:
        """Ensure the MinIO folder structure exists for the project via storage-service."""
        if not project_id or not self._storage_available:
            return

        try:
            response = await self.client.post(
                f"{self.storage_url}/v1/projects/{project_id}/folders/init"
            )
            response.raise_for_status()
            self.logger.info(
                "✅ Ensured project folders exist in MinIO | project_id=%s", project_id
            )
        except httpx.HTTPStatusError as exc:
            self.logger.warning(
                "Failed to ensure project folders | project_id=%s | status=%s | detail=%s",
                project_id,
                exc.response.status_code,
                exc.response.text,
            )
        except Exception as exc:
            self.logger.warning(
                "Unexpected error ensuring project folders | project_id=%s | error=%s",
                project_id,
                exc,
            )

    async def create_session(
        self,
        project_name: str,
        initial_context: Optional[Dict[str, Any]] = None
    ) -> ProjectSessionData:
        """Create a new project session (FN-001)."""
        # Enrich context with Atlassian configuration (generates space_key from project_name)
        enriched_context = self._enrich_context_with_atlassian(initial_context, project_name)
        
        # Generate space_key (but DO NOT create space here)
        # The space will be created by Owner Agent when it completes its work
        atlassian_config = enriched_context.get("atlassian", {})
        space_key = atlassian_config.get("space_key")
        
        if space_key:
            self.logger.info(
                f"ℹ️  Confluence space key generated | key={space_key} | "
                f"Space will be created by Owner Agent when completing"
            )
        
        # Generate session ID (siempre único, no usar project_id como session_id)
        session_id = str(uuid4())

        if not self._storage_available:
            return self._create_in_memory_session(session_id, project_name, enriched_context)

        # Initialize project_id to preserve it in case of errors
        project_id = None
        try:
            # Step 1: Create or get project in Storage
            # Si ya existe project_id en el contexto, usar ese proyecto
            if enriched_context and enriched_context.get("project_id"):
                project_id = str(enriched_context["project_id"])
                # Verificar que el proyecto existe
                try:
                    project_response = await self.client.get(
                        f"{self.storage_url}/v1/projects/{project_id}"
                    )
                    project_response.raise_for_status()
                    storage_project = project_response.json()
                    self.logger.info(f"Using existing project: {project_id}")
                except Exception:
                    # Si el proyecto no existe, crear uno nuevo
                    self.logger.warning(f"Project {project_id} not found, creating new project")
                    project_id = None
            
            # Si no hay project_id válido, NO crear un nuevo proyecto automáticamente
            # Esto evita la creación accidental de proyectos cuando no hay project_id en el contexto
            if not project_id:
                error_msg = (
                    f"No se puede crear una sesión sin un project_id válido. "
                    f"El proyecto '{project_name}' no existe o no se proporcionó un project_id en el contexto."
                )
                self.logger.error(error_msg)
                raise ValueError(error_msg)

            # Ensure folder structure exists for MinIO artifacts at first interaction
            await self._initialize_project_folders(project_id)

            # Step 2: Create session in Storage
            session_data = {
                "session_id": session_id,
                "project_id": project_id,
                "project_name": project_name,
                "current_phase": "owner",
                "status": "active",
                "context": enriched_context or {},
            }

            session_response = await self.client.post(
                f"{self.storage_url}/v1/project-sessions",
                json=session_data,
            )
            session_response.raise_for_status()
            storage_session = session_response.json()

            return ProjectSessionData(
                session_id=storage_session["session_id"],
                project_id=project_id,  # Include project_id from storage
                project_name=storage_session["project_name"],
                current_phase=storage_session["current_phase"],
                status=storage_session["status"],
                context=storage_session.get("context", {}),
                created_at=datetime.fromisoformat(storage_session["created_at"]),
                updated_at=datetime.fromisoformat(storage_session["updated_at"]),
            )

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 409:
                # Project exists, get it
                try:
                    projects_response = await self.client.get(f"{self.storage_url}/v1/projects")
                    projects_response.raise_for_status()
                    projects = projects_response.json()
                    storage_project = next((p for p in projects if p["name"] == project_name), None)
                    if not storage_project:
                        raise Exception(f"Project '{project_name}' conflict but not found")
                    session_data = {
                        "session_id": session_id,
                        "project_id": storage_project["id"],
                        "project_name": project_name,
                        "current_phase": "owner",
                        "status": "active",
                        "context": enriched_context or {},
                    }
                    session_response = await self.client.post(
                        f"{self.storage_url}/v1/project-sessions",
                        json=session_data,
                    )
                    session_response.raise_for_status()
                    storage_session = session_response.json()

                    await self._initialize_project_folders(storage_project["id"])

                    return ProjectSessionData(
                        session_id=storage_session["session_id"],
                        project_id=storage_project["id"],  # Include project_id from storage
                        project_name=storage_session["project_name"],
                        current_phase=storage_session["current_phase"],
                        status=storage_session["status"],
                        context=storage_session.get("context", {}),
                        created_at=datetime.fromisoformat(storage_session["created_at"]),
                        updated_at=datetime.fromisoformat(storage_session["updated_at"]),
                    )
                except (httpx.RequestError, httpx.HTTPStatusError) as conflict_error:
                    self._handle_storage_failure("create_session_conflict", conflict_error)
                    # Try to get project_id from context if available
                    fallback_project_id = enriched_context.get("project_id") if enriched_context else None
                    return self._create_in_memory_session(session_id, project_name, enriched_context, fallback_project_id)
            # If we got here, we may have created a project but failed to create session
            # Try to preserve project_id if it was created
            fallback_project_id = project_id if project_id else (enriched_context.get("project_id") if enriched_context else None)
            self._handle_storage_failure("create_session", e)
            return self._create_in_memory_session(session_id, project_name, enriched_context, fallback_project_id)
        except httpx.RequestError as e:
            # Try to get project_id from context if available
            fallback_project_id = enriched_context.get("project_id") if enriched_context else None
            self._handle_storage_failure("create_session", e)
            return self._create_in_memory_session(session_id, project_name, enriched_context, fallback_project_id)

    async def get_session(self, session_id: str) -> ProjectSessionData:
        """Get existing project session (FN-002)."""
        if not self._storage_available:
            return self._get_in_memory_session(session_id)

        try:
            # Try to get from project_sessions table first
            sessions_response = await self.client.get(
                f"{self.storage_url}/v1/project-sessions"
            )
            sessions_response.raise_for_status()
            sessions = sessions_response.json()
            
            # Find session by session_id
            storage_session = next((s for s in sessions if s["session_id"] == session_id), None)
            
            if storage_session:
                # Found in project_sessions table
                session = ProjectSessionData(
                    session_id=storage_session["session_id"],
                    project_id=storage_session["project_id"],  # Include project_id from storage
                    project_name=storage_session["project_name"],
                    current_phase=storage_session["current_phase"],
                    status=storage_session["status"],
                    context=storage_session.get("context", {}),
                    created_at=datetime.fromisoformat(storage_session["created_at"]),
                    updated_at=datetime.fromisoformat(storage_session["updated_at"])
                )
                return session
            
            # Fallback: try projects table (legacy compatibility)
            try:
                project_response = await self.client.get(
                    f"{self.storage_url}/v1/projects/{session_id}"
                )
                project_response.raise_for_status()
                project = project_response.json()
                
                session = ProjectSessionData(
                    session_id=project["id"],
                    project_id=project["id"],  # Use project id as both session_id and project_id for legacy
                    project_name=project["name"],
                    current_phase="owner",
                    status="active",
                    context={},
                    created_at=datetime.fromisoformat(project["created_at"]),
                    updated_at=datetime.now()
                )
                return session
            except httpx.HTTPStatusError as project_error:
                if project_error.response.status_code == 404:
                    # Project not found either, check in-memory fallback
                    if session_id in self._memory_sessions:
                        return self._memory_sessions[session_id]
                    # Session not found in storage or memory
                    raise Exception(f"Session {session_id} not found")
                # Other error from project lookup, re-raise
                raise

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                # Check in-memory fallback before raising
                if session_id in self._memory_sessions:
                    return self._memory_sessions[session_id]
                raise Exception(f"Session {session_id} not found")
            self._handle_storage_failure("get_session", e)
            if session_id in self._memory_sessions:
                return self._memory_sessions[session_id]
            raise Exception(f"Storage service error: {e.response.status_code} - {e.response.text}")
        except httpx.RequestError as e:
            self._handle_storage_failure("get_session", e)
            return self._get_in_memory_session(session_id)

    async def update_session(
        self,
        session_id: str,
        current_phase: Optional[str] = None,
        status: Optional[str] = None,
        context_update: Optional[Dict[str, Any]] = None
    ) -> ProjectSessionData:
        """Update project session state.
        
        Storage Service doesn't support PUT/PATCH on projects.
        We maintain session state in-memory and only sync critical data.
        Context is stored via interactions endpoint.
        """
        try:
            # Get current session
            session = await self.get_session(session_id)
            
            # Prepare update payload
            update_data = {}
            
            if current_phase:
                update_data["current_phase"] = current_phase
            if status:
                update_data["status"] = status
            if context_update:
                merged_context = {**session.context, **context_update}
                update_data["context"] = merged_context

            if not self._storage_available:
                # Update in-memory session directly
                return self._update_in_memory_session(
                    session,
                    current_phase=current_phase,
                    status=status,
                    context_update=context_update,
                )

            # Update in Storage
            if update_data:
                update_response = await self.client.put(
                    f"{self.storage_url}/v1/project-sessions/{session_id}",
                    json=update_data
                )
                update_response.raise_for_status()
                updated_session = update_response.json()
                
                return ProjectSessionData(
                    session_id=updated_session["session_id"],
                    project_id=updated_session.get("project_id", session.project_id),  # Preserve project_id
                    project_name=updated_session["project_name"],
                    current_phase=updated_session["current_phase"],
                    status=updated_session["status"],
                    context=updated_session.get("context", {}),
                    created_at=datetime.fromisoformat(updated_session["created_at"]),
                    updated_at=datetime.fromisoformat(updated_session["updated_at"])
                )
            
            return session

        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            self._handle_storage_failure("update_session", e)
            return self._update_in_memory_session(
                session,
                current_phase=current_phase,
                status=status,
                context_update=context_update,
            )
        except Exception as e:
            raise Exception(f"Failed to update session: {str(e)}")

    async def transition_phase(
        self,
        session_id: str,
        from_phase: str,
        to_phase: str,
        deliverables: Dict[str, Any]
    ) -> ProjectSessionData:
        """Transition session between phases with validation."""
        try:
            # Get current session
            session = await self.get_session(session_id)

            # Validate current phase
            if session.current_phase != from_phase:
                raise Exception(
                    f"Invalid phase transition: session is in {session.current_phase}, "
                    f"expected {from_phase}"
                )

            # Update context with deliverables
            updated_context = session.context.copy()
            updated_context[f"{from_phase}_deliverables"] = deliverables
            updated_context[f"{from_phase}_completed_at"] = datetime.now().isoformat()

            # Update session with new phase and context
            return await self.update_session(
                session_id=session_id,
                current_phase=to_phase,
                context_update=updated_context
            )

        except Exception as e:
            raise Exception(f"Phase transition failed: {str(e)}")

    async def get_context(self, session_id: str) -> Dict[str, Any]:
        """Get session context for agent processing."""
        try:
            session = await self.get_session(session_id)
            return session.context
        except Exception as e:
            raise Exception(f"Failed to get context: {str(e)}")

    async def update_context(
        self,
        session_id: str,
        context_update: Dict[str, Any],
        merge: bool = True
    ) -> ProjectSessionData:
        """Update session context."""
        try:
            if merge:
                # Get current context and merge
                session = await self.get_session(session_id)
                merged_context = session.context.copy()
                merged_context.update(context_update)
                context_update = merged_context

            return await self.update_session(
                session_id=session_id,
                context_update=context_update
            )

        except Exception as e:
            raise Exception(f"Failed to update context: {str(e)}")

    async def list_active_sessions(self) -> List[ProjectSessionData]:
        """List all active project sessions."""
        if not self._storage_available:
            return [
                session
                for session in self._memory_sessions.values()
                if session.status == "active"
            ]

        try:
            response = await self.client.get(
                f"{self.storage_url}/v1/project-sessions",
                params={"status": "active"}
            )
            response.raise_for_status()

            sessions_data = response.json()
            return [ProjectSessionData(**session) for session in sessions_data]

        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            self._handle_storage_failure("list_active_sessions", e)
            return [
                session
                for session in self._memory_sessions.values()
                if session.status == "active"
            ]

    async def complete_session(self, session_id: str) -> ProjectSessionData:
        """Mark session as completed."""
        return await self.update_session(
            session_id=session_id,
            status="completed"
        )

    async def fail_session(self, session_id: str, error_info: Dict[str, Any]) -> ProjectSessionData:
        """Mark session as failed with error information."""
        # Add error info to context
        session = await self.get_session(session_id)
        updated_context = session.context.copy()
        updated_context["error_info"] = error_info
        updated_context["failed_at"] = datetime.now().isoformat()

        return await self.update_session(
            session_id=session_id,
            status="failed",
            context_update=updated_context
        )

    async def delete_session(self, session_id: str) -> None:
        """Delete session permanently from database."""
        if not self._storage_available:
            # Delete from in-memory store
            if session_id in self._memory_sessions:
                del self._memory_sessions[session_id]
            return

        try:
            response = await self.client.delete(
                f"{self.storage_url}/v1/project-sessions/{session_id}"
            )
            response.raise_for_status()

            # Also remove from memory cache if exists
            if session_id in self._memory_sessions:
                del self._memory_sessions[session_id]

        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            self._handle_storage_failure("delete_session", e)
            # Still try to delete from memory as fallback
            if session_id in self._memory_sessions:
                del self._memory_sessions[session_id]

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
