import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from surrogate_model_api.logging_config import configure_logging
from surrogate_model_api.routers.health import router as health_router
from surrogate_model_api.routers.models import router as models_router
from surrogate_model_api.routers.training import router as training_router

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Surrogate Model API",
    description="Train, evaluate, and run inference with surrogate models.",
    version="0.1.0",
)
app.state.started_at = time.monotonic()


@app.middleware("http")
async def log_http_request(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    request_id = str(uuid4())
    request.state.request_id = request_id
    started_at = time.perf_counter()
    response: Response | None = None

    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        status_code = response.status_code if response is not None else 500
        log = (
            logger.error
            if status_code >= 500
            else logger.warning
            if status_code >= 400
            else logger.info
        )
        log(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
            },
        )


app.include_router(health_router)
app.include_router(training_router)
app.include_router(models_router)
