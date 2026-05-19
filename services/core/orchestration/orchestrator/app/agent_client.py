"""Agent Client - HTTP client for communicating with agents."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

import httpx

# Import retry logic and circuit breaker from shared libraries
try:
    from libs.common.circuit_breaker import http_circuit_breaker
    from libs.common.retry import retry_http_calls
except ImportError:
    # Fallback for when libs.common is not available
    def retry_http_calls(max_attempts=3, backoff_factor=2.0):
        def decorator(func):
            return func

        return decorator

    def http_circuit_breaker(failure_threshold=5, timeout=60.0, name=None):
        def decorator(func):
            return func

        return decorator


logger = logging.getLogger(__name__)


class AgentClient:
    """HTTP client for communicating with AI agents."""

    def __init__(self):
        """Initialize agent client."""
        # Agent service URLs (can be made configurable)
        self.agent_urls = {
            "owner": "http://owner-agent:8201",
            "architect": "http://architect-agent:8200",
            "developer": "http://developer-agent:8202",
        }

    @http_circuit_breaker(failure_threshold=5, timeout=60.0, name="agent_dispatch")
    @retry_http_calls(max_attempts=3, backoff_factor=1.5)
    async def dispatch_to_agent(
        self,
        agent_type: str,
        payload: Dict[str, Any],
        config: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """
        Dispatch task to specific agent.

        Args:
            agent_type: Type of agent (owner, architect, developer)
            payload: Task payload
            config: Agent configuration
            context: Task context
            timeout: Request timeout in seconds

        Returns:
            Agent response
        """
        if agent_type not in self.agent_urls:
            return {
                "success": False,
                "error": f"Unknown agent type: {agent_type}",
                "available_agents": list(self.agent_urls.keys()),
            }

        agent_url = self.agent_urls[agent_type]
        # Use different endpoints for different agents based on their actual APIs
        if agent_type == "developer":
            endpoint = f"{agent_url}/v1/run"  # ✅ FIXED: Use correct developer endpoint
        else:
            endpoint = f"{agent_url}/v1/execute"

        # Prepare request payload based on agent type
        if agent_type == "developer":
            # ✅ Developer agent expects identifiers + configs
            atlassian_config = context.get("session_context", {}).get("atlassian", {}) if context else {}
            github_config = context.get("session_context", {}).get("github", {}) if context else {}
            project_name = context.get("project_name", "") if context else ""
            session_id = payload.get("session_id") or (context.get("session_id") if context else "")
            if not session_id and context:
                session_id = context.get("session_context", {}).get("session_id", "")
            project_id = (
                payload.get("project_id")
                or (context.get("project_id") if context else None)
                or (context.get("session_context", {}).get("project_id") if context else None)
            )
            user_id = (
                payload.get("user_id")
                or (context.get("user_id") if context else None)
                or (context.get("session_context", {}).get("user_id") if context else None)
            )
            minio_bucket = (
                payload.get("minio_bucket")
                or (context.get("minio_bucket") if context else None)
                or (
                    f"{os.getenv('MINIO_BUCKET_PREFIX', 'proj-')}{project_id}"
                    if project_id
                    else None
                )
            )
            notification_email = (
                payload.get("notification_email")
                or (context.get("notification_email") if context else None)
                or (context.get("session_context", {}).get("notification_email") if context else None)
            )

            mcp_provider_value = payload.get("mcp_provider", "codex")
            logger.info(f"🔥 [Orchestrator] Sending to developer-agent | mcp_provider={mcp_provider_value} | payload_had_value={('mcp_provider' in payload)}")
            
            request_payload = {
                "session_id": session_id,
                "project_id": project_id,
                "user_id": user_id,
                "project_name": project_name,
                "minio_bucket": minio_bucket,
                "goal": payload.get("prompt", ""),
                "constraints": payload.get("constraints", []),
                "mcp_provider": mcp_provider_value,  # 🔥 Default to Codex (fast & accurate code generation)
                "qdrant": {
                    "url": os.getenv("QDRANT_URL", "http://qdrant:6333"),
                    "collection": os.getenv("QDRANT_COLLECTION", "ia_factory_context"),
                    "api_key": os.getenv("QDRANT_API_KEY", ""),
                },
                "atlassian": {
                    "space_key": atlassian_config.get("space_key", ""),
                    "project_key": atlassian_config.get("project_key", ""),
                    "repo_slug": atlassian_config.get("repo_slug", ""),
                    "bitbucket_workspace": atlassian_config.get("bitbucket_workspace", ""),
                    "base_branch": atlassian_config.get("base_branch", "main"),
                    "auto_create_pr": atlassian_config.get("auto_create_pr", False),
                },
                "github": github_config,  # ✅ Include GitHub config from session context
                "feature_flags": {
                    "jira": os.getenv("FEATURE_JIRA", "false").lower() == "true",
                    "docs": os.getenv("FEATURE_DOCS", "false").lower() == "true",
                    "bitbucket": os.getenv("FEATURE_BITBUCKET", "false").lower() == "true",
                    "github": os.getenv("FEATURE_GITHUB", "true").lower() == "true",  # ✅ Default to true (auto-enabled via vault)
                },
            }
            if notification_email:
                request_payload["notification_email"] = notification_email
                logger.info(
                    "📧 Forwarding notification_email to developer agent | session=%s",
                    session_id,
                )
        else:
            # Owner and Architect agents use standard payload
            request_payload = {
                "prompt": payload.get("prompt", ""),
                "context": context or {},
                "configuration": config,
                **payload,  # Include any additional payload fields
            }

        logger.info(f"Dispatching to {agent_type} agent at {endpoint}")

        timeout_config = httpx.Timeout(
            timeout,
            connect=min(15.0, timeout),
            read=timeout,
            write=timeout,
        )

        try:
            async with httpx.AsyncClient(timeout=timeout_config) as client:
                response = await client.post(endpoint, json=request_payload)

            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ [AgentClient] Got response from {agent_type} | success={result.get('success')} | result_keys={list(result.keys())}")
                if agent_type == "developer" and result.get('logs'):
                    logger.info(f"✅ [AgentClient] Developer logs: {result.get('logs')}")
                return {
                    "success": True,
                    "agent": agent_type,
                    "result": result,
                    "status_code": response.status_code,
                }

            error_detail = (
                f"Agent returned {response.status_code}: {response.text}"
            )
            logger.error(f"Agent {agent_type} error: {error_detail}")
            return {
                "success": False,
                "agent": agent_type,
                "error": error_detail,
                "status_code": response.status_code,
            }

        except httpx.TimeoutException:
            error_msg = f"Agent {agent_type} request timed out after {timeout}s"
            logger.error(error_msg)
            return {
                "success": False,
                "agent": agent_type,
                "error": error_msg,
                "timeout": timeout,
            }
        except httpx.ConnectError:
            error_msg = f"Could not connect to {agent_type} agent at {agent_url}"
            logger.error(error_msg)
            return {
                "success": False,
                "agent": agent_type,
                "error": error_msg,
                "agent_url": agent_url,
            }
        except Exception as e:
            error_msg = f"Unexpected error calling {agent_type} agent: {str(e)}"
            logger.error(error_msg)
            return {"success": False, "agent": agent_type, "error": error_msg}

    @http_circuit_breaker(failure_threshold=5, timeout=30.0, name="owner_conversation")
    @retry_http_calls(max_attempts=3, backoff_factor=1.5)
    async def owner_conversation(
        self,
        session_id: str,
        message: str,
        project_context: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,  # Sin timeout para evitar abortar generación de backlog
    ) -> Dict[str, Any]:
        """Facilitate a conversational turn with the owner agent."""

        owner_url = self.agent_urls.get("owner")
        if not owner_url:
            raise RuntimeError("Owner agent URL not configured")

        payload = {
            "session_id": session_id,
            "message": message,
            "project_context": project_context or {},
        }

        logger.info(
            "Dispatching owner conversation turn | session=%s | url=%s",
            session_id,
            owner_url,
        )

        try:
            timeout_config = timeout if timeout is not None else None
            async with httpx.AsyncClient(timeout=timeout_config) as client:
                response = await client.post(
                    f"{owner_url}/v1/conversation", json=payload
                )
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            timeout_desc = f"{timeout:.1f}s" if timeout is not None else "disabled"
            logger.error(
                "Owner agent timeout | session=%s | limit=%s", session_id, timeout_desc
            )
            raise RuntimeError("Owner agent timeout") from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            logger.error(
                "Owner agent HTTP error %s | session=%s | body=%s",
                exc.response.status_code,
                session_id,
                body,
            )
            raise RuntimeError(
                f"Owner agent error: {exc.response.status_code}"
            ) from exc
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Owner agent unexpected error | session=%s | %s", session_id, exc)
            raise

    @http_circuit_breaker(failure_threshold=5, timeout=300.0, name="architect_conversation")
    @retry_http_calls(max_attempts=3, backoff_factor=1.5)
    async def architect_conversation(
        self,
        session_id: str,
        message: str,
        project_context: Optional[Dict[str, Any]] = None,
        timeout: float = 300.0,  # Aumentado a 300s (5 min) por defecto para dar tiempo a generación de diagramas
    ) -> Dict[str, Any]:
        """Facilitate a conversational turn with the architect agent."""

        architect_url = self.agent_urls.get("architect")
        if not architect_url:
            raise RuntimeError("Architect agent URL not configured")

        payload = {
            "session_id": session_id,
            "message": message,
            "project_context": project_context or {},
        }

        logger.info(
            "Dispatching architect conversation turn | session=%s | url=%s",
            session_id,
            architect_url,
        )

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{architect_url}/v1/conversation", json=payload
                )
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            logger.error(
                "Architect agent timeout after %.1fs | session=%s",
                timeout,
                session_id,
            )
            raise RuntimeError("Architect agent timeout") from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            logger.error(
                "Architect agent HTTP error %s | session=%s | body=%s",
                exc.response.status_code,
                session_id,
                body,
            )
            raise RuntimeError(
                f"Architect agent error: {exc.response.status_code}"
            ) from exc
        except Exception as exc:  # pragma: no cover - defensive
            logger.error(
                "Architect agent unexpected error | session=%s | %s",
                session_id,
                exc,
            )
            raise

    @http_circuit_breaker(failure_threshold=3, timeout=30.0, name="agent_health_check")
    @retry_http_calls(max_attempts=2, backoff_factor=1.0)
    async def health_check_agent(
        self, agent_type: str, timeout: float = 5.0
    ) -> Dict[str, Any]:
        """
        Check health of specific agent.

        Args:
            agent_type: Type of agent to check
            timeout: Request timeout in seconds

        Returns:
            Health status
        """
        if agent_type not in self.agent_urls:
            return {
                "agent": agent_type,
                "status": "unknown",
                "error": "Unknown agent type",
            }

        agent_url = self.agent_urls[agent_type]
        health_endpoint = f"{agent_url}/healthz"

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(health_endpoint)

                if response.status_code == 200:
                    health_data = response.json()
                    return {
                        "agent": agent_type,
                        "status": "healthy",
                        "response": health_data,
                        "agent_url": agent_url,
                    }
                else:
                    return {
                        "agent": agent_type,
                        "status": "unhealthy",
                        "status_code": response.status_code,
                        "agent_url": agent_url,
                    }

        except httpx.TimeoutException:
            return {
                "agent": agent_type,
                "status": "timeout",
                "timeout": timeout,
                "agent_url": agent_url,
            }
        except httpx.ConnectError:
            return {
                "agent": agent_type,
                "status": "unreachable",
                "agent_url": agent_url,
            }
        except Exception as e:
            return {
                "agent": agent_type,
                "status": "error",
                "error": str(e),
                "agent_url": agent_url,
            }

    async def health_check_all_agents(self, timeout: float = 5.0) -> Dict[str, Any]:
        """
        Check health of all agents.

        Args:
            timeout: Request timeout in seconds

        Returns:
            Health status of all agents
        """
        health_results = {}
        healthy_count = 0
        total_agents = len(self.agent_urls)

        for agent_type in self.agent_urls:
            health_result = await self.health_check_agent(agent_type, timeout)
            health_results[agent_type] = health_result

            if health_result["status"] == "healthy":
                healthy_count += 1

        overall_status = "healthy" if healthy_count == total_agents else "degraded"

        return {
            "overall_status": overall_status,
            "healthy_agents": healthy_count,
            "total_agents": total_agents,
            "agents": health_results,
        }

    def get_agent_urls(self) -> Dict[str, str]:
        """Get configured agent URLs."""
        return self.agent_urls.copy()

    def update_agent_url(self, agent_type: str, url: str) -> bool:
        """
        Update URL for specific agent.

        Args:
            agent_type: Agent type
            url: New URL

        Returns:
            True if updated successfully
        """
        if agent_type in self.agent_urls:
            self.agent_urls[agent_type] = url
            logger.info(f"Updated {agent_type} agent URL to {url}")
            return True
        return False
