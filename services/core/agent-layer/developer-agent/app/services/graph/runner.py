from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Any, Dict
import shutil

from .graph import build_graph
from app.config import WORKSPACE_DIR
from app.observability.metrics import observe_run_duration
from app.observability.run_metrics import record_run_end, record_run_start

logger = logging.getLogger(__name__)

graph = build_graph()


def run_once(payload: Dict[str, Any]) -> Dict[str, Any]:
    thread_id = payload.get("thread_id") or f"run-{uuid.uuid4()}"
    project_id = payload.get("project_id")
    if project_id and WORKSPACE_DIR:
        workspace_dir = Path(WORKSPACE_DIR) / project_id
        try:
            base = Path(WORKSPACE_DIR).resolve()
            target = workspace_dir.resolve()
            if str(target).startswith(str(base)) and target.exists():
                shutil.rmtree(target)
                logger.info(
                    "[DeveloperRunner] Cleared previous workspace | project_id=%s | path=%s",
                    project_id,
                    target,
                )
        except Exception as exc:
            logger.warning(
                "[DeveloperRunner] Failed to clear workspace | project_id=%s | error=%s",
                project_id,
                exc,
            )
    
    logger.info(
        "[DeveloperRunner] Starting graph execution | thread=%s | goal_length=%d | mcp_provider=%s",
        thread_id,
        len(payload.get("goal", "")),
        payload.get("mcp_provider", "codex"),
    )
    
    record_run_start(thread_id, payload)
    start_time = time.perf_counter()
    try:
        result = graph.invoke(
            {
                "thread_id": thread_id,
                "session_id": payload.get("session_id"),
                "goal": payload.get("goal", ""),
                "constraints": payload.get("constraints", []),
                "qdrant_config": payload.get("qdrant", {}),
                "atlassian_config": payload.get("atlassian", {}),
                "github_config": payload.get("github", {}),
                "feature_flags": payload.get("feature_flags", {}),
                "project_id": payload.get("project_id"),
                "user_id": payload.get("user_id"),
                "project_name": payload.get("project_name", ""),
                "minio_bucket": payload.get("minio_bucket"),
                "mcp_provider": payload.get("mcp_provider", "codex"),
                "notification_email": payload.get("notification_email"),
                "architecture_details": payload.get("architecture_details", {}),
                "spec": "",
                "tasks": [],
                "context_chunks": [],
                "jira_tasks": [],
                "confluence_docs": [],
                "minio_docs": [],
                "plan_items": [],
                "current_item_index": 0,
                "completed_items": [],
                "recovery_attempts": 0,
                "needs_recovery": False,
                "previous_missing_files": [],
                "force_completion": False,
                "needs_retry": False,
                "abort_coding": False,
                "item_retry_counts": {},
                "logs": {},
                "artifacts": {},
                "success": False,
                "summary": "",
            },
            config={
                "configurable": {"thread_id": thread_id},
                "recursion_limit": 50,
            },
        )
        
        logger.info(
            "[DeveloperRunner] Graph execution completed | thread=%s | success=%s | summary=%s",
            thread_id,
            result.get("success"),
            result.get("summary", "")[:100],
        )

        duration = time.perf_counter() - start_time
        observe_run_duration(
            duration=duration,
            success=bool(result.get("success")),
        )
        record_run_end(
            thread_id=thread_id,
            duration_seconds=duration,
            success=bool(result.get("success")),
            summary=result.get("summary"),
            result=result,
        )
        return result
    except Exception as exc:
        from app.services.exceptions import QuotaExceededError, DeveloperAgentException
        
        logger.error(
            "[DeveloperRunner] Graph execution failed | thread=%s | error=%s",
            thread_id,
            exc,
            exc_info=True,
        )
        duration = time.perf_counter() - start_time
        observe_run_duration(
            duration=duration,
            success=False,
        )
        
        # Manejar excepciones custom sin relanzarlas
        if isinstance(exc, QuotaExceededError):
            logger.warning(
                "[DeveloperRunner] Quota exceeded error captured | thread=%s",
                thread_id,
            )
            record_run_end(
                thread_id=thread_id,
                duration_seconds=duration,
                success=False,
                summary="Cuota de uso excedida",
                result={},
            )
            return {
                "success": False,
                "summary": "Cuota de uso excedida",
                "logs": {
                    "error": exc.message,
                    "error_code": exc.error_code,
                    "error_type": "QUOTA_EXCEEDED",
                    "details": json.dumps(exc.details) if exc.details else "{}",
                },
                "artifacts": {},
            }
        
        # Para otros errores, relanzar
        record_run_end(
            thread_id=thread_id,
            duration_seconds=duration,
            success=False,
            summary=str(exc),
            result={},
        )
        raise
