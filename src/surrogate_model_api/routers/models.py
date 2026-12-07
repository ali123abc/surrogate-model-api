import logging

from fastapi import APIRouter, HTTPException, Request, status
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
    models,
    training_runs,
)

logger = logging.getLogger(__name__)
router = APIRouter()


class InferenceRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(
        min_length=1,
        description="Input values for the model's single feature",
    )


class InferenceResponse(BaseModel):
    model_id: str
    predictions: list[float]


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


@router.post(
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


@router.post(
    "/models/{model_id}/evaluations",
    response_model=EvaluationRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["evaluation"],
    summary="Evaluate a trained model",
)
def create_model_evaluation(
    model_id: str,
    request: EvaluationRequest,
    http_request: Request,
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
            "request_id": http_request.state.request_id,
            "mae": metrics.mae,
            "rmse": metrics.rmse,
        },
    )
    return evaluation


@router.get(
    "/models/{model_id}/evaluations",
    response_model=list[EvaluationRecord],
    tags=["evaluation"],
    summary="List evaluations for a model",
)
def list_model_evaluations(model_id: str) -> list[EvaluationRecord]:
    get_ready_model(model_id)
    return evaluations_by_model.get(model_id, [])
