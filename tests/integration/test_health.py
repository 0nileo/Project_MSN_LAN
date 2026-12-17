from fastapi.testclient import TestClient

from server.main import create_app


def test_health_returns_ok(tmp_path):
    with TestClient(create_app(tmp_path / "health.sqlite")) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "application/json"
    assert response.json() == {"status": "ok"}


def test_health_rejects_post(tmp_path):
    with TestClient(create_app(tmp_path / "health.sqlite")) as client:
        response = client.post("/health")

    assert response.status_code == 405
