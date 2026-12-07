from fastapi import APIRouter

router = APIRouter()


@router.get(
    "/health",
    tags=["health"],
    summary="Check API liveness",
    description="Confirms that the API process can handle a request.",
)
def health_check() -> dict[str, str]:
    return {"status": "ok"}
