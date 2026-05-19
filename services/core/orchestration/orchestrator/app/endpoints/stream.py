"""SSE stream endpoint with in-memory session broadcast queues."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, Set

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from ..dependencies import get_session_manager
from ..session_manager import SessionManager

logger = logging.getLogger(__name__)
# Subir nivel a INFO para silenciar heartbeats DEBUG en producción
# Los heartbeats siguen siendo útiles en DEBUG pero no en producción normal
logger.setLevel(logging.INFO)

STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")

router = APIRouter(prefix="/v1/orchestrator", tags=["Stream"])

# Registry of active queues per session
_SESSION_STREAMS: Dict[str, Set[asyncio.Queue]] = {}
_HEARTBEAT_SECONDS = 25


def _system_event(session_id: str, event: str, status: str) -> Dict[str, Any]:
    # Use PMO alias so the frontend status map can track connectivity without errors.
    return {
        "agent": "pm",
        "event": event,
        "session_id": session_id,
        "timestamp": datetime.utcnow().isoformat(),
        "data": {
            "type": "status",
            "targetArea": "status",
            "status": status,
        },
    }


def _backlog_event(
    agent_key: str,
    session_id: str,
    backlog_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Crea un evento SSE para actualización del backlog.

    Args:
        agent_key: Agente que genera el evento (normalmente "owner")
        session_id: ID de la sesión
        backlog_data: Datos del backlog (épicas, historias, tareas, etc.)

    Returns:
        Diccionario con estructura de evento SSE para backlog
    """
    return {
        "agent": "pm",  # Usar alias PMO para frontend
        "event": "pm.backlog_update",
        "session_id": session_id,
        "timestamp": datetime.utcnow().isoformat(),
        "data": {
            "type": "backlog_update",
            "targetArea": "backlog",
            **backlog_data,
        },
    }


def publish_event(session_id: str, payload: Dict[str, Any]) -> None:
    """Publish a payload to all listeners of a session."""

    queues = _SESSION_STREAMS.get(session_id)
    if not queues:
        logger.warning(
            "🔴 [CRITICAL] No active listeners for session %s; dropping event %s | active_sessions=%s | trying_to_publish_agent=%s",
            session_id,
            payload.get("event"),
            list(_SESSION_STREAMS.keys()),
            payload.get("agent"),
        )
        return

    logger.debug(
        "✅ Publishing event to %d listeners | session=%s | event=%s | agent=%s",
        len(queues),
        session_id,
        payload.get("event"),
        payload.get("agent"),
    )

    # Deliver the same payload to all subscribers
    for queue in list(queues):
        try:
            queue.put_nowait(payload)
        except asyncio.QueueFull:  # pragma: no cover - defensive guard
            logger.warning(
                "Queue full while publishing event | session=%s | event=%s",
                session_id,
                payload.get("event"),
            )


