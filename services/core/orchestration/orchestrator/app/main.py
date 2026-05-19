"""Consolidated Orchestrator - Central coordination service with integrated configuration and context management."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy

    debug_port = int(os.getenv("DEBUGPY_PORT", "5678"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [ORCHESTRATOR] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

# Add project root to path for imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Import shared libraries to eliminate code duplication
try:
    from libs.common.config import ConfigManager
    from libs.common.fastapi_base import BaseService, handle_service_error
except ImportError:
    # Fallback for tests - create minimal implementations
    import logging

    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware

    class BaseService:
        def __init__(
            self, title: str, description: str, service_name: str, cors_origins=None
        ):
            self.logger = logging.getLogger(__name__)
            self.service_name = service_name
            self.app = FastAPI(title=title, version="v1", description=description)
            self.app.add_middleware(
                CORSMiddleware,
                allow_origins=cors_origins or ["*"],
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )

    def handle_service_error(e: Exception, operation: str, logger=None):
        if logger:
            logger.error(f"❌ {operation} failed: {str(e)}")
        return HTTPException(status_code=500, detail=f"{operation} failed: {str(e)}")

    class ConfigManager:
        @staticmethod
        def get_env(name: str, default=None, required=False):
            value = os.getenv(name, default)
            if required and not value:
                raise RuntimeError(
                    f"Required environment variable '{name}' is not set."
                )
            return value

        @staticmethod
        def get_cors_origins():
            origins_str = os.getenv("CORS_ORIGINS", "*")
            if origins_str == "*":
                return ["*"]
            return [origin.strip() for origin in origins_str.split(",")]


import logging

# Initialize FastAPI app manually to control endpoint order
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_client import Counter, Histogram, generate_latest

# Import refactored modules (Step 1.2, 1.3)
from .config import settings
from .endpoints import (
    config_router,
    health_router,
    mcp_router,
    messages_router,
    sessions_router,
    startup_event,
    stream_router,
    tasks_router,
    user_sessions_router,
)
from .handoff_manager import (
    AgentPhase,
    Deliverable,
    DeliverableType,
    HandoffRequest,
    HandoffResult,
)
from .jira_integration import (
    JiraEpicConfig,
    JiraIntegrationResult,
    JiraProjectConfig,
)
from .models import (
    AgentHandoffRequest,
    HandoffValidationRequest,
    LLMRequest,
    LLMResponse,
)
from .monitoring_dashboard import (
    ProgressTracker,
    SystemDashboard,
)
from .quality_gates import (
    PhaseQualityReport,
    QualityValidation,
)

# Setup logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


# Configure logging to reduce noise from HTTP libraries and access logs
def configure_logging_levels():
    """
    Silencia logs ruidosos de librerías HTTP y access logs.

    Esto elimina el ruido de:
    - httpcore.connection (DEBUG) - conexiones TCP
    - httpcore.http11 (DEBUG) - protocolo HTTP/1.1
    - httpx (DEBUG/INFO) - requests HTTP y SSL context
    - uvicorn.access - access logs de /healthz y /metrics
    """
    # Silenciar httpcore completamente (solo WARNING y ERROR)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpcore.connection").setLevel(logging.WARNING)
    logging.getLogger("httpcore.http11").setLevel(logging.WARNING)

    # Silenciar httpx (solo WARNING y ERROR)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # Silenciar access logs de Uvicorn (health checks y metrics generan mucho ruido)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


# Aplicar configuración de logging
configure_logging_levels()

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="IA-Factory Orchestrator",
    version="v1",
    description="Consolidated orchestrator with configuration management, context aggregation, and agent coordination",
)

# Setup CORS
cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

logger.info("🚀 Starting orchestrator...")

# Prometheus metrics
orchestrator_tasks_total = Counter(
    "orchestrator_tasks_total", "Total orchestration tasks", ["task_type", "status"]
)

orchestrator_task_duration = Histogram(
    "orchestrator_task_duration_seconds", "Task duration", ["task_type"]
)


# Metrics endpoint
@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type="text/plain")


# Include routers from refactored endpoints (Step 1.3, 2.2, 2.3, 2.4)
app.include_router(health_router)
app.include_router(tasks_router)
app.include_router(mcp_router)  # Step 2.2: MCP endpoints
app.include_router(config_router)  # Step 2.3: Config endpoints
app.include_router(sessions_router)  # Step 2.4: Sessions endpoints (project sessions)
app.include_router(
    user_sessions_router
)  # Phase 6: User sessions (Redis-based auth sessions)
app.include_router(messages_router)  # Frontend message processing
app.include_router(stream_router)  # SSE streaming endpoints


# Connect startup event from endpoints module (Step 1.3)
@app.on_event("startup")
async def startup():
    """Initialize orchestrator - delegates to endpoints.startup_event."""
    await startup_event()


# MCP endpoints moved to endpoints/mcp.py (Step 2.2)
# Configuration endpoints moved to endpoints/config.py (Step 2.3)
# Session endpoints moved to endpoints/sessions.py (Step 2.4)


# Agent Handoff Management endpoints
@app.post("/v1/handoffs/validate", response_model=Dict[str, Any])
async def validate_handoff_prerequisites(request: HandoffValidationRequest):
    """Validate prerequisites for agent handoff."""
    try:
        logger.info(
            f"Validating handoff prerequisites: {request.from_agent} → {request.to_agent}"
        )

        # Get session data
        session_data = await session_manager.get_session(request.session_id)

        # Validate handoff prerequisites
        validation = handoff_manager.validate_handoff_prerequisites(
            AgentPhase(request.from_agent),
            AgentPhase(request.to_agent),
            session_data.context,
        )

        return {
            "session_id": request.session_id,
            "from_agent": request.from_agent,
            "to_agent": request.to_agent,
            "validation": validation.model_dump(),
        }

    except Exception as e:
        logger.error(f"Failed to validate handoff prerequisites: {str(e)}")
        raise handle_service_error(e, "Validate handoff prerequisites", logger)


@app.post("/v1/handoffs/execute", response_model=HandoffResult)
async def execute_agent_handoff(request: AgentHandoffRequest) -> HandoffResult:
    """Execute structured handoff between agents."""
    try:
        logger.info(f"Executing handoff: {request.from_agent} → {request.to_agent}")

        # Convert request to internal handoff request
        deliverables = []
        for deliverable_data in request.deliverables:
            try:
                deliverable = Deliverable(
                    type=DeliverableType(deliverable_data["type"]),
                    content=deliverable_data.get("content", {}),
                    status=deliverable_data.get("status", "completed"),
                    validation_notes=deliverable_data.get("validation_notes"),
                )
                deliverables.append(deliverable)
            except ValueError:
                logger.warning(
                    f"Invalid deliverable type: {deliverable_data.get('type', 'unknown')}"
                )
                continue

        handoff_request = HandoffRequest(
            session_id=request.session_id,
            from_agent=AgentPhase(request.from_agent),
            to_agent=AgentPhase(request.to_agent),
            deliverables=deliverables,
            completion_notes=request.completion_notes,
        )

        # Execute handoff
        result = await handoff_manager.execute_handoff(handoff_request)

        logger.info(
            f"✅ Handoff executed: {result.handoff_id} - Status: {result.status}"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to execute handoff: {str(e)}")
        raise handle_service_error(e, "Execute agent handoff", logger)


@app.get("/v1/handoffs/phases/{phase}/info")
async def get_phase_info(phase: str):
    """Get information about a specific agent phase."""
    try:
        phase_enum = AgentPhase(phase)
        phase_info = handoff_manager.get_phase_info(phase_enum)
        return phase_info
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid phase: {phase}")
    except Exception as e:
        logger.error(f"Failed to get phase info: {str(e)}")
        raise handle_service_error(e, f"Get phase info for {phase}", logger)


@app.get("/v1/handoffs/deliverables/types")
async def get_deliverable_types():
    """Get all available deliverable types organized by phase."""
    try:
        return {
            "owner": [
                item.value
                for item in [
                    DeliverableType.REQUIREMENTS_DOC,
                    DeliverableType.USER_STORIES,
                    DeliverableType.ACCEPTANCE_CRITERIA,
                    DeliverableType.STAKEHOLDER_APPROVAL,
                ]
            ],
            "architect": [
                item.value
                for item in [
                    DeliverableType.TECHNICAL_SPEC,
                    DeliverableType.ARCHITECTURE_DIAGRAM,
                    DeliverableType.DATABASE_SCHEMA,
                    DeliverableType.API_DESIGN,
                    DeliverableType.TECHNOLOGY_STACK,
                ]
            ],
            "developer": [
                item.value
                for item in [
                    DeliverableType.WORKING_CODE,
                    DeliverableType.UNIT_TESTS,
                    DeliverableType.DOCUMENTATION,
                    DeliverableType.DEPLOYMENT_CONFIG,
                    DeliverableType.INTEGRATION_TESTS,
                ]
            ],
        }
    except Exception as e:
        logger.error(f"Failed to get deliverable types: {str(e)}")
        raise handle_service_error(e, "Get deliverable types", logger)


# Quality Gates Management endpoints
@app.post("/v1/quality-gates/validate-phase", response_model=PhaseQualityReport)
async def validate_phase_quality(
    phase: str, deliverables: List[Dict[str, Any]], session_id: Optional[str] = None
) -> PhaseQualityReport:
    """Validate phase completion against quality gates."""
    try:
        logger.info(f"Validating quality gates for phase: {phase}")

        # Get session context if session_id provided
        context = {}
        if session_id:
            try:
                session_data = await session_manager.get_session(session_id)
                context = session_data.context
            except Exception as e:
                logger.warning(f"Could not retrieve session context: {str(e)}")

        # Validate phase completion
        quality_report = quality_gates_manager.validate_phase_completion(
            phase, deliverables, context
        )

        logger.info(
            f"Quality validation completed for {phase}: Score {quality_report.overall_score:.2f}"
        )
        return quality_report

    except Exception as e:
        logger.error(f"Failed to validate phase quality: {str(e)}")
        raise handle_service_error(e, f"Validate quality for phase {phase}", logger)


@app.get("/v1/quality-gates/rules/{phase}")
async def get_phase_quality_rules(phase: str):
    """Get quality rules for a specific phase."""
    try:
        rules = quality_gates_manager.get_phase_rules(phase)
        return {
            "phase": phase,
            "rules": [rule.model_dump() for rule in rules],
            "total_rules": len(rules),
        }
    except Exception as e:
        logger.error(f"Failed to get quality rules for {phase}: {str(e)}")
        raise handle_service_error(e, f"Get quality rules for {phase}", logger)


@app.get("/v1/quality-gates/summary/{session_id}")
async def get_quality_summary(session_id: str):
    """Get quality summary for a session."""
    try:
        summary = quality_gates_manager.get_quality_summary(session_id)
        return summary
    except Exception as e:
        logger.error(f"Failed to get quality summary for {session_id}: {str(e)}")
        raise handle_service_error(e, f"Get quality summary for {session_id}", logger)


@app.post("/v1/quality-gates/validate-deliverable")
async def validate_single_deliverable(
    rule_id: str, deliverable: Dict[str, Any], context: Optional[Dict[str, Any]] = None
) -> QualityValidation:
    """Validate a single deliverable against a specific quality rule."""
    try:
        # Find the rule across all phases
        all_phases = ["owner", "architect", "developer"]
        target_rule = None

        for phase in all_phases:
            rules = quality_gates_manager.get_phase_rules(phase)
            for rule in rules:
                if rule.rule_id == rule_id:
                    target_rule = rule
                    break
            if target_rule:
                break

        if not target_rule:
            raise HTTPException(
                status_code=404, detail=f"Quality rule not found: {rule_id}"
            )

        validation = quality_gates_manager.validate_deliverable(
            target_rule, deliverable, context or {}
        )

        return validation

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to validate deliverable: {str(e)}")
        raise handle_service_error(
            e, f"Validate deliverable with rule {rule_id}", logger
        )


# Jira Integration Management endpoints
@app.post("/v1/jira/create-project", response_model=JiraIntegrationResult)
async def create_jira_project(
    session_id: str, project_config: Optional[JiraProjectConfig] = None
) -> JiraIntegrationResult:
    """Create Jira project for session."""
    try:
        logger.info(f"Creating Jira project for session: {session_id}")

        result = await jira_integration_manager.create_project_from_session(
            session_id, project_config
        )

        logger.info(f"Jira project creation result: {result.success}")
        return result

    except Exception as e:
        logger.error(f"Failed to create Jira project: {str(e)}")
        raise handle_service_error(e, f"Create Jira project for {session_id}", logger)


@app.post("/v1/jira/create-epic", response_model=JiraIntegrationResult)
async def create_jira_epic(
    session_id: str,
    requirements: Dict[str, Any],
    epic_config: Optional[JiraEpicConfig] = None,
) -> JiraIntegrationResult:
    """Create Jira epic from requirements."""
    try:
        logger.info(f"Creating Jira epic for session: {session_id}")

        result = await jira_integration_manager.create_epic_from_requirements(
            session_id, requirements, epic_config
        )

        logger.info(f"Jira epic creation result: {result.success}")
        return result

    except Exception as e:
        logger.error(f"Failed to create Jira epic: {str(e)}")
        raise handle_service_error(e, f"Create Jira epic for {session_id}", logger)


@app.post("/v1/jira/create-stories", response_model=JiraIntegrationResult)
async def create_jira_user_stories(
    session_id: str,
    requirements: Dict[str, Any],
    epic_key: Optional[str] = None,
) -> JiraIntegrationResult:
    """Create Jira user stories from requirements."""
    try:
        logger.info(f"Creating Jira user stories for session: {session_id}")

        result = await jira_integration_manager.create_user_stories_from_requirements(
            session_id, requirements, epic_key
        )

        logger.info(
            f"Jira stories creation result: {result.success} - {len(result.created_issues)} stories"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to create Jira user stories: {str(e)}")
        raise handle_service_error(e, f"Create Jira stories for {session_id}", logger)


@app.post("/v1/jira/update-progress")
async def update_jira_progress(
    session_id: str, handoff_data: Dict[str, Any]
) -> JiraIntegrationResult:
    """Update Jira progress from handoff data."""
    try:
        logger.info(f"Updating Jira progress for session: {session_id}")

        result = await jira_integration_manager.update_progress_from_handoff(
            session_id, handoff_data
        )

        logger.info(f"Jira progress update result: {result.success}")
        return result

    except Exception as e:
        logger.error(f"Failed to update Jira progress: {str(e)}")
        raise handle_service_error(e, f"Update Jira progress for {session_id}", logger)


@app.get("/v1/jira/summary/{session_id}")
async def get_jira_session_summary(session_id: str):
    """Get Jira summary for a session."""
    try:
        summary = await jira_integration_manager.get_session_jira_summary(session_id)
        return summary
    except Exception as e:
        logger.error(f"Failed to get Jira summary for {session_id}: {str(e)}")
        raise handle_service_error(e, f"Get Jira summary for {session_id}", logger)


@app.get("/v1/jira/health")
async def get_jira_health():
    """Get Jira integration health status."""
    try:
        health = jira_integration_manager.get_health_status()
        return health
    except Exception as e:
        logger.error(f"Failed to get Jira health: {str(e)}")
        raise handle_service_error(e, "Get Jira health status", logger)


# Monitoring & Dashboard Management endpoints
@app.get("/v1/dashboard", response_model=SystemDashboard)
async def get_system_dashboard() -> SystemDashboard:
    """Get complete system dashboard with monitoring data."""
    try:
        logger.info("Generating system dashboard")

        dashboard = await monitoring_dashboard_manager.get_system_dashboard()

        logger.info(
            f"Dashboard generated: {dashboard.overall_status} - {dashboard.active_sessions} active sessions"
        )
        return dashboard

    except Exception as e:
        logger.error(f"Failed to generate dashboard: {str(e)}")
        raise handle_service_error(e, "Generate system dashboard", logger)


@app.get("/v1/dashboard/sessions")
async def get_sessions_status():
    """Get status of all sessions."""
    try:
        dashboard = await monitoring_dashboard_manager.get_system_dashboard()
        return {
            "sessions": [session.model_dump() for session in dashboard.sessions],
            "active_count": dashboard.active_sessions,
            "total_count": dashboard.total_sessions,
            "timestamp": dashboard.timestamp.isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to get sessions status: {str(e)}")
        raise handle_service_error(e, "Get sessions status", logger)


@app.get("/v1/dashboard/components")
async def get_components_health():
    """Get health status of all system components."""
    try:
        dashboard = await monitoring_dashboard_manager.get_system_dashboard()
        return {
            "components": [
                component.model_dump() for component in dashboard.components
            ],
            "overall_status": dashboard.overall_status,
            "timestamp": dashboard.timestamp.isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to get components health: {str(e)}")
        raise handle_service_error(e, "Get components health", logger)


@app.get("/v1/dashboard/progress/{session_id}", response_model=ProgressTracker)
async def get_session_progress(session_id: str) -> ProgressTracker:
    """Get detailed progress tracking for a session."""
    try:
        logger.info(f"Getting progress for session: {session_id}")

        progress = await monitoring_dashboard_manager.get_session_progress(session_id)

        logger.info(
            f"Progress retrieved for {session_id}: {len(progress.timeline)} events"
        )
        return progress

    except Exception as e:
        logger.error(f"Failed to get session progress: {str(e)}")
        raise handle_service_error(e, f"Get progress for session {session_id}", logger)


@app.get("/v1/dashboard/metrics")
async def get_system_metrics():
    """Get system performance metrics."""
    try:
        dashboard = await monitoring_dashboard_manager.get_system_dashboard()
        return {
            "metrics": [metric.model_dump() for metric in dashboard.metrics],
            "performance": dashboard.performance,
            "timestamp": dashboard.timestamp.isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to get system metrics: {str(e)}")
        raise handle_service_error(e, "Get system metrics", logger)


@app.get("/v1/dashboard/recovery/{session_id}")
async def get_error_recovery_suggestions(session_id: str):
    """Get error recovery suggestions for a session."""
    try:
        logger.info(f"Getting recovery suggestions for session: {session_id}")

        suggestions = await monitoring_dashboard_manager.get_error_recovery_suggestions(
            session_id
        )

        return {
            "session_id": session_id,
            "suggestions": suggestions,
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        logger.error(f"Failed to get recovery suggestions: {str(e)}")
        raise handle_service_error(
            e, f"Get recovery suggestions for {session_id}", logger
        )


@app.post("/v1/dashboard/metrics")
async def record_custom_metric(
    name: str,
    value: float,
    metric_type: str = "gauge",
    unit: str = "",
    labels: Optional[Dict[str, str]] = None,
):
    """Record a custom metric."""
    try:
        from .monitoring_dashboard import MetricType

        # Convert string to enum
        type_mapping = {
            "counter": MetricType.COUNTER,
            "gauge": MetricType.GAUGE,
            "histogram": MetricType.HISTOGRAM,
            "timer": MetricType.TIMER,
        }

        metric_type_enum = type_mapping.get(metric_type.lower(), MetricType.GAUGE)

        monitoring_dashboard_manager.record_metric(
            name=name,
            value=value,
            metric_type=metric_type_enum,
            unit=unit,
            labels=labels or {},
        )

        return {
            "success": True,
            "message": f"Metric {name} recorded successfully",
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        logger.error(f"Failed to record metric: {str(e)}")
        raise handle_service_error(e, f"Record metric {name}", logger)


@app.get("/v1/dashboard/health")
async def get_monitoring_health():
    """Get monitoring system health status."""
    try:
        health = monitoring_dashboard_manager.get_monitoring_health()
        return health
    except Exception as e:
        logger.error(f"Failed to get monitoring health: {str(e)}")
        raise handle_service_error(e, "Get monitoring health", logger)


# Context endpoints (consolidated from context-manager)
@app.get("/v1/context/{task_id}")
async def get_task_context(task_id: str) -> Dict[str, Any]:
    """Get context for specific task."""
    try:
        context = await context_aggregator.get_context(task_id)
        return context
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting context for {task_id}: {str(e)}")
        raise handle_service_error(e, "Operation", logger)


@app.post("/v1/context/{task_id}")
async def store_task_context(task_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Store context for specific task."""
    try:
        result = await context_aggregator.store_context(task_id, payload)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error storing context for {task_id}: {str(e)}")
        raise handle_service_error(e, "Operation", logger)


