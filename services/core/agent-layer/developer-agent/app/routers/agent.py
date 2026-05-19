"""Developer agent router with main execution endpoint."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
import httpx

sys.path.append('/app/shared')

try:
    from auth_middleware import get_user_from_headers, User
    from sessions import SessionManager
    AUTH_ENABLED = True
    logging.info("[DEVELOPER-AGENT] Auth & Session management enabled (optimized)")
except ImportError as e:
    AUTH_ENABLED = False
    User = None  # Type hint fallback
    logging.warning(f"[DEVELOPER-AGENT] Auth disabled - shared libraries not available: {e}")

from app.schemas import AgentRunInput, AgentRunOutput
from app.config import WORKSPACE_DIR, EVENT_SINK_URL

from app.services.graph.runner import run_once
from app.services.graph.graph import set_progress_emitter


def _clean_llm_bullets(value: Any) -> Any:
    """Limpia bullets duplicados del LLM línea por línea."""
    if isinstance(value, str):
        lines = value.split('\n')
        cleaned_lines = []
        for line in lines:
            cleaned_line = re.sub(r'^[-•*+\s]+', '', line.strip())
            cleaned_lines.append(cleaned_line)
        return '\n'.join(cleaned_lines).strip()
    elif isinstance(value, list):
        return [_clean_llm_bullets(item) for item in value]
    elif isinstance(value, dict):
        return {key: _clean_llm_bullets(val) for key, val in value.items()}
    else:
        return value


router = APIRouter(tags=["agent"])

session_manager = SessionManager() if AUTH_ENABLED else None


def _resolve_project_id_from_session(
    session_id: str, current_user: User | None
) -> str | None:
    if not (AUTH_ENABLED and session_manager):
        return None
    try:
        session = session_manager.get_session(session_id)
        if not session:
            return None
        if current_user and session.user_id != current_user.user_id:
            return None
        return session.project_id
    except Exception:
        return None


@router.get("/api/developer/{project_id}/workspace/{file_path:path}")
async def get_workspace_file(
    project_id: str,
    file_path: str,
    current_user: User = Depends(get_user_from_headers) if AUTH_ENABLED else None
) -> JSONResponse:
    """Download file directly from workspace (if still exists).
    
    This is a fallback endpoint for when MinIO is unavailable or slow.
    Used by frontend to download files from projects that haven't been cleaned up yet.
    
    Args:
        project_id: UUID of the project
        file_path: Relative path to file within project (e.g., 'backend/src/Main.java')
    
    Returns:
        JSON with file content and metadata
    
    Raises:
        404: File not found in workspace
        403: Unauthorized access
    """
    base_workspace_dir = WORKSPACE_DIR
    workspace_dir = Path(base_workspace_dir) / project_id
    full_path = workspace_dir / file_path
    
    try:
        full_path = full_path.resolve()
        workspace_dir = workspace_dir.resolve()
        if not str(full_path).startswith(str(workspace_dir)):
            raise HTTPException(
                status_code=403,
                detail="Access denied - path outside workspace"
            )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid path: {str(e)}"
        )
    
    if not full_path.exists():
        resolved_project_id = _resolve_project_id_from_session(project_id, current_user)
        if resolved_project_id and resolved_project_id != project_id:
            workspace_dir = Path(base_workspace_dir) / resolved_project_id
            full_path = workspace_dir / file_path
            try:
                full_path = full_path.resolve()
                workspace_dir = workspace_dir.resolve()
                if str(full_path).startswith(str(workspace_dir)) and full_path.exists():
                    project_id = resolved_project_id
                else:
                    raise FileNotFoundError
            except Exception:
                raise HTTPException(
                    status_code=404,
                    detail=f"File not found in workspace: {file_path}"
                )
        else:
            raise HTTPException(
                status_code=404,
                detail=f"File not found in workspace: {file_path}"
            )
    
    if not full_path.is_file():
        raise HTTPException(
            status_code=400,
            detail=f"Path is not a file: {file_path}"
        )
    
    try:
        content = full_path.read_text(encoding='utf-8')
        file_size = full_path.stat().st_size
        
        return JSONResponse(
            content={
                "content": content,
                "source": "workspace",
                "project_id": project_id,
                "file_path": file_path,
                "size_bytes": file_size,
                "encoding": "utf-8"
            },
            status_code=200
        )
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=415,
            detail=f"File is binary and cannot be served as text: {file_path}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error reading file: {str(e)}"
        )


@router.post("/v1/run", response_model=AgentRunOutput)
async def run_agent(
    request: AgentRunInput,
    current_user: User = Depends(get_user_from_headers) if AUTH_ENABLED else None
) -> AgentRunOutput:
    """Entry point for the LangGraph developer agent.
    
    Fase 7: Session validation added - verifies session belongs to authenticated user.
    
    Executes the complete workflow:
    1. Retriever: Gather context from Qdrant, Jira, Confluence, MinIO
    2. Composer: Generate development plan
    3. Coder: Generate code iteratively (item by item)
    4. Validator: Validate completeness
    5. Finalizer: Push to VCS and upload to MinIO
    
    Args:
        request: Agent run input with goal, constraints, and configuration
        current_user: Authenticated user (if auth enabled)
    
    Returns:
        AgentRunOutput: Execution result with success status, summary, artifacts, and logs
    
    Raises:
        HTTPException 403: Session does not belong to current user
        HTTPException 404: Session not found
    """
    if AUTH_ENABLED and session_manager and current_user:
        try:
            user_session = session_manager.get_session(request.session_id)
            if not user_session:
                raise HTTPException(
                    status_code=404,
                    detail=f"Session {request.session_id} not found"
                )
            if user_session.user_id != current_user.user_id:
                raise HTTPException(
                    status_code=403,
                    detail="Session does not belong to current user"
                )
            logging.info(
                "[DeveloperAgent] Session validated | session=%s | user=%s",
                request.session_id,
                current_user.user_id
            )
        except HTTPException:
            raise
        except Exception as e:
            logging.warning(
                "[DeveloperAgent] Session validation error: %s | continuing...",
                str(e)
            )

    ff = {
        "jira": request.feature_flags.get("jira", os.getenv("FEATURE_JIRA", "false").lower() == "true"),
        "docs": request.feature_flags.get("docs", os.getenv("FEATURE_DOCS", "false").lower() == "true"),
        "bitbucket": False,  # Bitbucket disabled - always use GitHub
        "github": request.feature_flags.get("github", os.getenv("FEATURE_GITHUB", "true").lower() == "true"),  # GitHub enabled by default
    }
    
    if request.notification_email:
        logging.info(
            "[DeveloperAgent] Notification email received | session=%s",
            request.session_id,
        )
    
    sink_url = EVENT_SINK_URL

    def _emit(event: str, payload: dict) -> None:
        """Emit progress event to REST API."""
        data = {
            "agent": "developer",
            "event": event,
            "thread_id": payload.get("thread_id"),
            "session_id": payload.get("session_id"),
            "data": payload,
        }
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.post(sink_url, json=data)
                if response.status_code >= 400:
                    logging.warning(
                        "[DeveloperAgent] Event emission failed | event=%s | status=%s | url=%s",
                        event, response.status_code, sink_url
                    )
                else:
                    logging.debug("[DeveloperAgent] Event emitted | event=%s", event)
        except httpx.TimeoutException:
            logging.warning("[DeveloperAgent] Event emission timeout | event=%s | url=%s", event, sink_url)
        except Exception as emit_exc:
            logging.warning("[DeveloperAgent] Event emission error | event=%s | error=%s", event, str(emit_exc))

    set_progress_emitter(_emit)
    
    try:
        result = run_once(
            {
                "session_id": request.session_id,
                "goal": request.goal,
                "constraints": request.constraints,
                "qdrant_config": request.qdrant,
                "atlassian_config": request.atlassian,
                "github_config": request.github,
                "feature_flags": ff,
                "project_id": request.project_id,
                "project_name": request.project_name,
                "minio_bucket": request.minio_bucket,
                "mcp_provider": request.mcp_provider,
                "architecture_details": request.architecture_details,
                "notification_email": request.notification_email,
            }
        )
        
        # 🔥 Verificar si runner.py retornó un error (en forma de dict)
        if not result.get("success", False) and result.get("logs", {}).get("error"):
            logging.warning(f"[DeveloperAgent] Error from runner: {result.get('logs', {}).get('error')}")
            # El runner ya procesó el error correctamente, solo pasar
            
    except Exception as exc:
        # Importar excepciones custom
        from app.services.exceptions import QuotaExceededError, DeveloperAgentException
        
        # Si es un error de cuota, devolverlo de forma amigable
        if isinstance(exc, QuotaExceededError):
            logging.error(f"[DeveloperAgent] Quota exceeded error: {exc.message}")
            return AgentRunOutput(
                success=False,
                summary="Cuota de uso excedida",
                artifacts={},
                logs={
                    "error": exc.message,
                    "error_code": exc.error_code,
                    "error_type": "QUOTA_EXCEEDED",
                    "details": json.dumps(exc.details) if exc.details else "{}"
                }
            )
        
        # Si es un error de Developer Agent custom, devolverlo
        if isinstance(exc, DeveloperAgentException):
            logging.error(f"[DeveloperAgent] Agent error: {exc.message} ({exc.error_code})")
            return AgentRunOutput(
                success=False,
                summary="Error en el procesamiento",
                artifacts={},
                logs={
                    "error": exc.message,
                    "error_code": exc.error_code,
                    "error_type": exc.error_code,  # Para el frontend
                    "details": json.dumps(exc.details) if exc.details else "{}"
                }
            )
        
        # Para otros errores, re-lanzar
        raise
    finally:
        set_progress_emitter(None)
    
    summary = result.get("summary") or "Executed developer agent workflow"
    artifacts = result.get("artifacts", {})
    logs = result.get("logs", {})
    success = bool(result.get("success", False))
    
    logging.info(f"✅ [DeveloperAgent] RETURNING RESPONSE | success={success} | logs_keys={list(logs.keys())} | has_error={'error' in logs}")
    
    return AgentRunOutput(
        success=success,
        summary=summary,
        artifacts=artifacts,
        logs=logs
    )
