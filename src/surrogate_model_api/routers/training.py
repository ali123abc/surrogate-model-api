import logging
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from surrogate_model_api.training import (
    TrainingRequest,
    TrainingRun,
    TrainingRunResponse,
    execute_training,
    training_runs,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/training-runs",
    response_model=TrainingRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["training"],
    summary="Submit a training run",
    description=(
        "Schedules training in the API process and returns a run ID. "
        "Poll GET /training-runs/{run_id} to check its status."
    ),
)
def create_training_run(
    request: TrainingRequest,
    background_tasks: BackgroundTasks,
    http_request: Request,
) -> TrainingRun:
    run_id = str(uuid4())
    now = datetime.now(UTC)
    run = TrainingRun(
        run_id=run_id,
        status="queued",
        created_at=now,
        updated_at=now,
    )
    training_runs[run_id] = run
    background_tasks.add_task(execute_training, run_id, request)
    logger.info(
        "Training run queued",
        extra={"run_id": run_id, "request_id": http_request.state.request_id},
    )
    return run


@router.get(
    "/training-runs/{run_id}",
    response_model=TrainingRunResponse,
    tags=["training"],
    summary="Get training run status",
    description="Returns the current run status, or 404 if the run ID is unknown.",
)
def get_training_run(run_id: str) -> TrainingRun:
    run = training_runs.get(run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Training run not found",
        )
    return run
