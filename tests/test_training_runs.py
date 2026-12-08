from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from surrogate_model_api.training import TrainingRequest, fit_linear_model


def test_training_run_can_be_submitted_and_retrieved(client: TestClient) -> None:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5, 7]},
    )

    assert response.status_code == 202
    submitted_run = response.json()
    assert submitted_run["status"] == "queued"

    status_response = client.get(f"/training-runs/{submitted_run['run_id']}")

    assert status_response.status_code == 200
    completed_run = status_response.json()
    assert completed_run["status"] == "completed"
    assert completed_run["model_id"] != submitted_run["run_id"]

    model_response = client.get(f"/models/{completed_run['model_id']}")

    assert model_response.status_code == 200
    model = model_response.json()
    assert model["run_id"] == submitted_run["run_id"]
    assert model["algorithm"] == "linear-least-squares-v1"
    assert model["parameters"] == {"slope": 2.0, "intercept": 1.0}
    assert len(model["training_data_sha256"]) == 64
    assert model["training_sample_count"] == 3
    assert model["package_version"]


def test_same_training_data_has_same_fingerprint(client: TestClient) -> None:
    model_ids = []
    for _ in range(2):
        response = client.post(
            "/training-runs",
            json={"x": [1, 2, 3], "y": [3, 5, 7]},
        )
        run_id = response.json()["run_id"]
        status_response = client.get(f"/training-runs/{run_id}")
        model_ids.append(status_response.json()["model_id"])

    first_model = client.get(f"/models/{model_ids[0]}").json()
    second_model = client.get(f"/models/{model_ids[1]}").json()

    assert first_model["model_id"] != second_model["model_id"]
    assert first_model["training_data_sha256"] == second_model["training_data_sha256"]


def test_training_run_rejects_mismatched_data(client: TestClient) -> None:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5]},
    )

    assert response.status_code == 422


def test_unexpected_training_error_marks_run_failed(client: TestClient) -> None:
    with patch(
        "surrogate_model_api.training.fit_linear_model",
        side_effect=RuntimeError("unexpected failure"),
    ):
        response = client.post(
            "/training-runs",
            json={"x": [1, 2, 3], "y": [3, 5, 7]},
        )

    run_id = response.json()["run_id"]
    status_response = client.get(f"/training-runs/{run_id}")

    assert response.status_code == 202
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "failed"
    assert status_response.json()["error"] == (
        "Training failed due to an unexpected error"
    )


def test_unknown_training_run_returns_not_found(client: TestClient) -> None:
    response = client.get("/training-runs/unknown")

    assert response.status_code == 404


def test_linear_model_fits_training_data() -> None:
    request = TrainingRequest(x=[1, 2, 3], y=[3, 5, 7])

    model = fit_linear_model(request)

    assert model.slope == pytest.approx(2)
    assert model.intercept == pytest.approx(1)
