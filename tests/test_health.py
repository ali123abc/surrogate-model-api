from fastapi.testclient import TestClient

from surrogate_model_api.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["version"] == "0.1.0"
    assert response.json()["uptime_seconds"] >= 0
    assert response.headers["x-request-id"]


def test_liveness_and_readiness_are_available() -> None:
    live_response = client.get("/health/live")
    ready_response = client.get("/health/ready")

    assert live_response.status_code == 200
    assert ready_response.status_code == 200
    assert live_response.json()["status"] == "ok"
    assert ready_response.json()["status"] == "ok"
    assert live_response.json()["version"] == ready_response.json()["version"]
