from time import monotonic
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    uptime_seconds: int


def build_health_response(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=request.app.version,
        uptime_seconds=max(0, int(monotonic() - request.app.state.started_at)),
    )


@router.get(
    "/health",
    tags=["health"],
    summary="Check API liveness (legacy path)",
    description="Alias for /health/live, retained for compatibility.",
)
@router.get(
    "/health/live",
    response_model=HealthResponse,
    tags=["health"],
    summary="Check API liveness",
    description="Confirms that the API process can handle a request.",
)
def health_check(request: Request) -> HealthResponse:
    return build_health_response(request)


@router.get(
    "/health/ready",
    response_model=HealthResponse,
    tags=["health"],
    summary="Check API readiness",
    description=(
        "Confirms that the API is ready to serve requests. This matches "
        "liveness until the service has dependencies to check."
    ),
)
def readiness_check(request: Request) -> HealthResponse:
    return build_health_response(request)
