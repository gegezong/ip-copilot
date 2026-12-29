from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"]
    assert response.headers.get("x-request-id")


def test_ready() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_dashboard_exposes_action_queue(client) -> None:
    response = client.get("/api/v1/dashboard/overview")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body.get("action_queue"), list)
    if body["action_queue"]:
        item = body["action_queue"][0]
        assert {"source", "action_label", "priority", "due_label"} <= item.keys()
