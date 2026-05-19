"""
Orchestrator dependencies - Extracted from main.py.

This maintains EXACT same behavior as original global instances.
NO functionality changes - just reorganization into functions.

Original pattern (main.py lines 161-171):
    config_manager = ConfigurationManager(CONFIG_ROOT, DEFAULT_CONFIG_FILE)
    context_aggregator = ContextAggregator(VECTOR_SERVICE_URL, STORAGE_SERVICE_URL)
    agent_client = AgentClient()
    llm_client = LLMClient(LLM_GATEWAY_URL)
    session_manager = SessionManager()
    handoff_manager = HandoffManager(session_manager)
    quality_gates_manager = QualityGatesManager(session_manager)
    jira_integration_manager = JiraIntegrationManager(session_manager)
    monitoring_dashboard_manager = MonitoringDashboardManager(...)
"""

from __future__ import annotations

from .agent_client import AgentClient
from .config import settings
from .config_manager import ConfigurationManager
from .context_aggregator import ContextAggregator
from .handoff_manager import HandoffManager
from .jira_integration import JiraIntegrationManager
from .llm_client import LLMClient
from .monitoring_dashboard import MonitoringDashboardManager
from .quality_gates import QualityGatesManager
from .services.dispatch_service import DispatchService
from .session_manager import SessionManager

# =================== GLOBAL INSTANCES (SINGLETON PATTERN) ===================
# These maintain the same behavior as original global variables in main.py
# Using singleton pattern to ensure same instance is always returned

_config_manager = None
_context_aggregator = None
_agent_client = None
_llm_client = None
_session_manager = None
_handoff_manager = None
_quality_gates_manager = None
_jira_integration_manager = None
_monitoring_dashboard_manager = None
_dispatch_service = None


# =================== GETTER FUNCTIONS ===================
# These replace direct access to global variables


def get_config_manager() -> ConfigurationManager:
    """
    Get configuration manager instance (singleton).

    Maintains same behavior as: config_manager = ConfigurationManager(...)
    from original main.py line 161.
    """
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigurationManager(
            settings.CONFIG_ROOT, settings.DEFAULT_CONFIG_FILE
        )
    return _config_manager


def get_context_aggregator() -> ContextAggregator:
    """
    Get context aggregator instance (singleton).

    Maintains same behavior as: context_aggregator = ContextAggregator(...)
    from original main.py line 162.
    """
    global _context_aggregator
    if _context_aggregator is None:
        _context_aggregator = ContextAggregator(
            settings.VECTOR_SERVICE_URL, settings.STORAGE_SERVICE_URL
        )
    return _context_aggregator


def get_agent_client() -> AgentClient:
    """
    Get agent client instance (singleton).

    Maintains same behavior as: agent_client = AgentClient()
    from original main.py line 163.
    """
    global _agent_client
    if _agent_client is None:
        _agent_client = AgentClient()
    return _agent_client


def get_llm_client() -> LLMClient:
    """
    Get LLM client instance (singleton).

    Maintains same behavior as: llm_client = LLMClient(LLM_GATEWAY_URL)
    from original main.py line 164.
    """
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient(settings.LLM_GATEWAY_URL)
    return _llm_client


def get_session_manager() -> SessionManager:
    """
    Get session manager instance (singleton).

    Maintains same behavior as: session_manager = SessionManager()
    from original main.py line 165.
    """
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_handoff_manager() -> HandoffManager:
    """
    Get handoff manager instance (singleton).

    Maintains same behavior as: handoff_manager = HandoffManager(session_manager)
    from original main.py line 166.
    """
    global _handoff_manager
    if _handoff_manager is None:
        _handoff_manager = HandoffManager(get_session_manager())
    return _handoff_manager


def get_quality_gates_manager() -> QualityGatesManager:
    """
    Get quality gates manager instance (singleton).

    Maintains same behavior as: quality_gates_manager = QualityGatesManager(session_manager)
    from original main.py line 167.
    """
    global _quality_gates_manager
    if _quality_gates_manager is None:
        _quality_gates_manager = QualityGatesManager(get_session_manager())
    return _quality_gates_manager


def get_jira_integration_manager() -> JiraIntegrationManager:
    """
    Get Jira integration manager instance (singleton).

    Maintains same behavior as: jira_integration_manager = JiraIntegrationManager(session_manager)
    from original main.py line 168.
    """
    global _jira_integration_manager
    if _jira_integration_manager is None:
        _jira_integration_manager = JiraIntegrationManager(get_session_manager())
    return _jira_integration_manager


def get_monitoring_dashboard_manager() -> MonitoringDashboardManager:
    """
    Get monitoring dashboard manager instance (singleton).

    Maintains same behavior as: monitoring_dashboard_manager = MonitoringDashboardManager(...)
    from original main.py lines 169-171.
    """
    global _monitoring_dashboard_manager
    if _monitoring_dashboard_manager is None:
        _monitoring_dashboard_manager = MonitoringDashboardManager(
            get_session_manager(),
            get_handoff_manager(),
            get_quality_gates_manager(),
            get_jira_integration_manager(),
        )
    return _monitoring_dashboard_manager


def get_dispatch_service() -> DispatchService:
    """
    Get dispatch service instance (singleton).

    This is NEW for Week 1 Day 2 refactoring - service layer pattern.
    Encapsulates all task dispatch business logic.

    Returns:
        DispatchService instance with all required dependencies
    """
    global _dispatch_service
    if _dispatch_service is None:
        _dispatch_service = DispatchService(
            config_manager=get_config_manager(),
            context_aggregator=get_context_aggregator(),
            agent_client=get_agent_client(),
            session_manager=get_session_manager(),
            handoff_manager=get_handoff_manager(),
        )
    return _dispatch_service
