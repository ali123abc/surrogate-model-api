import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

logger = logging.getLogger(__name__)

RunStatus = Literal["queued", "running", "completed", "failed"]


class TrainingRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(min_length=2)
    y: list[float] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_training_data(self) -> "TrainingRequest":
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


class ModelTrainingError(Exception):
    pass


class ModelInferenceError(Exception):
    pass


training_runs: dict[str, TrainingRun] = {}
models: dict[str, LinearModel] = {}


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


def execute_training(run_id: str, request: TrainingRequest) -> None:
    run = training_runs[run_id]
    run.status = "running"
    run.updated_at = datetime.now(UTC)

    try:
        model = fit_linear_model(request)
    except (ModelTrainingError, ArithmeticError) as error:
        run.status = "failed"
        run.error = (
            str(error)
            if isinstance(error, ModelTrainingError)
            else "Training data caused a numeric overflow"
        )
        run.updated_at = datetime.now(UTC)
        logger.error("Training run failed", extra={"run_id": run_id, "error": run.error})
        return

    models[run_id] = model
    run.status = "completed"
    run.model_id = run_id
    run.updated_at = datetime.now(UTC)
    logger.info("Training run completed", extra={"run_id": run_id})
