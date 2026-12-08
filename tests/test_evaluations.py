from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from surrogate_model_api.evaluation import calculate_metrics


def train_example_model(client: TestClient) -> str:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5, 7]},
    )
    run_id = response.json()["run_id"]
    status_response = client.get(f"/training-runs/{run_id}")
    assert status_response.json()["status"] == "completed"
    return status_response.json()["model_id"]


def test_metrics_calculate_mean_absolute_and_root_mean_squared_error() -> None:
    metrics = calculate_metrics(actual=[10, 10], predicted=[9, 11])

    assert metrics.mae == pytest.approx(1)
    assert metrics.rmse == pytest.approx(1)


def test_evaluation_metrics_are_stored_and_retrievable(client: TestClient) -> None:
    model_id = train_example_model(client)
    request = {"x": [4, 5], "y": [10, 10]}

    response = client.post(f"/models/{model_id}/evaluations", json=request)

    assert response.status_code == 201
    evaluation = response.json()
    assert evaluation["model_id"] == model_id
    assert len(evaluation["evaluation_data_sha256"]) == 64
    assert evaluation["sample_count"] == 2
    assert evaluation["metrics"] == {"mae": 1.0, "rmse": 1.0}

    history_response = client.get(f"/models/{model_id}/evaluations")

    assert history_response.status_code == 200
    assert history_response.json() == [evaluation]

    changed_data_response = client.post(
        f"/models/{model_id}/evaluations",
        json={"x": [4, 5], "y": [10, 11]},
    )
    assert (
        changed_data_response.json()["evaluation_data_sha256"]
        != evaluation["evaluation_data_sha256"]
    )


def test_evaluation_rejects_mismatched_data(client: TestClient) -> None:
    model_id = train_example_model(client)

    response = client.post(
        f"/models/{model_id}/evaluations",
        json={"x": [4, 5], "y": [10]},
    )

    assert response.status_code == 422


def test_evaluation_rejects_unknown_model(client: TestClient) -> None:
    response = client.post(
        "/models/unknown/evaluations",
        json={"x": [4], "y": [9]},
    )

    assert response.status_code == 404


def test_evaluation_rejects_model_that_is_not_ready(client: TestClient) -> None:
    with patch("surrogate_model_api.routers.training.execute_training"):
        response = client.post(
            "/training-runs",
            json={"x": [1, 2, 3], "y": [3, 5, 7]},
        )

    run_id = response.json()["run_id"]
    evaluation_response = client.post(
        f"/models/{run_id}/evaluations",
        json={"x": [4], "y": [9]},
    )

    assert evaluation_response.status_code == 409
