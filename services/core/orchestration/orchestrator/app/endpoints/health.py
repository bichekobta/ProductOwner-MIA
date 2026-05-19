"""
Health check endpoints - Extracted from main.py.

This maintains EXACT same behavior as original endpoints.
NO functionality changes - just reorganization into separate module.

Original location: main.py lines 174-397
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from typing import Dict

sys.path.append('/app/shared')

from fastapi import APIRouter

from ..config import settings

# Import Redis session manager for health check
try:
    from sessions import SessionManager as RedisSessionManager
    redis_session_manager = RedisSessionManager()
except Exception as e:
    logging.getLogger(__name__).warning(f"Failed to initialize Redis session manager: {e}")
    redis_session_manager = None
from ..dependencies import (
    get_agent_client,
    get_config_manager,
    get_context_aggregator,
    get_handoff_manager,
    get_jira_integration_manager,
    get_llm_client,
    get_monitoring_dashboard_manager,
    get_quality_gates_manager,
    get_session_manager,
)
from ..models import AgentHealthStatus, ConfigurationStatus, OrchestratorHealthResponse
from ..template_initializer import ensure_document_templates, publish_templates_to_storage

# Module logger
logger = logging.getLogger(__name__)

# Create router for health endpoints
router = APIRouter()


@router.get("/healthz", response_model=OrchestratorHealthResponse)
async def health_check() -> OrchestratorHealthResponse:
    """
    Comprehensive health check for orchestrator and all components.

    This is EXACT replica of original main.py lines 215-294.
    NO logic changes - just moved to separate module.

    Returns:
        OrchestratorHealthResponse with status of all components

    Raises:
        HTTPException: If health check fails
    """
    try:
        # Get dependencies
        config_manager = get_config_manager()
        context_aggregator = get_context_aggregator()
        agent_client = get_agent_client()
        llm_client = get_llm_client()

        # Check configuration manager
        config_health = config_manager.get_health_status()
        config_status = ConfigurationStatus(
            status=config_health["status"],
            config_file=config_health["config_file"],
            config_exists=config_health["config_exists"],
            agents_configured=config_health["agents_configured"],
            available_files=config_health["available_files"],
            using_fallback=config_health["using_fallback"],
        )

        # Check context aggregator
        context_health = context_aggregator.get_health_status()

        # Check agents
        agent_health = await agent_client.health_check_all_agents(timeout=3.0)
        agents_status = {}
        for agent_name, agent_info in agent_health["agents"].items():
            agents_status[agent_name] = AgentHealthStatus(
                agent=agent_info["agent"],
                status=agent_info["status"],
                agent_url=agent_info["agent_url"],
                response=agent_info.get("response"),
                error=agent_info.get("error"),
            )

        # Check LLM Gateway
        try:
            llm_gateway_health = await llm_client.health_check(timeout=3.0)
            # LLM Gateway returns status at top level, not under "gateway" key
            gateway_status = llm_gateway_health.get("status", "unknown")
            llm_gateway_status = {
                "status": "healthy" if gateway_status == "healthy" else "degraded",
                "url": settings.LLM_GATEWAY_URL,
                "response": llm_gateway_health,
                "error": None,
            }
        except Exception as e:
            llm_gateway_status = {
                "status": "unhealthy",
                "url": settings.LLM_GATEWAY_URL,
                "response": None,
                "error": str(e),
            }

        # Check Redis (for user sessions)
        redis_status = {"status": "not_available"}
        if redis_session_manager:
            try:
                redis_connected = redis_session_manager.health_check()
                redis_status = {
                    "status": "healthy" if redis_connected else "unhealthy",
                    "connected": redis_connected
                }
            except Exception as e:
                redis_status = {
                    "status": "unhealthy",
                    "error": str(e)
                }

        # Determine overall status
        overall_status = "healthy"
        if config_health["status"] != "healthy":
            overall_status = "degraded"
        elif context_health["status"] != "healthy":
            overall_status = "degraded"
        elif agent_health["overall_status"] != "healthy":
            overall_status = "degraded"
        elif llm_gateway_status["status"] != "healthy":
            overall_status = "degraded"
        elif redis_status["status"] == "unhealthy":
            overall_status = "degraded"

        # Build response
        response_data = OrchestratorHealthResponse(
            status=overall_status,
            timestamp=datetime.now().isoformat(),
            service="orchestrator",
            configuration=config_status,
            context_aggregator=context_health,
            agents=agents_status,
            llm_gateway=llm_gateway_status,
            services={
                "vector_service": settings.VECTOR_SERVICE_URL,
                "storage_service": settings.STORAGE_SERVICE_URL,
                "mcp_hub": settings.MCP_HUB_URL,
                "llm_gateway": settings.LLM_GATEWAY_URL,
            },
        )
        
        # Add redis status as extra field (not in model but will be serialized)
        response_dict = response_data.model_dump()
        response_dict["redis"] = redis_status
        
        return response_dict

    except Exception as e:
        logger.error(f"❌ Health check failed: {str(e)}")
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@router.get("/v1/health/comprehensive")
async def comprehensive_health_check() -> Dict:
    """
    Enhanced health check including all IA-Factory systems.

    This is EXACT replica of original main.py lines 297-397.
    NO logic changes - just moved to separate module.

    Returns:
        Dictionary with comprehensive system health information
    """
    try:
        logger.info("Performing comprehensive health check")

        # Get dependencies
        session_manager = get_session_manager()
        handoff_manager = get_handoff_manager()
        quality_gates_manager = get_quality_gates_manager()
        jira_integration_manager = get_jira_integration_manager()
        monitoring_dashboard_manager = get_monitoring_dashboard_manager()

        # Get basic orchestrator health
        basic_health = await health_check()

        # Get monitoring dashboard status
        dashboard = await monitoring_dashboard_manager.get_system_dashboard()

        # Get individual system health
        session_health = {"status": "healthy", "message": "Session Manager operational"}
        if session_manager:
            try:
                # Test session manager
                session_health["initialized"] = True
            except Exception as e:
                session_health = {"status": "unhealthy", "error": str(e)}

        handoff_health = {"status": "healthy", "message": "Handoff Manager operational"}
        if handoff_manager:
            try:
                # Test handoff manager
                handoff_health["initialized"] = True
            except Exception as e:
                handoff_health = {"status": "unhealthy", "error": str(e)}

        quality_gates_health = (
            quality_gates_manager.get_health_status()
            if quality_gates_manager
            else {"status": "not_available"}
        )
        jira_health = (
            jira_integration_manager.get_health_status()
            if jira_integration_manager
            else {"status": "not_available"}
        )
        monitoring_health = monitoring_dashboard_manager.get_monitoring_health()

        # Calculate comprehensive status
        all_systems_healthy = (
            basic_health.status == "healthy"
            and dashboard.overall_status.value in ["healthy", "warning"]
            and session_health["status"] == "healthy"
            and handoff_health["status"] == "healthy"
        )

        comprehensive_status = "healthy" if all_systems_healthy else "degraded"

        return {
            "status": comprehensive_status,
            "timestamp": datetime.now().isoformat(),
            "service": "ia-factory-orchestrator",
            "version": "v1.0.0",
            "systems": {
                "orchestrator": basic_health.model_dump(),
                "monitoring_dashboard": {
                    "overall_status": dashboard.overall_status,
                    "active_sessions": dashboard.active_sessions,
                    "components": len(dashboard.components),
                    "metrics": len(dashboard.metrics),
                },
                "session_manager": session_health,
                "handoff_manager": handoff_health,
                "quality_gates": quality_gates_health,
                "jira_integration": jira_health,
                "monitoring_system": monitoring_health,
            },
            "capabilities": {
                "session_management": True,
                "agent_handoffs": True,
                "quality_gates": True,
                "jira_integration": (
                    jira_integration_manager.jira_enabled
                    if jira_integration_manager
                    else False
                ),
                "monitoring_dashboard": True,
                "progress_tracking": True,
                "error_recovery": True,
            },
            "optimization_features": {
                "code_deduplication": "96% reduction achieved",
                "automated_quality_gates": "14 rules across 3 phases",
                "jira_automation": "6 APIs for complete workflow",
                "comprehensive_monitoring": "8 endpoints with real-time dashboard",
            },
        }

    except Exception as e:
        logger.error(f"Comprehensive health check failed: {str(e)}")
        return {
            "status": "critical",
            "timestamp": datetime.now().isoformat(),
            "service": "ia-factory-orchestrator",
            "error": str(e),
            "message": "Comprehensive health check failed",
        }


async def startup_event():
    """
    Initialize orchestrator components on startup.

    This is EXACT replica of original main.py lines 174-212.
    NO logic changes - just moved to separate module.

    NOTE: This function will be called from main.py with @app.on_event("startup")
    """
    logger.info("🚀 Starting IA-Factory Consolidated Orchestrator...")

    # Prepare shared documentation templates (idempotent)
    try:
        template_files = ensure_document_templates()
        storage_result = await publish_templates_to_storage(template_files)
        bucket = storage_result.get("bucket", "unknown")
        logger.info(
            "📁 Documentation templates synced to MinIO | bucket=%s | created=%d | skipped=%d",
            bucket,
            len(storage_result.get("created", [])),
            len(storage_result.get("skipped", [])),
        )
    except Exception as exc:
        logger.warning(
            "⚠️ Failed to initialize documentation templates (continuing without them): %s",
            exc,
        )

    # Get dependencies
    config_manager = get_config_manager()
    context_aggregator = get_context_aggregator()
    agent_client = get_agent_client()
    llm_client = get_llm_client()

    # Test configuration loading
    try:
        config = config_manager.list_all_configs()
        logger.info(
            f"✅ Configuration loaded with {len(config)} agent(s): {list(config.keys())}"
        )
    except Exception as e:
        logger.error(f"⚠️ Configuration loading error: {str(e)}")

    # Test component health
    config_health = config_manager.get_health_status()
    context_health = context_aggregator.get_health_status()
    agent_health = await agent_client.health_check_all_agents(timeout=3.0)

    # Test LLM Gateway health
    try:
        llm_health = await llm_client.health_check(timeout=3.0)
        # LLM Gateway returns status at top level, not under "gateway" key
        gateway_status = llm_health.get("status", "unknown")
        llm_status = "healthy" if gateway_status == "healthy" else "degraded"
    except Exception as e:
        logger.warning(f"LLM Gateway health check failed: {str(e)}")
        llm_status = "unhealthy"

    logger.info(f"📋 Configuration: {config_health['status']}")
    logger.info(f"🔄 Context Aggregator: {context_health['status']}")
    logger.info(
        f"🤖 Agents: {agent_health['overall_status']} ({agent_health['healthy_agents']}/{agent_health['total_agents']})"
    )
    logger.info(f"🧠 LLM Gateway: {llm_status}")

    logger.info("🎯 Orchestrator startup complete")
