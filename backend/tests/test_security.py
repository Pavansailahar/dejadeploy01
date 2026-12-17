"""Security hardening tests: auth, rate limiting, body limits, demo toggle."""

from app.config import settings
from app.security import rate_limiter


def test_admin_token_protects_console_routes(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_admin_token", "admin-secret")

    # Read and write console endpoints require the admin token once configured
    assert api_client.get("/prs").status_code == 401
    assert api_client.get("/prs/412").status_code == 401
    assert api_client.get("/incidents").status_code == 401
    assert api_client.get("/memory/stats").status_code == 401
    assert api_client.post("/prs/412/analyze", json={"memory_enabled": False}).status_code == 401
    assert api_client.post("/incidents", json={"markdown": "# INC-1 test"}).status_code == 401
    assert api_client.post("/demo/reset").status_code == 401

    ok = api_client.get("/prs", headers={"X-DejaDeploy-Token": "admin-secret"})
    assert ok.status_code == 200
    # Health stays public
    assert api_client.get("/health").status_code == 200


def test_explicit_empty_admin_token_does_not_break_demo_mode(api_client) -> None:
    assert api_client.get("/prs").status_code == 200


def test_analyze_fails_closed_when_webhook_token_not_configured(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_webhook_token", "replace_me")
    resp = api_client.post(
        "/analyze",
        headers={"X-DejaDeploy-Token": "anything"},
        json={"unified_diff": "+DB_POOL_MAX: 200"},
    )
    assert resp.status_code == 503


def test_analyze_rejects_wrong_token(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_webhook_token", "secret-token-123")
    resp = api_client.post(
        "/analyze",
        headers={"X-DejaDeploy-Token": "wrong-token"},
        json={"unified_diff": "+DB_POOL_MAX: 200"},
    )
    assert resp.status_code == 401


def test_rate_limit_returns_429(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_per_minute", 3)
    rate_limiter.reset()
    try:
        codes = [api_client.get("/prs").status_code for _ in range(5)]
        assert 429 in codes
        assert codes.count(200) == 3
    finally:
        rate_limiter.reset()


def test_demo_endpoints_can_be_disabled(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_demo_enabled", False)
    assert api_client.post("/demo/reset").status_code == 403
    assert api_client.get("/demo/replay").status_code == 403


def test_body_size_limit_and_security_headers(api_client, monkeypatch) -> None:
    health = api_client.get("/health")
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"

    monkeypatch.setattr(settings, "max_request_bytes", 40)
    big = api_client.post(
        "/analyze",
        content="x" * 200,
        headers={"Content-Type": "application/json", "X-DejaDeploy-Token": "secret-token-123"},
    )
    assert big.status_code == 413
