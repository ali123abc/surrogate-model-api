import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from surrogate_model_api.evaluation import (
    EvaluationCalculationError,
    EvaluationRecord,
    EvaluationRequest,
    calculate_metrics,
    create_evaluation_record,
    evaluations_by_model,
)
from surrogate_model_api.training import (
    LinearModel,
    ModelInferenceError,
    TrainingRequest,
    TrainingRun,
    TrainingRunResponse,
    execute_training,
    models,
    training_runs,
)

logger = logging.getLogger(__name__)


class InferenceRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(
        min_length=1,
        description="Input values for the model's single feature",
    )


class InferenceResponse(BaseModel):
    model_id: str
    predictions: list[float]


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


def get_ready_model(model_id: str) -> LinearModel:
    model = models.get(model_id)
    if model is not None:
        return model

    run = training_runs.get(model_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Model is not ready (training run status: {run.status})",
    )


@app.post(
    "/models/{model_id}/predictions",
    response_model=InferenceResponse,
    tags=["inference"],
    summary="Predict with a trained model",
)
def create_predictions(model_id: str, request: InferenceRequest) -> InferenceResponse:
    model = get_ready_model(model_id)
    try:
        predictions = model.predict(request.x)
    except ModelInferenceError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    return InferenceResponse(model_id=model_id, predictions=predictions)


@app.post(
    "/models/{model_id}/evaluations",
    response_model=EvaluationRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["evaluation"],
    summary="Evaluate a trained model",
)
def create_model_evaluation(
    model_id: str,
    request: EvaluationRequest,
) -> EvaluationRecord:
    model = get_ready_model(model_id)
    try:
        predictions = model.predict(request.x)
        metrics = calculate_metrics(request.y, predictions)
    except (EvaluationCalculationError, ModelInferenceError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    evaluation = create_evaluation_record(model_id, metrics)
    evaluations_by_model.setdefault(model_id, []).append(evaluation)
    logger.info(
        "Model evaluation completed",
        extra={
            "model_id": model_id,
            "evaluation_id": evaluation.evaluation_id,
            "mae": metrics.mae,
            "rmse": metrics.rmse,
        },
    )
    return evaluation


@app.get(
    "/models/{model_id}/evaluations",
    response_model=list[EvaluationRecord],
    tags=["evaluation"],
    summary="List evaluations for a model",
)
def list_model_evaluations(model_id: str) -> list[EvaluationRecord]:
    get_ready_model(model_id)
    return evaluations_by_model.get(model_id, [])
