from uuid import UUID

from fastapi.testclient import TestClient


def test_live(client: TestClient) -> None:
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_headers(client: TestClient) -> None:
    first = client.get("/api/v1/health/live", headers={"X-Request-ID": "untrusted"})
    second = client.get("/api/v1/health/ready")
    assert first.headers["Cache-Control"] == "no-store"
    assert second.headers["Cache-Control"] == "no-store"
    assert UUID(first.headers["X-Request-ID"]).version == 4
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_openapi(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/health/live" in paths
    assert "503" in paths["/api/v1/health/ready"]["get"]["responses"]
