"""Request/response schemas for the architect agent."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ConversationMessage(BaseModel):
    role: str
    content: str
    created_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FeedbackItem(BaseModel):
    author: Optional[str] = None
    comment: str
    status: Optional[str] = None
    created_at: Optional[datetime] = None


class DocumentReference(BaseModel):
    title: str
    summary: Optional[str] = None
    uri: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class ProjectContext(BaseModel):
    id: str
    name: Optional[str] = None
    code: Optional[str] = None
    summary: Optional[str] = None
    domain: Optional[str] = None
    constraints: List[str] = Field(default_factory=list)
    goals: List[str] = Field(default_factory=list)
    non_functional_requirements: List[str] = Field(default_factory=list)
    functional_requirements: List[str] = Field(default_factory=list)
    stakeholders: List[str] = Field(default_factory=list)
    tech_preferences: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    repository_overview: Optional[str] = None
    environment_notes: Optional[str] = None
    minio_bucket: Optional[str] = None
    qdrant_collection: Optional[str] = None
    qdrant_vector_name: Optional[str] = None


class AgentExecutionRequest(BaseModel):
    """Entry payload for the architect agent."""

    prompt: str
    context: Dict[str, Any] = Field(default_factory=dict)
    configuration: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    project: Optional[ProjectContext] = None
    history: List[ConversationMessage] = Field(default_factory=list)
    feedback: List[FeedbackItem] = Field(default_factory=list)
    references: List[DocumentReference] = Field(default_factory=list)

    def resolve_project(self) -> Optional[ProjectContext]:
        if self.project:
            return self.project
        project_data = self.context.get("project") if isinstance(self.context, dict) else None
        if isinstance(project_data, dict) and project_data:
            return ProjectContext(**project_data)
        return None


class DocumentArtifact(BaseModel):
    document_id: str
    session_id: str
    version: int
    bucket: str
    object_key: str
    sha256: str
    size_bytes: int
    summary: str
    preview: str
    highlights: List[str] = Field(default_factory=list)
    pending_questions: List[str] = Field(default_factory=list)
    decisions: List[str] = Field(default_factory=list)
    qdrant_point_ids: List[str] = Field(default_factory=list)


class AgentExecutionResponse(BaseModel):
    content: str
    model: str
    fallback_used: bool = False
    session_id: str
    document: DocumentArtifact
    actions: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)

