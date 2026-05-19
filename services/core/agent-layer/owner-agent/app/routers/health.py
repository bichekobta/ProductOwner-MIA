"""Health check endpoints."""

from fastapi import APIRouter

from ..services.state_management import _CONVERSATIONS

router = APIRouter()


@router.get("/healthz")
async def healthcheck() -> dict[str, str]:
    """Readiness probe verifying the agent is alive."""

    return {"status": "ok", "conversations": str(len(_CONVERSATIONS))}


@router.get("/health")
async def legacy_healthcheck() -> dict[str, str]:
    """Compatibility endpoint used by container health checks."""

    return await healthcheck()
