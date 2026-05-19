"""Schemas for Owner Agent microservice."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AgentExecutionRequest(BaseModel):
    """Payload received from the orchestrator (legacy compatibility)."""

    prompt: str
    context: Dict[str, Any] = Field(default_factory=dict)
    configuration: Dict[str, Any] = Field(default_factory=dict)


class AgentExecutionResponse(BaseModel):
    """Structured summary returned to the orchestrator."""

    summary: List[str]
    model: str
    fallback_used: bool = False


class ConversationRequest(BaseModel):
    """Conversation payload coming from the orchestrator."""

    session_id: str
    message: str
    project_context: Dict[str, Any] | None = None


class ConversationMessage(BaseModel):
    """Single conversational message exchanged with the user."""

    role: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Risk(BaseModel):
    """Risk item captured during backlog discovery."""

    name: str
    description: str = ""
    impact: str | None = None
    likelihood: str | None = None
    mitigation: str | None = None


class ConversationState(BaseModel):
    """Persistent state for a session-level conversation."""

    session_id: str
    step: int = 0

    # Phase tracking: "business_context" or "backlog_creation"
    current_phase: str = "business_context"

    # Business Context fields (Phase 1)
    business_objective: Optional[str] = None
    target_users: Optional[str] = None
    success_metrics: Optional[str] = None

    # Shared fields (both phases)
    overview: Optional[str] = None
    key_requirements: Optional[str] = None
    constraints: Optional[str] = None
    stakeholders: Optional[str] = None
    risks: Optional[List[Any]] = None

    # Backlog fields (Phase 2)
    epics: Optional[List[Dict[str, Any]]] = None

    open_questions: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    conversation: List[ConversationMessage] = Field(default_factory=list)
    completed: bool = False

    # Confirmation flow: waiting for user confirmation before finalizing
    awaiting_confirmation: bool = False
    recap_shown: bool = False
    
    # Diagrama funcional generado durante el recap
    functional_diagram: Optional[str] = None


class TechnicalTask(BaseModel):
    """Technical task within a user story."""

    title: str
    description: str = ""
    type: str = "General"
    estimate_hours: int = Field(ge=1, le=40)


class UserStory(BaseModel):
    """User story within an epic."""

    title: str
    description: str
    acceptance_criteria: List[str] = Field(default_factory=list)
    priority: str = "Media"
    estimate_story_points: Optional[int] = Field(default=None, ge=1, le=13)
    technical_tasks: List[TechnicalTask] = Field(default_factory=list)


class Epic(BaseModel):
    """Epic representing a major feature/functionality."""

    name: str
    description: str
    business_value: str = ""
    user_stories: List[UserStory] = Field(default_factory=list)


class BacklogUpdate(BaseModel):
    """Structured backlog update returned with each conversation turn."""

    should_update: bool = False
    current_phase: str = "business_context"  # "business_context" or "backlog_creation"

    # Business Context fields (Phase 1)
    business_objective: Optional[str] = None
    target_users: Optional[str] = None
    success_metrics: Optional[str] = None

    # Shared fields
    overview: Optional[str] = None
    stakeholders: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    risks: List[Risk] = Field(default_factory=list)

    # Backlog fields (Phase 2)
    epics: List[Epic] = Field(default_factory=list)

    open_questions: List[str] = Field(default_factory=list)
    update_reason: Optional[str] = None


class ConversationResponse(BaseModel):
    """Response sent back to the orchestrator after processing a message."""

    owner_session_id: str
    messages: List[str]
    handoff_ready: bool = False
    deliverables: Dict[str, Any] | None = None
    state: Dict[str, Any] = Field(default_factory=dict)
    next_agent: Optional[str] = None
    backlog_update: Optional[Dict[str, Any]] = None
    functional_diagram: Optional[str] = None  # Código Mermaid del diagrama funcional
