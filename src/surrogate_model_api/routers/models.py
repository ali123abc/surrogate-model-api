import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from surrogate_model_api.evaluation import (
    EvaluationCalculationError,
    EvaluationRecord,
    EvaluationRequest,
    calculate_metrics,
    create_evaluation_record,
)
from surrogate_model_api.inference import (
    InferenceRunRecord,
    create_inference_run,
)
from surrogate_model_api.storage import Store, get_store
from surrogate_model_api.training import (
    ModelInferenceError,
    ModelRecord,
)

logger = logging.getLogger(__name__)
router = APIRouter()


class InferenceRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(
        min_length=1,
        description="Input values for the model's single feature",
    )


def get_ready_model(model_id: str, store: Store) -> ModelRecord:
    model_record = store.get_model(model_id)
    if model_record is not None:
        return model_record

    run = store.get_training_run(model_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )
    if run.status in ("queued", "running"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Model is not ready (training run status: {run.status})",
        )
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Model not found; use the model ID returned by the training run",
    )


@router.post(
    "/models/{model_id}/predictions",
    response_model=InferenceRunRecord,
    tags=["inference"],
    summary="Predict and record an inference run",
)
def create_predictions(
    model_id: str,
    request: InferenceRequest,
    store: Annotated[Store, Depends(get_store)],
) -> InferenceRunRecord:
    model_record = get_ready_model(model_id, store)
    try:
        predictions = model_record.parameters.predict(request.x)
    except ModelInferenceError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    inference_run = create_inference_run(model_id, request.x, predictions)
    store.create_inference_run(inference_run)
    return inference_run


@router.get(
    "/inference-runs/{inference_run_id}",
    response_model=InferenceRunRecord,
    tags=["inference"],
    summary="Get an inference run",
)
def get_inference_run(
    inference_run_id: str,
    store: Annotated[Store, Depends(get_store)],
) -> InferenceRunRecord:
    inference_run = store.get_inference_run(inference_run_id)
    if inference_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inference run not found",
        )
    return inference_run


@router.get(
    "/models/{model_id}",
    response_model=ModelRecord,
    tags=["models"],
    summary="Get model metadata",
)
def get_model(
    model_id: str,
    store: Annotated[Store, Depends(get_store)],
) -> ModelRecord:
    return get_ready_model(model_id, store)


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
    store: Annotated[Store, Depends(get_store)],
) -> EvaluationRecord:
    model_record = get_ready_model(model_id, store)
    try:
        predictions = model_record.parameters.predict(request.x)
        metrics = calculate_metrics(request.y, predictions)
    except (EvaluationCalculationError, ModelInferenceError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    evaluation = create_evaluation_record(model_id, request, metrics)
    store.create_evaluation(evaluation)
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
def list_model_evaluations(
    model_id: str,
    store: Annotated[Store, Depends(get_store)],
) -> list[EvaluationRecord]:
    get_ready_model(model_id, store)
    return store.list_evaluations(model_id)