# LLM endpoints
@app.post("/v1/llm/completion", response_model=LLMResponse)
async def llm_completion(request: LLMRequest) -> LLMResponse:
    """Generate LLM completion through LLM Gateway."""
    try:
        logger.info(
            f"Processing LLM completion request: {len(request.messages)} messages"
        )

        # Use provided messages or format them if agent_type is specified
        messages = request.messages
        if (
            request.agent_type
            and len(messages) == 1
            and messages[0].get("role") == "user"
        ):
            # Format messages for specific agent type with empty context
            messages = llm_client.format_messages_for_agent(
                agent_type=request.agent_type, prompt=messages[0]["content"], context={}
            )

        # Call LLM Gateway
        result = await llm_client.chat_completion(
            messages=messages,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            provider=request.provider,
            timeout=30.0,
        )

        # Extract content from response
        content = ""
        if "choices" in result and len(result["choices"]) > 0:
            content = result["choices"][0].get("message", {}).get("content", "")

        return LLMResponse(
            success=True,
            content=content,
            model=result.get("model"),
            provider=result.get("provider"),
            usage=result.get("usage"),
            error="",
        )

    except Exception as e:
        logger.error(f"LLM completion error: {str(e)}")
        return LLMResponse(
            success=False,
            content="",
            model=request.model,
            provider=request.provider,
            usage=None,
            error=str(e),
        )


