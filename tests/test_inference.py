from unittest.mock import patch

from fastapi.testclient import TestClient


def train_example_model(client: TestClient) -> str:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5, 7]},
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]

    status_response = client.get(f"/training-runs/{run_id}")
    assert status_response.json()["status"] == "completed"
    return status_response.json()["model_id"]


def test_predictions_are_deterministic_for_same_inputs(client: TestClient) -> None:
    model_id = train_example_model(client)
    request = {"x": [4, 5]}

    first_response = client.post(f"/models/{model_id}/predictions", json=request)
    second_response = client.post(f"/models/{model_id}/predictions", json=request)

    assert first_response.status_code == 200
    first_run = first_response.json()
    second_run = second_response.json()
    assert first_run["model_id"] == model_id
    assert first_run["inputs"] == request["x"]
    assert first_run["predictions"] == [9.0, 11.0]
    assert first_run["input_sha256"] == second_run["input_sha256"]
    assert first_run["predictions_sha256"] == second_run["predictions_sha256"]
    assert first_run["inference_run_id"] != second_run["inference_run_id"]

    history_response = client.get(
        f"/inference-runs/{first_run['inference_run_id']}"
    )

    assert history_response.status_code == 200
    assert history_response.json() == first_run


def test_unknown_inference_run_returns_not_found(client: TestClient) -> None:
    response = client.get("/inference-runs/unknown")

    assert response.status_code == 404


def test_predictions_reject_unknown_model(client: TestClient) -> None:
    response = client.post("/models/unknown/predictions", json={"x": [4]})

    assert response.status_code == 404


def test_predictions_reject_model_that_is_not_ready(client: TestClient) -> None:
    with patch("surrogate_model_api.routers.training.execute_training"):
        response = client.post(
            "/training-runs",
            json={"x": [1, 2, 3], "y": [3, 5, 7]},
        )

    run_id = response.json()["run_id"]
    prediction_response = client.post(
        f"/models/{run_id}/predictions",
        json={"x": [4]},
    )

    assert prediction_response.status_code == 409


def test_completed_run_id_is_not_used_as_model_id(client: TestClient) -> None:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5, 7]},
    )
    run_id = response.json()["run_id"]

    prediction_response = client.post(
        f"/models/{run_id}/predictions",
        json={"x": [4]},
    )

    assert prediction_response.status_code == 404


def test_predictions_reject_empty_input(client: TestClient) -> None:
    model_id = train_example_model(client)

    response = client.post(
        f"/models/{model_id}/predictions",
        json={"x": []},
    )

    assert response.status_code == 422


def test_predictions_reject_non_finite_result(client: TestClient) -> None:
    model_id = train_example_model(client)

    response = client.post(
        f"/models/{model_id}/predictions",
        json={"x": [1e308]},
    )

    assert response.status_code == 422
