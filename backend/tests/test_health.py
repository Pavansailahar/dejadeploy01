"""Basic health endpoint tests for M1."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["org"] == "paykaro"
    assert "hindsight_configured" in data
    assert "llm_configured" in data
