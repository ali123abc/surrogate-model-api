import math
from datetime import UTC, datetime
from typing import Self
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from surrogate_model_api.provenance import fingerprint_json


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: list[float] = Field(min_length=1)
    y: list[float] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_evaluation_data(self) -> Self:
        if len(self.x) != len(self.y):
            raise ValueError("x and y must contain the same number of values")
        return self


class EvaluationMetrics(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    mae: float
    rmse: float


class EvaluationRecord(BaseModel):
    evaluation_id: str
    model_id: str
    created_at: datetime
    evaluation_data_sha256: str
    sample_count: int
    metrics: EvaluationMetrics


class EvaluationCalculationError(Exception):
    pass


def calculate_metrics(actual: list[float], predicted: list[float]) -> EvaluationMetrics:
    """Calculate mean absolute error and root mean squared error."""
    if not actual or len(actual) != len(predicted):
        raise EvaluationCalculationError(
            "Actual values and predictions must have the same non-zero length"
        )

    errors = [target - prediction for target, prediction in zip(actual, predicted)]
    if not all(math.isfinite(error) for error in errors):
        raise EvaluationCalculationError("Evaluation data produced non-finite errors")

    try:
        mae = math.fsum(abs(error) for error in errors) / len(errors)
        rmse = math.sqrt(math.fsum(error**2 for error in errors) / len(errors))
    except OverflowError as error:
        raise EvaluationCalculationError(
            "Evaluation data produced non-finite metrics"
        ) from error

    if not math.isfinite(mae) or not math.isfinite(rmse):
        raise EvaluationCalculationError("Evaluation data produced non-finite metrics")
    return EvaluationMetrics(mae=mae, rmse=rmse)


def create_evaluation_record(
    model_id: str,
    request: EvaluationRequest,
    metrics: EvaluationMetrics,
) -> EvaluationRecord:
    return EvaluationRecord(
        evaluation_id=str(uuid4()),
        model_id=model_id,
        created_at=datetime.now(UTC),
        evaluation_data_sha256=fingerprint_json(
            {"x": request.x, "y": request.y}
        ),
        sample_count=len(request.x),
        metrics=metrics,
    )


evaluations_by_model: dict[str, list[EvaluationRecord]] = {}
