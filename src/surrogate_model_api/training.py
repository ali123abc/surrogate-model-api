from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from surrogate_model_api.provenance import fingerprint_json

if TYPE_CHECKING:
    from surrogate_model_api.storage import Store

logger = logging.getLogger(__name__)

RunStatus = Literal["queued", "running", "completed", "failed"]
MODEL_ALGORITHM = "linear-least-squares-v1"


class TrainingRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(min_length=2)
    y: list[float] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_training_data(self) -> TrainingRequest:
        if len(self.x) != len(self.y):
            raise ValueError("x and y must contain the same number of values")
        if len(set(self.x)) < 2:
            raise ValueError("x must contain at least two distinct values")
        return self


class TrainingRunResponse(BaseModel):
    run_id: str
    status: RunStatus
    created_at: datetime
    updated_at: datetime
    model_id: str | None = None
    error: str | None = None


@dataclass
class TrainingRun:
    run_id: str
    status: RunStatus
    created_at: datetime
    updated_at: datetime
    model_id: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class LinearModel:
    slope: float
    intercept: float

    def predict(self, values: list[float]) -> list[float]:
        """Return predictions for the model's single input feature."""
        predictions = [self.slope * value + self.intercept for value in values]
        if not all(math.isfinite(prediction) for prediction in predictions):
            raise ModelInferenceError("Input values produce non-finite predictions")
        return predictions


class ModelRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_id: str
    run_id: str
    algorithm: str
    parameters: LinearModel
    training_data_sha256: str
    training_sample_count: int
    package_version: str
    created_at: datetime


class ModelTrainingError(Exception):
    pass


class ModelInferenceError(Exception):
    pass


def fit_linear_model(request: TrainingRequest) -> LinearModel:
    """Fit a one-feature least-squares model: y = slope*x + intercept."""
    mean_x = math.fsum(request.x) / len(request.x)
    mean_y = math.fsum(request.y) / len(request.y)
    variance = math.fsum((value - mean_x) ** 2 for value in request.x)
    covariance = math.fsum(
        (x_value - mean_x) * (y_value - mean_y)
        for x_value, y_value in zip(request.x, request.y)
    )

    slope = covariance / variance
    intercept = mean_y - slope * mean_x
    if not math.isfinite(slope) or not math.isfinite(intercept):
        raise ModelTrainingError("Training data produced non-finite model parameters")
    return LinearModel(slope=slope, intercept=intercept)


def execute_training(run_id: str, request: TrainingRequest, store: Store) -> None:
    run = store.get_training_run(run_id)
    if run is None:
        raise LookupError(f"Training run not found: {run_id}")
    run.status = "running"
    run.updated_at = datetime.now(UTC)
    store.update_training_run(run)

    try:
        model = fit_linear_model(request)
        model_id = str(uuid4())
        model_record = ModelRecord(
            model_id=model_id,
            run_id=run_id,
            algorithm=MODEL_ALGORITHM,
            parameters=model,
            training_data_sha256=fingerprint_json(
                {"x": request.x, "y": request.y}
            ),
            training_sample_count=len(request.x),
            package_version=version("surrogate-model-api"),
            created_at=datetime.now(UTC),
        )
        store.create_model(model_record)
    except (ModelTrainingError, ArithmeticError) as error:
        run.status = "failed"
        run.error = (
            str(error)
            if isinstance(error, ModelTrainingError)
            else "Training data caused a numeric overflow"
        )
        run.updated_at = datetime.now(UTC)
        store.update_training_run(run)
        logger.error("Training run failed", extra={"run_id": run_id, "error": run.error})
        return
    except Exception:
        run.status = "failed"
        run.error = "Training failed due to an unexpected error"
        run.updated_at = datetime.now(UTC)
        store.update_training_run(run)
        logger.exception("Training run failed unexpectedly", extra={"run_id": run_id})
        return

    run.status = "completed"
    run.model_id = model_id
    run.updated_at = datetime.now(UTC)
    store.update_training_run(run)
    logger.info(
        "Training run completed",
        extra={"run_id": run_id, "model_id": model_id},
    )
