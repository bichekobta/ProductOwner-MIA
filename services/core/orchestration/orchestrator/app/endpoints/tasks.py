"""
Task dispatch endpoints - Simplified with service layer.

This maintains EXACT same behavior as original, but now delegates
business logic to DispatchService. NO functionality changes.

Original: 225 lines with all logic in endpoint
Refactored: ~60 lines, thin API layer over service

Week 1 Day 2: Extracted business logic to services/dispatch_service.py
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from ..dependencies import get_dispatch_service
from ..models import TaskRequest, TaskResponse
from ..services.dispatch_service import DispatchService

# Module logger
logger = logging.getLogger(__name__)

# Create router for task endpoints
router = APIRouter()


@router.post("/v1/dispatch", response_model=TaskResponse)
async def dispatch_task(
    request: TaskRequest,
    dispatch_service: DispatchService = Depends(get_dispatch_service),
) -> TaskResponse:
    """
    Dispatch task to appropriate agent with configuration and context.

    This endpoint is now SIMPLIFIED - all business logic is in DispatchService.
    MAINTAINS EXACT same behavior as original 225-line version.

    Week 1 Day 2: Refactored to use service layer pattern.

    Args:
        request: Task request with type, payload, correlation_id, session_id
        dispatch_service: Injected dispatch service (via dependency injection)

    Returns:
        TaskResponse with status, agent, result, and error information
    """
    logger.info(
        f"API: Received dispatch request - "
        f"Type: {request.task_type}, "
        f"Correlation: {request.correlation_id}, "
        f"Session: {request.session_id}"
    )

    # Delegate ALL business logic to service layer
    result = await dispatch_service.dispatch_task(
        task_type=request.task_type,
        payload=request.payload,
        correlation_id=request.correlation_id,
        session_id=request.session_id,
    )

    # Build response based on service result
    if result["success"]:
        return TaskResponse(
            status="completed",
            agent=result["agent"],
            detail=f"Task completed successfully by {result['agent']} agent",
            result=result["result"],
            correlation_id=result["task_id"],
        )
    else:
        return TaskResponse(
            status="failed",
            agent=result.get("agent", "unknown"),
            detail=f"Task failed: {result.get('error', 'Unknown error')}",
            error=result.get("error"),
            correlation_id=result["task_id"],
        )