async def _event_generator(session_id: str, project_id: str):
    """Generate SSE events for a session with proper error handling and keepalive."""
    queue: asyncio.Queue = asyncio.Queue()
    listeners = _SESSION_STREAMS.setdefault(session_id, set())
    listeners.add(queue)

    try:
        # Send initial connection event
        connected_event = _system_event(
            session_id, "orchestrator.connected", "connected"
        )
        yield f"data: {json.dumps(connected_event)}\n\n"

        logger.info(
            "✅ SSE stream started | session=%s | project_id=%s", session_id, project_id
        )

        # Recuperar y enviar backlog guardado del proyecto (persistente entre sesiones)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                backlog_response = await client.get(
                    f"{STORAGE_SERVICE_URL}/v1/projects/{project_id}/backlog"
                )
                if backlog_response.status_code == 200:
                    backlog_data = backlog_response.json()
                    backlog = backlog_data.get("backlog")

                    if backlog and isinstance(backlog, dict):
                        # Enviar el backlog guardado al frontend
                        backlog_event = _backlog_event("owner", session_id, backlog)
                        yield f"data: {json.dumps(backlog_event)}\n\n"

                        logger.info(
                            "[SSE Stream] Restored backlog from project storage | project_id=%s | session=%s | epics=%d | stories=%d | tasks=%d",
                            project_id,
                            session_id,
                            backlog.get("total_epics", 0),
                            backlog.get("total_stories", 0),
                            backlog.get("total_tasks", 0),
                        )
                    else:
                        logger.debug(
                            "No backlog data found in project | project_id=%s | session=%s",
                            project_id,
                            session_id,
                        )
                elif backlog_response.status_code == 404:
                    logger.debug(
                        "Project has no saved backlog yet | project_id=%s | session=%s",
                        project_id,
                        session_id,
                    )
                else:
                    logger.warning(
                        "Failed to retrieve backlog | project_id=%s | session=%s | status=%d",
                        project_id,
                        session_id,
                        backlog_response.status_code,
                    )
        except httpx.HTTPError as exc:
            logger.warning(
                "Could not fetch backlog from storage service | project_id=%s | session=%s | error=%s",
                project_id,
                session_id,
                str(exc),
            )
        except Exception as exc:
            logger.error(
                "Unexpected error fetching backlog | project_id=%s | session=%s | error=%s",
                project_id,
                session_id,
                str(exc),
                exc_info=True,
            )

        # Recuperar y enviar diagramas guardados del proyecto (persistente entre sesiones)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                diagrams_response = await client.get(
                    f"{STORAGE_SERVICE_URL}/v1/projects/{project_id}/diagrams"
                )
                if diagrams_response.status_code == 200:
                    diagrams_data = diagrams_response.json()
                    diagrams = diagrams_data.get("diagrams")

                    if diagrams and isinstance(diagrams, dict):
                        logger.info(
                            "[SSE Stream] Processing diagrams | project_id=%s | session=%s | keys=%s",
                            project_id,
                            session_id,
                            list(diagrams.keys()),
                        )

                        # Distinguir entre diagrama funcional (Owner) y diagramas de arquitectura (Architect)
                        has_functional = "functional" in diagrams
                        architect_diagram_keys = [k for k in diagrams.keys() if k not in ["functional", "metadata"]]

                        if has_functional:
                            # Diagrama funcional del Owner
                            owner_diagrams_event = {
                                "agent": "pm",
                                "event": "owner.diagram_ready",
                                "session_id": session_id,
                                "timestamp": datetime.utcnow().isoformat(),
                                "data": {
                                    "type": "diagrams",
                                    "targetArea": "diagrams",
                                    "diagrams": diagrams,
                                },
                            }
                            yield f"data: {json.dumps(owner_diagrams_event)}\n\n"
                            logger.info(
                                "[SSE Stream] ✅ Sent Owner functional diagram event | project_id=%s | session=%s",
                                project_id,
                                session_id,
                            )

                        # Si hay otros diagramas (arquitectura, componentes, etc.) enviarlos como Architect
                        if architect_diagram_keys:
                            diagrams_event = {
                                "agent": "architect",
                                "event": "architect.diagrams_ready",
                                "session_id": session_id,
                                "timestamp": datetime.utcnow().isoformat(),
                                "data": {
                                    "type": "diagrams_ready",
                                    "targetArea": "visual",
                                    "diagrams": diagrams,
                                },
                            }
                            yield f"data: {json.dumps(diagrams_event)}\n\n"
                            logger.info(
                                "[SSE Stream] ✅ Sent Architect diagrams event | project_id=%s | session=%s | diagrams=%s",
                                project_id,
                                session_id,
                                architect_diagram_keys,
                            )
                    else:
                        logger.debug(
                            "No diagrams data found in project | project_id=%s | session=%s",
                            project_id,
                            session_id,
                        )
                elif diagrams_response.status_code == 404:
                    logger.debug(
                        "Project has no saved diagrams yet | project_id=%s | session=%s",
                        project_id,
                        session_id,
                    )
                else:
                    logger.warning(
                        "Failed to retrieve diagrams | project_id=%s | session=%s | status=%d",
                        project_id,
                        session_id,
                        diagrams_response.status_code,
                    )
        except httpx.HTTPError as exc:
            logger.warning(
                "Could not fetch diagrams from storage service | project_id=%s | session=%s | error=%s",
                project_id,
                session_id,
                str(exc),
            )
        except Exception as exc:
            logger.error(
                "Unexpected error fetching diagrams | project_id=%s | session=%s | error=%s",
                project_id,
                session_id,
                str(exc),
                exc_info=True,
            )

        while True:
            try:
                # Wait for events with timeout for heartbeat
                payload = await asyncio.wait_for(
                    queue.get(), timeout=_HEARTBEAT_SECONDS
                )
            except asyncio.TimeoutError:
                # Send heartbeat to keep connection alive
                # Use "connected" instead of "alive" to match frontend AgentStatusType
                payload = _system_event(
                    session_id, "orchestrator.heartbeat", "connected"
                )
                logger.debug("💓 Heartbeat sent | session=%s", session_id)

            try:
                # Ensure payload is JSON serializable
                data = f"data: {json.dumps(payload)}\n\n"
                yield data
            except (TypeError, ValueError) as e:
                logger.error(
                    "Failed to serialize event | session=%s | error=%s", session_id, e
                )
                # Send error event instead
                error_event = _system_event(session_id, "orchestrator.error", "error")
                yield f"data: {json.dumps(error_event)}\n\n"
    except asyncio.CancelledError:
        logger.info("SSE client disconnected gracefully | session=%s", session_id)
        raise
    except GeneratorExit:
        logger.info("SSE generator closed | session=%s", session_id)
    except Exception as e:
        logger.error("SSE stream error | session=%s | error=%s", session_id, str(e))
        # Try to send error event before closing
        try:
            error_event = _system_event(session_id, "orchestrator.error", "error")
            yield f"data: {json.dumps(error_event)}\n\n"
        except Exception:
            pass
    finally:
        # Cleanup
        listeners.discard(queue)
        if not listeners:
            _SESSION_STREAMS.pop(session_id, None)
            logger.info("🧹 All listeners removed for session %s", session_id)


