from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from surrogate_model_api.provenance import fingerprint_json


class InferenceRunRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    inference_run_id: str
    model_id: str
    created_at: datetime
    inputs: list[float]
    input_sha256: str
    predictions: list[float]
    predictions_sha256: str


inference_runs: dict[str, InferenceRunRecord] = {}


def create_inference_run(
    model_id: str,
    inputs: list[float],
    predictions: list[float],
) -> InferenceRunRecord:
    return InferenceRunRecord(
        inference_run_id=str(uuid4()),
        model_id=model_id,
        created_at=datetime.now(UTC),
        inputs=inputs,
        input_sha256=fingerprint_json(inputs),
        predictions=predictions,
        predictions_sha256=fingerprint_json(predictions),
    )
