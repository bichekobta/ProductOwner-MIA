"""Health check router for developer agent."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthcheck() -> dict[str, str]:
    """Readiness probe verifying the agent is alive.
    
    Returns:
        dict: Status indicating the service is healthy
    """
    return {"status": "ok"}


@router.get("/health")
async def health() -> dict[str, str]:
    """Alternative health check endpoint for compatibility.
    
    Returns:
        dict: Status indicating the service is healthy
    """
    return {"status": "ok"}