@router.get("/stream")
async def stream_session_events(
    session_id: str = Query(..., description="Session ID to stream events for"),
):
    """
    Expose a continuous SSE stream for the given session.

    This endpoint validates the session exists, then opens a persistent
    SSE connection that will send events and heartbeats to keep the connection alive.
    """

    session_manager: SessionManager = get_session_manager()

    # Validate session exists before opening stream
    try:
        session = await session_manager.get_session(session_id)
        logger.info(
            "✅ Session validated | session=%s | project=%s",
            session_id,
            session.project_name,
        )
    except Exception as exc:
        logger.error(
            "❌ Stream attempted for invalid session %s | error=%s",
            session_id,
            str(exc),
        )
        raise HTTPException(
            status_code=404, detail=f"Session not found: {session_id}"
        ) from exc

    logger.info(
        "🔌 Opening SSE stream | session=%s | project_id=%s",
        session_id,
        session.project_id,
    )

    return StreamingResponse(
        _event_generator(session_id, str(session.project_id)),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
            "Content-Type": "text/event-stream",
            "Transfer-Encoding": "chunked",
        },
    )


@router.post("/internal/emit")
async def emit_event_internal(payload: Dict[str, Any]) -> Dict[str, str]:
    """
    Internal endpoint to emit SSE events from external scripts.

    This endpoint allows scripts (like manual GitHub upload) to emit events
    to the frontend through the SSE stream.

    Expected payload:
    {
        "session_id": "session-123",
        "agent": "developer",
        "event": "developer.finalizer_completed",
        "timestamp": "2025-12-17T10:00:00",
        "data": { ... }
    }
    """
    try:
        session_id = payload.get("session_id")
        if not session_id:
            raise HTTPException(status_code=400, detail="session_id is required")

        # Add timestamp if not present
        if "timestamp" not in payload:
            payload["timestamp"] = datetime.utcnow().isoformat()

        # Publicar el evento en el stream SSE
        publish_event(session_id, payload)

        logger.info(
            "✅ Internal event emitted | session=%s | agent=%s | event=%s",
            session_id,
            payload.get("agent"),
            payload.get("event"),
        )

        return {"status": "success", "message": "Event emitted successfully"}

    except Exception as e:
        logger.error("Error emitting internal event: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


__all__ = ["router", "publish_event"]
