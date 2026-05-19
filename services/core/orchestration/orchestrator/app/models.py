"""Pydantic models for the consolidated orchestrator."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TaskRequest(BaseModel):
    """Task request from API layer."""

    task_type: str = Field(..., description="Type of task: owner, architect, developer")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Task payload")
    correlation_id: Optional[str] = Field(None, description="Request correlation ID")
    session_id: Optional[str] = Field(None, description="Project session ID")


class ProjectSessionCreateRequest(BaseModel):
    """Request to create a new project session."""

    project_name: str = Field(..., description="Name of the project")
    initial_context: Optional[Dict[str, Any]] = Field(None, description="Initial context data")


class ProjectSessionUpdateRequest(BaseModel):
    """Request to update a project session."""

    current_phase: Optional[str] = Field(None, description="Current phase of the project (owner, architect, developer)")
    status: Optional[str] = Field(None, description="Session status (active, completed, failed)")
    context: Optional[Dict[str, Any]] = Field(None, description="Context data to merge")


class AgentHandoffRequest(BaseModel):
    """Request to execute agent handoff."""

    session_id: str = Field(..., description="Project session ID")
    from_agent: str = Field(..., description="Source agent phase")
    to_agent: str = Field(..., description="Target agent phase")
    deliverables: List[Dict[str, Any]] = Field(..., description="Completed deliverables")
    completion_notes: Optional[str] = Field(None, description="Notes about phase completion")


class HandoffValidationRequest(BaseModel):
    """Request to validate handoff prerequisites."""

    session_id: str = Field(..., description="Project session ID")
    from_agent: str = Field(..., description="Source agent phase")
    to_agent: str = Field(..., description="Target agent phase")


class TaskResponse(BaseModel):
    """Task response to API layer."""

    status: str = Field(
        ..., description="Task status: accepted, rejected, completed, failed"
    )
    agent: str = Field(..., description="Agent that processed the task")
    detail: str = Field(..., description="Task processing details")
    result: Optional[Dict[str, Any]] = Field(None, description="Task results")
    error: Optional[str] = Field(None, description="Error message if failed")
    correlation_id: Optional[str] = Field(None, description="Request correlation ID")


class MCPToolRequest(BaseModel):
    """Request for MCP tool execution."""

    tool_name: str = Field(..., description="Name of the MCP tool")
    arguments: Dict[str, Any] = Field(
        default_factory=dict, description="Tool arguments"
    )
    agent_id: str = Field(..., description="Agent requesting the tool")


class MCPToolResponse(BaseModel):
    """Response from MCP tool execution."""

    success: bool = Field(..., description="Whether execution was successful")
    result: Dict[str, Any] = Field(
        default_factory=dict, description="Tool execution result"
    )
    error: str = Field("", description="Error message if failed")


class LLMRequest(BaseModel):
    """Request for LLM completion."""

    messages: List[Dict[str, str]] = Field(..., description="List of messages for LLM")
    model: Optional[str] = Field(None, description="Model name (optional)")
    temperature: Optional[float] = Field(None, description="Sampling temperature")
    max_tokens: Optional[int] = Field(None, description="Maximum tokens to generate")
    provider: Optional[str] = Field(
        None, description="LLM provider (groq, deepseek, gemini)"
    )
    agent_type: Optional[str] = Field(
        None, description="Agent type for context formatting"
    )


class LLMResponse(BaseModel):
    """Response from LLM completion."""

    success: bool = Field(..., description="Whether completion was successful")
    content: str = Field("", description="Generated content")
    model: Optional[str] = Field(None, description="Model used for completion")
    provider: Optional[str] = Field(None, description="Provider used for completion")
    usage: Optional[Dict[str, Any]] = Field(None, description="Token usage information")
    error: str = Field("", description="Error message if failed")


class AgentConfig(BaseModel):
    """Configuration for an agent."""

    model: str = Field(..., description="Primary model to use")
    fallback: List[str] = Field(default_factory=list, description="Fallback models")
    temperature: float = Field(0.0, description="Model temperature")
    max_tokens: int = Field(1000, description="Maximum tokens")


class ContextData(BaseModel):
    """Context data for task processing."""

    task_id: str = Field(..., description="Task ID")
    interactions: Dict[str, Any] = Field(
        default_factory=dict, description="Interaction history"
    )
    vector_snippets: List[Dict[str, Any]] = Field(
        default_factory=list, description="Vector search results"
    )
    structured_records: List[Dict[str, Any]] = Field(
        default_factory=list, description="Structured data records"
    )


class HealthStatus(BaseModel):
    """Health status response."""

    status: str = Field(..., description="Overall status: healthy, degraded, unhealthy")
    timestamp: str = Field(..., description="Health check timestamp")
    service: str = Field(..., description="Service name")
    components: Dict[str, Any] = Field(
        default_factory=dict, description="Component health status"
    )


class ConfigurationStatus(BaseModel):
    """Configuration manager status."""

    status: str = Field(..., description="Configuration status")
    config_file: str = Field(..., description="Configuration file path")
    config_exists: bool = Field(..., description="Whether config file exists")
    agents_configured: List[str] = Field(
        default_factory=list, description="Configured agents"
    )
    available_files: List[str] = Field(
        default_factory=list, description="Available config files"
    )
    using_fallback: bool = Field(
        False, description="Whether using fallback configuration"
    )


class AgentHealthStatus(BaseModel):
    """Agent health status."""

    agent: str = Field(..., description="Agent name")
    status: str = Field(..., description="Agent status")
    agent_url: str = Field(..., description="Agent URL")
    response: Optional[Dict[str, Any]] = Field(
        None, description="Health response from agent"
    )
    error: Optional[str] = Field(None, description="Error message if unhealthy")


class OrchestratorHealthResponse(BaseModel):
    """Comprehensive orchestrator health response."""

    status: str = Field(..., description="Overall orchestrator status")
    timestamp: str = Field(..., description="Health check timestamp")
    service: str = Field(..., description="Service name")
    configuration: ConfigurationStatus = Field(
        ..., description="Configuration manager status"
    )
    context_aggregator: Dict[str, Any] = Field(
        ..., description="Context aggregator status"
    )
    agents: Dict[str, AgentHealthStatus] = Field(..., description="Agent health status")
    llm_gateway: Dict[str, Any] = Field(..., description="LLM Gateway health status")
    services: Dict[str, str] = Field(..., description="External service URLs")