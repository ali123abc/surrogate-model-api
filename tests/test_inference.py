from unittest.mock import patch

from fastapi.testclient import TestClient

from surrogate_model_api.main import app

client = TestClient(app)


def train_example_model() -> str:
    response = client.post(
        "/training-runs",
        json={"x": [1, 2, 3], "y": [3, 5, 7]},
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]

    status_response = client.get(f"/training-runs/{run_id}")
    assert status_response.json()["status"] == "completed"
    return status_response.json()["model_id"]


def test_predictions_are_deterministic_for_same_inputs() -> None:
    model_id = train_example_model()
    request = {"x": [4, 5]}

    first_response = client.post(f"/models/{model_id}/predictions", json=request)
    second_response = client.post(f"/models/{model_id}/predictions", json=request)

    assert first_response.status_code == 200
    assert first_response.json() == {
        "model_id": model_id,
        "predictions": [9.0, 11.0],
    }
    assert second_response.json() == first_response.json()


def test_predictions_reject_unknown_model() -> None:
    response = client.post("/models/unknown/predictions", json={"x": [4]})

    assert response.status_code == 404


def test_predictions_reject_model_that_is_not_ready() -> None:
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


def test_predictions_reject_empty_input() -> None:
    model_id = train_example_model()

    response = client.post(
        f"/models/{model_id}/predictions",
        json={"x": []},
    )

    assert response.status_code == 422


def test_predictions_reject_non_finite_result() -> None:
    model_id = train_example_model()

    response = client.post(
        f"/models/{model_id}/predictions",
        json={"x": [1e308]},
    )

    assert response.status_code == 422
