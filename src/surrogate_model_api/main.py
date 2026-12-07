from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI
from fastapi import BackgroundTasks, HTTPException, status

from surrogate_model_api.training import (
    TrainingRequest,
    TrainingRun,
    TrainingRunResponse,
    execute_training,
    training_runs,
)

app = FastAPI(
    title="Surrogate Model API",
    description="Train, evaluate, and run inference with surrogate models.",
    version="0.1.0",
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/training-runs",
    response_model=TrainingRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["training"],
)
def create_training_run(
    request: TrainingRequest,
    background_tasks: BackgroundTasks,
) -> TrainingRun:
    run_id = str(uuid4())
    now = datetime.now(timezone.utc)
    run = TrainingRun(
        run_id=run_id,
        status="queued",
        created_at=now,
        updated_at=now,
    )
    training_runs[run_id] = run
    background_tasks.add_task(execute_training, run_id, request)
    return run


@app.get(
    "/training-runs/{run_id}",
    response_model=TrainingRunResponse,
    tags=["training"],
)
def get_training_run(run_id: str) -> TrainingRun:
    run = training_runs.get(run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Training run not found",
        )
    return run
