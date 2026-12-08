from __future__ import annotations

from typing import Protocol

from surrogate_model_api.evaluation import EvaluationRecord
from surrogate_model_api.inference import InferenceRunRecord
from surrogate_model_api.training import ModelRecord, TrainingRun


class Store(Protocol):
    def create_training_run(self, run: TrainingRun) -> None: ...

    def get_training_run(self, run_id: str) -> TrainingRun | None: ...

    def update_training_run(self, run: TrainingRun) -> None: ...

    def create_model(self, model: ModelRecord) -> None: ...

    def get_model(self, model_id: str) -> ModelRecord | None: ...

    def create_evaluation(self, evaluation: EvaluationRecord) -> None: ...

    def list_evaluations(self, model_id: str) -> list[EvaluationRecord]: ...

    def create_inference_run(self, inference_run: InferenceRunRecord) -> None: ...

    def get_inference_run(self, inference_run_id: str) -> InferenceRunRecord | None: ...


class InMemoryStore:
    def __init__(self) -> None:
        self._training_runs: dict[str, TrainingRun] = {}
        self._models: dict[str, ModelRecord] = {}
        self._evaluations_by_model: dict[str, list[EvaluationRecord]] = {}
        self._inference_runs: dict[str, InferenceRunRecord] = {}

    def create_training_run(self, run: TrainingRun) -> None:
        self._training_runs[run.run_id] = run

    def get_training_run(self, run_id: str) -> TrainingRun | None:
        return self._training_runs.get(run_id)

    def update_training_run(self, run: TrainingRun) -> None:
        self._training_runs[run.run_id] = run

    def create_model(self, model: ModelRecord) -> None:
        self._models[model.model_id] = model

    def get_model(self, model_id: str) -> ModelRecord | None:
        return self._models.get(model_id)

    def create_evaluation(self, evaluation: EvaluationRecord) -> None:
        self._evaluations_by_model.setdefault(evaluation.model_id, []).append(
            evaluation
        )

    def list_evaluations(self, model_id: str) -> list[EvaluationRecord]:
        return list(self._evaluations_by_model.get(model_id, []))

    def create_inference_run(self, inference_run: InferenceRunRecord) -> None:
        self._inference_runs[inference_run.inference_run_id] = inference_run

    def get_inference_run(self, inference_run_id: str) -> InferenceRunRecord | None:
        return self._inference_runs.get(inference_run_id)


_default_store: Store = InMemoryStore()


def get_store() -> Store:
    return _default_store