@app.get("/v1/llm/models")
async def list_llm_models() -> Dict[str, Any]:
    """List available LLM models from LLM Gateway."""
    try:
        models = await llm_client.get_available_models(timeout=10.0)
        return models
    except Exception as e:
        logger.error(f"Error getting LLM models: {str(e)}")
        raise handle_service_error(e, "Get LLM models", logger)


@app.get("/v1/llm/health")
async def llm_gateway_health() -> Dict[str, Any]:
    """Check LLM Gateway health status."""
    try:
        health = await llm_client.health_check(timeout=5.0)
        return health
    except Exception as e:
        logger.error(f"Error checking LLM Gateway health: {str(e)}")
        raise handle_service_error(e, "LLM Gateway health check", logger)


@app.post("/v1/llm/embeddings")
async def llm_embeddings(request: Dict[str, Any]) -> Dict[str, Any]:
    """Generate embeddings through LLM Gateway."""
    try:
        logger.info(
            f"Processing embeddings request for input length: {len(request.get('input', ''))}"
        )

        # Call LLM Gateway embeddings endpoint
        result = await llm_client.create_embeddings(
            input_text=request.get("input", ""),
            model=request.get("model", "text-embedding-3-small"),
            provider=request.get("provider", "openai"),
        )

        logger.info("Embeddings generated successfully")
        return result

    except Exception as e:
        logger.error(f"❌ LLM embeddings failed: {str(e)}")
        raise handle_service_error(e, "LLM embeddings", logger)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8100,
        access_log=False,  # Desactiva access logs (GET /healthz, /metrics, etc.)
    )
