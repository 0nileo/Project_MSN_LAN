from fastapi.testclient import TestClient

from server.main import app


def test_health_returns_ok():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "application/json"
    assert response.json() == {"status": "ok"}


def test_health_rejects_post():
    with TestClient(app) as client:
        response = client.post("/health")

    assert response.status_code == 405
