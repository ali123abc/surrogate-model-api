import pytest
from fastapi.testclient import TestClient

from surrogate_model_api.main import app
from surrogate_model_api.training import TrainingRequest, fit_linear_model

client = TestClient(app)


def test_training_run_can_be_submitted_and_retrieved() -> None:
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
    assert completed_run["model_id"] == submitted_run["run_id"]


def test_training_run_rejects_mismatched_data() -> None:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5]},
    )

    assert response.status_code == 422


def test_unknown_training_run_returns_not_found() -> None:
    response = client.get("/training-runs/unknown")

    assert response.status_code == 404


def test_linear_model_fits_training_data() -> None:
    request = TrainingRequest(x=[1, 2, 3], y=[3, 5, 7])

    model = fit_linear_model(request)

    assert model.slope == pytest.approx(2)
    assert model.intercept == pytest.approx(1)
