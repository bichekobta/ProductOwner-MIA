"""REST API entrypoint for the IA-Factory core application.

This is the main API gateway that proxies requests to internal services:
- Orchestrator (8100): Sessions, dispatch, SSE
- Storage (8206): Artifacts, documents
- LLM Gateway (8080): Chat completions (internal)
"""

from __future__ import annotations

import os
from typing import Any, Literal

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy

    debug_port = int(os.getenv("DEBUGPY_PORT", "5684"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [REST-API] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

import asyncio
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
from urllib.parse import urlparse

# Add shared libraries to path (if not already there)
if "/app/shared" not in sys.path:
    sys.path.append("/app/shared")

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from minio import Minio
from minio.error import S3Error

# Structured logging (Fase 9)
from logging_config import setup_logging
from prometheus_client import generate_latest
from pydantic import BaseModel, Field

# Import metrics middleware
from app.middleware.metrics import MetricsMiddleware

# Import auth router
from app.routes import auth
from libs.messaging.bus import Message, MessageBus

# Import document processor
from app.document_processor import DocumentProcessor

logger = setup_logging(
    service_name="rest-api",
    level=os.getenv("LOG_LEVEL", "INFO"),
    environment=os.getenv("ENVIRONMENT", "development"),
)

API_VERSION = "v1"
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8100")
STORAGE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")
OWNER_AGENT_URL = os.getenv("OWNER_AGENT_URL", "http://owner-agent:8201")
ARCHITECT_AGENT_URL = os.getenv("ARCHITECT_AGENT_URL", "http://architect-agent:8200")
DEVELOPER_AGENT_URL = os.getenv("DEVELOPER_AGENT_URL", "http://developer-agent:8202")
CREDENTIALS_VAULT_URL = os.getenv(
    "CREDENTIALS_VAULT_URL", "http://credentials-vault-service:8210"
)
CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(
    ","
)

# MinIO configuration
MINIO_ENDPOINT_ENV = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
parsed_minio_endpoint = urlparse(MINIO_ENDPOINT_ENV if "://" in MINIO_ENDPOINT_ENV else f"http://{MINIO_ENDPOINT_ENV}")
minio_endpoint_host = parsed_minio_endpoint.netloc or parsed_minio_endpoint.path or parsed_minio_endpoint.hostname
if parsed_minio_endpoint.port and ":" not in minio_endpoint_host:
    minio_endpoint_host = f"{parsed_minio_endpoint.hostname}:{parsed_minio_endpoint.port}"
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
minio_secure_override = os.getenv("MINIO_SECURE")
minio_secure_default = parsed_minio_endpoint.scheme == "https"
MINIO_SECURE = minio_secure_override.lower() == "true" if minio_secure_override else minio_secure_default
MINIO_BUCKET_PREFIX = os.getenv("MINIO_BUCKET_PREFIX", "proj-")

# Initialize MinIO client
minio_client = Minio(
    minio_endpoint_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
)


class TaskRequest(BaseModel):
    """Payload received from frontend or external integrations."""

    task_type: Literal["architecture", "ownership", "development"]
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None


class TaskResponse(BaseModel):
    """Minimum response contract shared with clients."""

    task_id: str
    status: Literal["accepted", "rejected"]
    detail: str | None = None


def get_message_bus() -> MessageBus:
    """Provide a message bus placeholder until broker integration exists."""

    return MessageBus()


_architect_queues: dict[str, asyncio.Queue] = {}
_developer_queues: dict[str, asyncio.Queue] = {}


def _get_queue(agent: str, key: str) -> asyncio.Queue:
    queues = _architect_queues if agent == "architect" else _developer_queues
    if key not in queues:
        queues[key] = asyncio.Queue()
    return queues[key]


def create_app() -> FastAPI:
    """Configure the FastAPI application."""

    app = FastAPI(title="IA-Factory REST API", version=API_VERSION)

    # Add metrics middleware (before CORS)
    app.add_middleware(MetricsMiddleware)

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    logger.info(
        "REST API initialized",
        extra={"cors_origins": CORS_ALLOWED_ORIGINS, "version": API_VERSION},
    )

    # Include auth router
    app.include_router(auth.router)

    @app.get("/healthz")
    async def healthcheck() -> dict[str, str]:
        """Readiness probe consumed by container orchestrators."""
        return {"status": "ok", "orchestrator": ORCHESTRATOR_URL}

    @app.get("/metrics")
    async def metrics():
        """Prometheus metrics endpoint."""
        return Response(content=generate_latest(), media_type="text/plain")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        """Detailed health check including dependencies."""
        health_status = {
            "status": "healthy",
            "timestamp": asyncio.get_event_loop().time(),
            "service": "rest-api",
            "version": API_VERSION,
            "dependencies_ready": True,
        }

        # Check Orchestrator
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(f"{ORCHESTRATOR_URL}/healthz")
                health_status["orchestrator"] = (
                    "healthy" if resp.status_code == 200 else "degraded"
                )
        except Exception:
            health_status["orchestrator"] = "unavailable"
            health_status["dependencies_ready"] = False

        return health_status

    @app.post(f"/{API_VERSION}/tasks", response_model=TaskResponse)
    async def submit_task(
        request: TaskRequest,
        bus: MessageBus = Depends(get_message_bus),
    ) -> TaskResponse:
        """Accept a task request and forward it to the orchestrator queue."""

        # TODO: replace with orchestrator HTTP call. Message bus keeps interface testable.
        message = Message(type="task.submitted", payload=request.model_dump())
        bus.publish(message)
        task_id = request.correlation_id or "task-placeholder"
        return TaskResponse(task_id=task_id, status="accepted")

    @app.post("/internal/events")
    async def ingest_event(req: Request) -> dict[str, str]:
        body = await req.json()
        agent = body.get("agent")
        event = body.get("event")
        data = body.get("data", {})
        key = data.get("session_id") or body.get("thread_id") or "default"
        queue = _get_queue(agent, key)
        payload = {"agent": agent, "event": event, "data": data}
        await queue.put(payload)
        return {"status": "ok"}

    async def _sse_generator(agent: str, key: str):
        queue = _get_queue(agent, key)
        try:
            while True:
                item = await queue.get()
                yield f"event: {item['event']}\n".encode()
                yield f"data: {json.dumps(item)}\n\n".encode()
        except asyncio.CancelledError:
            return

    @app.get(f"/{API_VERSION}/architect/stream")
    async def architect_stream(session_id: str) -> StreamingResponse:
        return StreamingResponse(
            _sse_generator("architect", session_id),
            media_type="text/event-stream",
        )

    @app.get(f"/{API_VERSION}/developer/stream")
    async def developer_stream(thread_id: str) -> StreamingResponse:
        return StreamingResponse(
            _sse_generator("developer", thread_id),
            media_type="text/event-stream",
        )

    # ============================================================================
    # NEW PROXY ENDPOINTS (Plan Day 2 - REST API)
    # ============================================================================

    @app.post(f"/{API_VERSION}/sessions")
    async def create_session(request: Request) -> dict[str, Any]:
        """Proxy to Orchestrator: Create project session."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(f"{ORCHESTRATOR_URL}/v1/sessions", json=body)
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/sessions")
    async def list_sessions() -> dict[str, Any]:
        """Proxy to Orchestrator: List all sessions."""
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/v1/sessions")
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/sessions/projects/list")
    async def list_projects(user_id: str | None = Query(None)) -> dict[str, Any]:
        """Proxy to Orchestrator: List projects from storage service."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            params = {}
            if user_id:
                params["user_id"] = user_id
            response = await client.get(
                f"{ORCHESTRATOR_URL}/v1/sessions/projects/list", params=params
            )
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/sessions/{{session_id}}")
    async def get_session(session_id: str) -> dict[str, Any]:
        """Proxy to Orchestrator: Get session details."""
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/v1/sessions/{session_id}")
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/sessions/{{session_id}}/context")
    async def update_session_context(
        session_id: str, request: Request
    ) -> dict[str, Any]:
        """Proxy to Orchestrator: Update session context."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{ORCHESTRATOR_URL}/v1/sessions/{session_id}/context", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.patch(f"/{API_VERSION}/sessions/{{session_id}}")
    async def update_session_status(
        session_id: str, request: Request
    ) -> dict[str, Any]:
        """Proxy to Orchestrator: Update session status (for archiving)."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.patch(
                f"{ORCHESTRATOR_URL}/v1/sessions/{session_id}", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.delete(f"/{API_VERSION}/sessions/{{session_id}}")
    async def delete_session(session_id: str) -> dict[str, Any]:
        """Proxy to Orchestrator: Delete session permanently."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(
                f"{ORCHESTRATOR_URL}/v1/sessions/{session_id}"
            )
            response.raise_for_status()
            return response.json()

    @app.post(f"/{API_VERSION}/orchestrator/message/upload")
    async def send_message_with_upload(request: Request) -> dict[str, Any]:
        """Proxy to Orchestrator: Send message with file uploads."""
        form = await request.form()

        # Extended timeout for file uploads (5 minutes)
        timeout = httpx.Timeout(connect=10.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            # Build multipart form data
            files = []
            data = {}

            for key, value in form.multi_items():
                if hasattr(value, "read"):
                    # It's a file - read content and prepare for upload
                    content = await value.read()
                    files.append((key, (value.filename, content, value.content_type)))
                else:
                    # It's form data
                    data[key] = value

            response = await client.post(
                f"{ORCHESTRATOR_URL}/v1/orchestrator/message/upload",
                files=files,
                data=data,
            )
            response.raise_for_status()
            return response.json()

    @app.post(f"/{API_VERSION}/orchestrator/message")
    async def send_message(request: Request) -> dict[str, Any]:
        """Proxy to Orchestrator: Send message to agent."""
        body = await request.json()

        # Timeout aumentado a 180s (3 min) para dar tiempo a PMO y otros agentes
        # que pueden hacer múltiples llamadas al LLM
        timeout = httpx.Timeout(connect=10.0, read=180.0, write=30.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/v1/orchestrator/message", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/orchestrator/stream")
    async def orchestrator_stream(session_id: str) -> StreamingResponse:
        """Proxy SSE stream from Orchestrator."""

        async def sse_proxy():
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "GET",
                    f"{ORCHESTRATOR_URL}/v1/orchestrator/stream",
                    params={"session_id": session_id},
                    headers={"Accept": "text/event-stream"},
                ) as response:
                    if response.status_code != 200:
                        body = await response.aread()
                        detail = body.decode() if body else "Orchestrator stream error"
                        raise HTTPException(
                            status_code=response.status_code, detail=detail
                        )

                    async for chunk in response.aiter_bytes():
                        yield chunk

        return StreamingResponse(
            sse_proxy(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get(f"/{API_VERSION}/artifacts/{{session_id}}")
    async def get_artifacts(session_id: str) -> StreamingResponse:
        """Proxy to Storage: Download artifacts as ZIP."""
        # TODO: Implement when Storage has ZIP endpoint
        # For now, proxy to interactions
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/lc/interactions/{session_id}"
            )
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # OWNER AGENT PROXY ENDPOINTS
    # ============================================================================

    @app.post(f"/{API_VERSION}/owner/conversation")
    async def owner_conversation(request: Request) -> dict[str, Any]:
        """Proxy to Owner Agent: Send conversation message."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{OWNER_AGENT_URL}/v1/conversation", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.post(f"/{API_VERSION}/owner/upload-documents")
    async def owner_upload_documents(request: Request) -> dict[str, Any]:
        """Proxy to Owner Agent: Upload documents."""
        # Note: This handles multipart/form-data
        form = await request.form()

        async with httpx.AsyncClient(timeout=300.0) as client:
            files = {}
            data = {}

            # Separate files from form data
            for key, value in form.items():
                if hasattr(value, "read"):
                    # It's a file
                    files[key] = (value.filename, value.file, value.content_type)
                else:
                    # It's form data (like session_id)
                    data[key] = value

            response = await client.post(
                f"{OWNER_AGENT_URL}/v1/upload-documents", files=files, data=data
            )
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/owner/export-requirements")
    async def owner_export_requirements(session_id: str) -> StreamingResponse:
        """Proxy to Owner Agent: Export requirements as markdown."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{OWNER_AGENT_URL}/v1/export-requirements",
                params={"session_id": session_id},
            )
            response.raise_for_status()

            return StreamingResponse(
                iter([response.content]),
                media_type="text/markdown",
                headers={
                    "Content-Disposition": f"attachment; filename=requirements_{session_id}.md"
                },
            )

    @app.get(f"/{API_VERSION}/owner/preview-stories")
    async def owner_preview_stories(session_id: str) -> dict[str, Any]:
        """Proxy to Owner Agent: Preview user stories."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{OWNER_AGENT_URL}/v1/preview-stories",
                params={"session_id": session_id},
            )
            response.raise_for_status()
            return response.json()

    @app.post(f"/{API_VERSION}/owner/update-requirement")
    async def owner_update_requirement(request: Request) -> dict[str, Any]:
        """Proxy to Owner Agent: Update specific requirement."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{OWNER_AGENT_URL}/v1/update-requirement", json=body
            )
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # ARCHITECT AGENT PROXY ENDPOINTS
    # ============================================================================

    @app.post(f"/{API_VERSION}/architect/execute")
    async def architect_execute(request: Request) -> dict[str, Any]:
        """Proxy to Architect Agent: Execute architecture design."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(f"{ARCHITECT_AGENT_URL}/v1/execute", json=body)
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/architect/health")
    async def architect_health() -> dict[str, Any]:
        """Proxy to Architect Agent: Health check."""
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{ARCHITECT_AGENT_URL}/healthz")
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # DEVELOPER AGENT PROXY ENDPOINTS
    # ============================================================================

    @app.post(f"/{API_VERSION}/developer/run")
    async def developer_run(request: Request) -> dict[str, Any]:
        """Proxy to Developer Agent: Execute development task."""
        body = await request.json()

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(f"{DEVELOPER_AGENT_URL}/v1/run", json=body)
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/developer/health")
    async def developer_health() -> dict[str, Any]:
        """Proxy to Developer Agent: Health check."""
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{DEVELOPER_AGENT_URL}/healthz")
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # DISPATCH ENDPOINT (Proxy to Orchestrator)
    # ============================================================================

    @app.post(f"/{API_VERSION}/dispatch")
    async def dispatch_task(request: Request) -> dict[str, Any]:
        """
        Proxy to Orchestrator: Dispatch task to appropriate agent.

        Main entry point for task dispatch from frontend/external systems.

        Supports two payload formats:

        1. Standard TaskRequest format:
        {
            "task_type": "ownership" | "architecture" | "development",
            "payload": {...},
            "session_id": "...",
            "correlation_id": "..."
        }

        2. Simplified user message format:
        {
            "session_id": "...",
            "user_message": "...",
            "task_type": "ownership"
        }
        """
        body = await request.json()

        # Convert simplified format to standard TaskRequest if needed
        if "user_message" in body:
            task_request = {
                "task_type": body.get("task_type", "ownership"),
                "payload": {
                    "message": body["user_message"],
                    "session_id": body.get("session_id"),
                },
                "session_id": body.get("session_id"),
                "correlation_id": body.get("correlation_id"),
            }
        else:
            task_request = body

        # Proxy to Orchestrator
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/v1/dispatch", json=task_request
            )
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # CONVERSATION HISTORY ENDPOINT
    # ============================================================================

    @app.get(f"/{API_VERSION}/conversations/{{conversation_id}}/messages")
    async def get_conversation_history(conversation_id: str) -> list[dict[str, Any]]:
        """
        Obtener historial de mensajes de una conversación.

        Args:
            conversation_id: ID de la conversación (session_id)

        Returns:
            Lista de mensajes ordenados cronológicamente
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/conversations/{conversation_id}/messages"
            )
            if response.status_code == 404:
                # Si no existe, retornar array vacío
                return []
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # PROJECTS ENDPOINTS (Proxy to Storage Service)
    # ============================================================================

    @app.get(f"/{API_VERSION}/projects")
    async def list_projects() -> list[dict[str, Any]]:
        """Proxy to Storage Service: List all projects."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{STORAGE_URL}/v1/projects")
            response.raise_for_status()
            return response.json()

    @app.post(f"/{API_VERSION}/projects")
    async def create_project(request: Request) -> dict[str, Any]:
        """
        Create a new project with optional document attachments.

        Supports two formats:
        1. JSON: {"name": "...", "code": "...", "created_by": "..."}
        2. Multipart/form-data: name, code, created_by + files[]
        """
        try:
            content_type = request.headers.get("content-type", "")

            # Check if this is a multipart/form-data request (with files)
            if content_type.startswith("multipart/form-data"):
                form = await request.form()

                # Extract project data from form
                project_data = {
                    "name": form.get("name"),
                    "code": form.get("code"),
                    "description": form.get("description"),  # Agregar descripción
                    "created_by": form.get("created_by"),
                }

                # Create project in Storage Service first (to get project_id)
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(f"{STORAGE_URL}/v1/projects", json=project_data)
                    response.raise_for_status()
                    project_response = response.json()

                project_id = project_response.get("id")
                if not project_id:
                    logger.error("Project created but no ID returned")
                    return project_response

                # Extract and upload attached files to MinIO
                attached_files = []
                for key, value in form.multi_items():
                    if hasattr(value, "read") and key == "files":
                        # It's a file
                        content = await value.read()
                        file_info = {
                            "filename": value.filename,
                            "content_type": value.content_type,
                            "size": len(content),
                            "content": content,  # Store content for later processing
                        }
                        attached_files.append(file_info)

                        logger.info(
                            "Project file attachment received",
                            extra={
                                "filename": value.filename,
                                "content_type": value.content_type,
                                "size_bytes": len(content),
                            }
                        )

                        # Upload file to MinIO
                        try:
                            # Bucket name: proj-{project_id}
                            bucket_name = f"{MINIO_BUCKET_PREFIX}{project_id}"

                            # Ensure bucket exists
                            if not minio_client.bucket_exists(bucket_name):
                                minio_client.make_bucket(bucket_name)
                                logger.info(f"Created MinIO bucket: {bucket_name}")

                            # Generate storage key: {project_id}/files/{timestamp}-{filename}
                            timestamp = int(time.time() * 1000)  # milliseconds
                            # AGGRESSIVE filename sanitization: only keep ASCII alphanumeric, dots, hyphens
                            # Remove ALL non-ASCII characters first
                            filename_ascii = value.filename.encode('ASCII', 'ignore').decode('ASCII')
                            # Keep ONLY: a-z A-Z 0-9 . - _
                            safe_filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename_ascii)
                            # Remove consecutive underscores
                            safe_filename = re.sub(r'_+', '_', safe_filename)
                            # Remove leading/trailing underscores
                            safe_filename = safe_filename.strip('_')
                            storage_key = f"{project_id}/files/{timestamp}-{safe_filename}"

                            # Generate SHA256 hash
                            sha256_hash = hashlib.sha256(content).hexdigest()

                            # Metadata - IMPORTANT: Use ONLY sanitized/ASCII values to avoid S3 signature issues
                            metadata = {
                                "x-amz-meta-project-id": project_id,
                                "x-amz-meta-sha256": sha256_hash,
                                "x-amz-meta-filename": safe_filename,  # Use sanitized filename
                                "x-amz-meta-content-type": value.content_type or "application/octet-stream",
                            }

                            # Upload to MinIO
                            data_stream = io.BytesIO(content)
                            minio_client.put_object(
                                bucket_name,
                                storage_key,
                                data_stream,
                                len(content),
                                content_type=value.content_type or "application/octet-stream",
                                metadata=metadata,
                            )

                            logger.info(
                                "File uploaded to MinIO",
                                extra={
                                    "project_id": project_id,
                                    "bucket": bucket_name,
                                    "storage_key": storage_key,
                                    "filename": value.filename,
                                    "size_bytes": len(content),
                                    "sha256": sha256_hash,
                                }
                            )

                            # Store file info with storage details
                            file_info["storage_key"] = storage_key
                            file_info["bucket"] = bucket_name
                            file_info["sha256"] = sha256_hash

                        except S3Error as exc:
                            logger.error(
                                f"Failed to upload file to MinIO: {exc}",
                                extra={
                                    "project_id": project_id,
                                    "filename": value.filename,
                                    "error": str(exc),
                                }
                            )
                            # Continue with other files even if one fails
                            file_info["upload_error"] = str(exc)

                # Process documents: extract text, chunk, vectorize, and index in Qdrant
                if attached_files:
                    logger.info(
                        "Starting document processing | project=%s | num_files=%d",
                        project_id,
                        len(attached_files),
                    )

                    # Initialize document processor
                    doc_processor = DocumentProcessor()

                    # Process each file
                    processing_results = []
                    for file_info in attached_files:
                        # Skip files that failed to upload
                        if "upload_error" in file_info:
                            processing_results.append({
                                "filename": file_info["filename"],
                                "success": False,
                                "error": file_info["upload_error"],
                            })
                            continue

                        try:
                            # Get file content from memory (already read during upload)
                            file_content = file_info.get("content")

                            if not file_content:
                                logger.warning(
                                    "Could not retrieve file content for processing | file=%s",
                                    file_info["filename"],
                                )
                                processing_results.append({
                                    "filename": file_info["filename"],
                                    "success": False,
                                    "error": "Could not retrieve file content",
                                })
                                continue

                            # Process the document
                            result = await doc_processor.process_document(
                                project_id=project_id,
                                file_content=file_content,
                                filename=file_info["filename"],
                                content_type=file_info["content_type"],
                                storage_key=file_info.get("storage_key", ""),
                            )

                            processing_results.append(result)

                            logger.info(
                                "Document processed | project=%s | file=%s | success=%s",
                                project_id,
                                file_info["filename"],
                                result.get("success"),
                            )

                        except Exception as exc:
                            logger.error(
                                "Error processing document | project=%s | file=%s | error=%s",
                                project_id,
                                file_info["filename"],
                                exc,
                            )
                            processing_results.append({
                                "filename": file_info["filename"],
                                "success": False,
                                "error": str(exc),
                            })

                    # Close document processor
                    await doc_processor.close()

                    # Add processing results to response
                    project_response["documents_processed"] = processing_results
                    project_response["documents_count"] = len([r for r in processing_results if r.get("success")])

                # Process project description if provided
                description = project_data.get("description")
                if description and description.strip():
                    logger.info(
                        "Processing project description | project=%s | description_length=%d",
                        project_id,
                        len(description),
                    )

                    try:
                        # Initialize document processor
                        doc_processor = DocumentProcessor()

                        # Convert description to bytes
                        description_bytes = description.encode('utf-8')

                        # Process the description as a "document"
                        result = await doc_processor.process_document(
                            project_id=project_id,
                            file_content=description_bytes,
                            filename="project_description.txt",
                            content_type="text/plain",
                            storage_key=f"{project_id}/metadata/description",
                        )

                        await doc_processor.close()

                        logger.info(
                            "Project description vectorized | project=%s | success=%s | chunks=%d",
                            project_id,
                            result.get("success"),
                            result.get("chunks_created", 0),
                        )

                        project_response["description_vectorized"] = result.get("success", False)

                    except Exception as exc:
                        logger.error(
                            "Error vectorizing project description | project=%s | error=%s",
                            project_id,
                            exc,
                        )
                        project_response["description_vectorized"] = False

                if attached_files:
                    logger.info(
                        "Project created with document attachments",
                        extra={
                            "project_id": project_id,
                            "project_name": project_data.get("name"),
                            "num_files": len(attached_files),
                            "files": [f["filename"] for f in attached_files],
                        }
                    )

                return project_response
            else:
                # Standard JSON request (no files)
                body = await request.json()
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(f"{STORAGE_URL}/v1/projects", json=body)
                    response.raise_for_status()
                    project_response = response.json()

                # Process project description if provided (JSON request)
                project_id = project_response.get("id")
                description = body.get("description")

                if project_id and description and description.strip():
                    logger.info(
                        "Processing project description (JSON) | project=%s | description_length=%d",
                        project_id,
                        len(description),
                    )

                    try:
                        # Initialize document processor
                        doc_processor = DocumentProcessor()

                        # Convert description to bytes
                        description_bytes = description.encode('utf-8')

                        # Process the description as a "document"
                        result = await doc_processor.process_document(
                            project_id=project_id,
                            file_content=description_bytes,
                            filename="project_description.txt",
                            content_type="text/plain",
                            storage_key=f"{project_id}/metadata/description",
                        )

                        await doc_processor.close()

                        logger.info(
                            "Project description vectorized (JSON) | project=%s | success=%s | chunks=%d",
                            project_id,
                            result.get("success"),
                            result.get("chunks_created", 0),
                        )

                        project_response["description_vectorized"] = result.get("success", False)

                    except Exception as exc:
                        logger.error(
                            "Error vectorizing project description (JSON) | project=%s | error=%s",
                            project_id,
                            exc,
                        )
                        project_response["description_vectorized"] = False

                return project_response
        
        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error creating project: {e.response.status_code} - {e.response.text}",
                exc_info=True
            )
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"Storage service error: {e.response.text[:200]}"
            )
        except httpx.HTTPError as e:
            logger.error(f"Network error creating project: {e}", exc_info=True)
            raise HTTPException(
                status_code=503,
                detail=f"Service unavailable: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Unexpected error creating project: {e}", exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Internal server error: {str(e)}"
            )

    @app.get(f"/{API_VERSION}/projects/{{project_id}}/conversations")
    async def list_project_conversations(
        project_id: str,
        agent: str | None = Query(default=None, description="Filter by agent")
    ) -> list[dict[str, Any]]:
        """
        List all conversations for a project.
        
        Args:
            project_id: Project identifier
            agent: Optional agent filter (pm, architect, developer)
        
        Returns:
            List of conversations for the project
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"{STORAGE_URL}/v1/projects/{project_id}/conversations"
            params = {}
            if agent:
                params["agent"] = agent
            response = await client.get(url, params=params)
            if response.status_code == 404:
                return []
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/projects/{{project_id}}")
    async def get_project(project_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get project by ID."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{STORAGE_URL}/v1/projects/{project_id}")
            response.raise_for_status()
            return response.json()

    @app.patch(f"/{API_VERSION}/projects/{{project_id}}")
    async def update_project(project_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update project."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.patch(
                f"{STORAGE_URL}/v1/projects/{project_id}", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.delete(f"/{API_VERSION}/projects/{{project_id}}")
    async def delete_project(project_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Delete project."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(f"{STORAGE_URL}/v1/projects/{project_id}")
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/projects/{{project_id}}/backlog")
    async def get_project_backlog(project_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get backlog from project (persistent across sessions)."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/projects/{project_id}/backlog"
            )
            if response.status_code == 404:
                return {"backlog": None}
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/projects/{{project_id}}/backlog")
    async def update_project_backlog(project_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update backlog in project (persistent across sessions)."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{STORAGE_URL}/v1/projects/{project_id}/backlog",
                json=body,
            )
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/projects/{{project_id}}/diagrams")
    async def get_project_diagrams(project_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get diagrams from project (persistent across sessions)."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/projects/{project_id}/diagrams"
            )
            if response.status_code == 404:
                return {"diagrams": None}
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/projects/{{project_id}}/diagrams")
    async def update_project_diagrams(project_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update diagrams in project (persistent across sessions)."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{STORAGE_URL}/v1/projects/{project_id}/diagrams",
                json=body,
            )
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/projects/{{project_id}}/workspace")
    async def get_project_workspace(project_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get developer workspace from project (persistent across sessions)."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/projects/{project_id}/workspace"
            )
            if response.status_code == 404:
                return {"workspace": None}
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/projects/{{project_id}}/workspace")
    async def update_project_workspace(project_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update developer workspace in project (persistent across sessions)."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{STORAGE_URL}/v1/projects/{project_id}/workspace",
                json=body,
            )
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # PROJECT SESSIONS ENDPOINTS (Proxy to Storage Service)
    # ============================================================================

    @app.get(f"/{API_VERSION}/project-sessions/{{session_id}}/backlog")
    async def get_session_backlog(session_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get backlog from session context."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/project-sessions/{session_id}/backlog"
            )
            if response.status_code == 404:
                return {"backlog": None}
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/project-sessions/{{session_id}}/backlog")
    async def update_session_backlog(session_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update backlog in session context."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{STORAGE_URL}/v1/project-sessions/{session_id}/backlog",
                json=body,
            )
            if response.status_code == 404:
                raise HTTPException(status_code=404, detail="Session not found")
            response.raise_for_status()
            return response.json()

    @app.get(f"/{API_VERSION}/project-sessions/{{session_id}}/diagrams")
    async def get_session_diagrams(session_id: str) -> dict[str, Any]:
        """Proxy to Storage Service: Get diagrams metadata from session context."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{STORAGE_URL}/v1/project-sessions/{session_id}/diagrams"
            )
            if response.status_code == 404:
                return {"diagrams": None}
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/project-sessions/{{session_id}}/diagrams")
    async def update_session_diagrams(session_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Storage Service: Update diagrams metadata in session context."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{STORAGE_URL}/v1/project-sessions/{session_id}/diagrams",
                json=body,
            )
            if response.status_code == 404:
                raise HTTPException(status_code=404, detail="Session not found")
            response.raise_for_status()
            return response.json()

    # ============================================================================
    # CREDENTIALS ENDPOINTS (Proxy to Credentials Vault Service)
    # ============================================================================

    @app.get(f"/{API_VERSION}/credentials")
    async def list_credentials(
        project_id: str | None = Query(None, description="Filter by project ID"),
        user_id: str | None = Query(None, description="Filter by user ID"),
        type: str | None = Query(None, description="Filter by credential type"),
        is_active: bool | None = Query(None, description="Filter by active status"),
    ) -> dict[str, Any]:
        """Proxy to Credentials Vault Service: List credentials with optional filters."""
        params = {}
        if project_id:
            params["project_id"] = project_id
        if user_id:
            params["user_id"] = user_id
        if type:
            params["type"] = type
        if is_active is not None:
            params["is_active"] = is_active

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{CREDENTIALS_VAULT_URL}/v1/credentials", params=params
            )
            response.raise_for_status()
            backend_response = response.json()

            # Transform backend response to frontend format
            # Backend returns: {credentials: [{id, name, credential_type, ...}], total: N}
            # Frontend expects: {credentials: [{id, name, type, credentials: {}, ...}], total: N}
            if "credentials" in backend_response:
                transformed_credentials = []
                for cred in backend_response["credentials"]:
                    transformed_cred = {
                        "id": str(cred.get("id")),
                        "name": cred.get("name"),
                        "type": cred.get("credential_type"),
                        "credentials": {},  # Empty - sensitive values not returned
                        "is_active": cred.get("is_active", True),
                        "created_at": cred.get("created_at"),
                        "updated_at": cred.get("updated_at"),
                    }
                    # Add optional fields
                    if "project_id" in cred:
                        transformed_cred["project_id"] = cred["project_id"]
                    if "user_id" in cred:
                        transformed_cred["user_id"] = cred["user_id"]
                    if "description" in cred:
                        transformed_cred["description"] = cred["description"]
                    if "expires_at" in cred:
                        transformed_cred["expires_at"] = cred["expires_at"]
                    if "metadata" in cred:
                        transformed_cred["metadata"] = cred["metadata"]
                    transformed_credentials.append(transformed_cred)

                return {
                    "credentials": transformed_credentials,
                    "total": backend_response.get(
                        "total", len(transformed_credentials)
                    ),
                }
            else:
                # If backend returns array directly (legacy format)
                transformed_credentials = []
                for cred in (
                    backend_response if isinstance(backend_response, list) else []
                ):
                    transformed_cred = {
                        "id": str(cred.get("id")),
                        "name": cred.get("name"),
                        "type": cred.get("credential_type"),
                        "credentials": {},
                        "is_active": cred.get("is_active", True),
                        "created_at": cred.get("created_at"),
                        "updated_at": cred.get("updated_at"),
                    }
                    transformed_credentials.append(transformed_cred)
                return transformed_credentials

    @app.post(f"/{API_VERSION}/credentials")
    async def create_credential(request: Request) -> dict[str, Any]:
        """Proxy to Credentials Vault Service: Create a new credential."""
        body = await request.json()

        try:
            # Transform frontend format to backend format
            # Frontend sends: {name, type, credentials: {...}, is_active}
            # Backend expects: {name, credential_type, username, api_token, personal_token, url, ...}
            transformed_body: dict[str, Any] = {
                "name": body.get("name"),
                "credential_type": body.get("type") or body.get("credential_type"),
            }

            # Validate required fields
            if not transformed_body.get("name"):
                raise HTTPException(status_code=400, detail="Field 'name' is required")
            if not transformed_body.get("credential_type"):
                raise HTTPException(
                    status_code=400,
                    detail="Field 'type' or 'credential_type' is required",
                )

            # Extract credentials from nested object if present
            credentials = body.get("credentials", {})
            if credentials:
                # Map frontend credential fields to backend fields
                # Priority: credentials object > top-level body
                if "token" in credentials:
                    transformed_body["personal_token"] = credentials["token"]
                if "api_token" in credentials:
                    transformed_body["api_token"] = credentials["api_token"]
                if "username" in credentials:
                    transformed_body["username"] = credentials["username"]
                if "url" in credentials:
                    transformed_body["url"] = credentials["url"]
                if "personal_token" in credentials:
                    transformed_body["personal_token"] = credentials["personal_token"]

            # Copy other fields directly if they exist (top-level takes precedence if already set)
            for field in [
                "project_id",
                "user_id",
                "description",
                "url",
                "username",
                "api_token",
                "personal_token",
                "oauth_client_id",
                "oauth_client_secret",
                "oauth_access_token",
                "oauth_cloud_id",
                "oauth_scope",
                "metadata",
                "expires_at",
            ]:
                if field in body and field not in transformed_body:
                    transformed_body[field] = body[field]

            # Log transformed body for debugging (without sensitive data)
            logger.debug(
                "Creating credential",
                extra={
                    "credential_type": transformed_body.get("credential_type"),
                    "has_token": bool(
                        transformed_body.get("api_token")
                        or transformed_body.get("personal_token")
                    ),
                    "has_username": bool(transformed_body.get("username")),
                    "has_url": bool(transformed_body.get("url")),
                },
            )

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{CREDENTIALS_VAULT_URL}/v1/credentials", json=transformed_body
                )

                # Get error details if request failed
                if not response.is_success:
                    error_detail = "Unknown error"
                    try:
                        error_data = response.json()
                        error_detail = error_data.get("detail", str(response.text))
                    except Exception:
                        error_detail = response.text or f"HTTP {response.status_code}"

                    logger.error(
                        "Failed to create credential",
                        extra={
                            "status_code": response.status_code,
                            "error_detail": error_detail,
                            "credential_type": transformed_body.get("credential_type"),
                        },
                    )

                    raise HTTPException(
                        status_code=response.status_code, detail=error_detail
                    )

                backend_response = response.json()

                # Transform backend response to frontend format
                # Backend returns: {id, name, credential_type, ...}
                # Frontend expects: {id, name, type, credentials: {}, ...}
                frontend_response = {
                    "id": str(backend_response.get("id")),
                    "name": backend_response.get("name"),
                    "type": backend_response.get("credential_type"),
                    "credentials": {},  # Empty - sensitive values not returned
                    "is_active": backend_response.get("is_active", True),
                    "created_at": backend_response.get("created_at"),
                    "updated_at": backend_response.get("updated_at"),
                }

                # Add optional fields if present
                if "project_id" in backend_response:
                    frontend_response["project_id"] = backend_response["project_id"]
                if "user_id" in backend_response:
                    frontend_response["user_id"] = backend_response["user_id"]
                if "description" in backend_response:
                    frontend_response["description"] = backend_response["description"]
                if "expires_at" in backend_response:
                    frontend_response["expires_at"] = backend_response["expires_at"]
                if "metadata" in backend_response:
                    frontend_response["metadata"] = backend_response["metadata"]

                return frontend_response

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error proxying credential creation: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

    @app.get(f"/{API_VERSION}/credentials/{{credential_id}}")
    async def get_credential(credential_id: str) -> dict[str, Any]:
        """Proxy to Credentials Vault Service: Get credential by ID."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{CREDENTIALS_VAULT_URL}/v1/credentials/{credential_id}"
            )
            response.raise_for_status()
            return response.json()

    @app.put(f"/{API_VERSION}/credentials/{{credential_id}}")
    async def update_credential(credential_id: str, request: Request) -> dict[str, Any]:
        """Proxy to Credentials Vault Service: Update credential."""
        body = await request.json()
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.put(
                f"{CREDENTIALS_VAULT_URL}/v1/credentials/{credential_id}", json=body
            )
            response.raise_for_status()
            return response.json()

    @app.delete(f"/{API_VERSION}/credentials/{{credential_id}}", status_code=204)
    async def delete_credential(credential_id: str):
        """Proxy to Credentials Vault Service: Delete credential."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(
                f"{CREDENTIALS_VAULT_URL}/v1/credentials/{credential_id}"
            )
            response.raise_for_status()
            # 204 No Content - no body to return
            return None

    return app


app = create_app()
