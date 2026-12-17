"""Tests for multi-tenancy, OIDC SSO, audit trail, metrics, Redis limiter, migrations."""

from __future__ import annotations

import logging
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import create_engine, inspect

from app.config import Settings, settings
from app.observability import SecretRedactionFilter, redact_text
from app.security import RedisRateLimiter


def test_org_tokens_scope_requests_to_org(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_admin_token", "")
    monkeypatch.setattr(settings, "dejadeploy_org_tokens", "paykaro:tok-pay,example:tok-ex")

    # Once any auth mechanism is configured, anonymous requests are rejected
    assert api_client.get("/prs").status_code == 401
    assert api_client.get("/prs", headers={"X-DejaDeploy-Token": "wrong"}).status_code == 401

    pay = api_client.get("/health", headers={"X-DejaDeploy-Token": "tok-pay"})
    assert pay.status_code == 200
    assert pay.json()["org"] == "paykaro"
    assert pay.json()["auth"]["org_tokens_configured"] == 2

    example = api_client.get("/health", headers={"X-DejaDeploy-Token": "tok-ex"})
    assert example.status_code == 200
    assert example.json()["org"] == "example"

    # The example profile defines service "api"; memory banks must use the "example" prefix
    stats = api_client.get("/memory/stats", headers={"X-DejaDeploy-Token": "tok-ex"})
    assert stats.status_code == 200
    banks = stats.json()["banks"]
    assert any(bank.startswith("example-svc-") for bank in banks)
    assert any(bank == "example-org" for bank in banks)
    assert not any(bank.startswith("paykaro-") for bank in banks)

    # Org token also works for /analyze when webhook token is unset
    monkeypatch.setattr(settings, "dejadeploy_webhook_token", "replace_me")
    analyze = api_client.post(
        "/analyze",
        headers={"X-DejaDeploy-Token": "tok-ex"},
        json={"unified_diff": "+MAX_CONNECTIONS: 500", "memory_enabled": False},
    )
    assert analyze.status_code == 200
    assert analyze.json()["service"] == "api"


def _rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def test_oidc_bearer_auth_and_role_enforcement(api_client, monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()

    class _FakeJWKS:
        def get_signing_key_from_jwt(self, _token: str):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(settings, "dejadeploy_admin_token", "")
    monkeypatch.setattr(settings, "dejadeploy_org_tokens", "")
    monkeypatch.setattr(settings, "dejadeploy_oidc_jwks_url", "https://idp.example/.well-known/jwks.json")
    monkeypatch.setattr(settings, "dejadeploy_oidc_issuer", "https://idp.example/")
    monkeypatch.setattr(settings, "dejadeploy_oidc_audience", "dejadeploy")
    monkeypatch.setattr(settings, "dejadeploy_oidc_admin_role", "dejadeploy-admin")
    monkeypatch.setattr("app.security._get_jwks_client", lambda _url: _FakeJWKS())

    def _token(roles, exp_offset=300, sub="alice"):
        return jwt.encode(
            {
                "sub": sub,
                "email": "alice@example.com",
                "aud": "dejadeploy",
                "iss": "https://idp.example/",
                "exp": int(time.time()) + exp_offset,
                "roles": roles,
            },
            private_key,
            algorithm="RS256",
        )

    ok_token = _token(["viewer", "dejadeploy-admin"])
    assert api_client.get("/prs").status_code == 401
    assert api_client.get("/prs", headers={"Authorization": f"Bearer {ok_token}"}).status_code == 200

    # Audited action records the OIDC user identity
    reset = api_client.post("/demo/reset", headers={"Authorization": f"Bearer {ok_token}"})
    assert reset.status_code == 200
    audit = api_client.get("/audit", headers={"Authorization": f"Bearer {ok_token}"})
    assert audit.status_code == 200
    assert audit.json()[0]["actor"] == "alice@example.com"

    no_role = api_client.get("/prs", headers={"Authorization": f"Bearer {_token(['viewer'])}"})
    assert no_role.status_code == 403
    assert api_client.get("/prs", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    expired = _token(["dejadeploy-admin"], exp_offset=-10)
    assert api_client.get("/prs", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_audit_log_records_writes_and_denied_requests(api_client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_admin_token", "admin-secret")

    denied = api_client.post("/demo/reset")
    assert denied.status_code == 401

    rows = api_client.get("/audit", headers={"X-DejaDeploy-Token": "admin-secret"}).json()
    assert any(
        row["path"] == "/demo/reset"
        and row["status_code"] == 401
        and row["actor"] == "unauthenticated"
        and row["org"] == "paykaro"
        for row in rows
    )

    ok = api_client.post("/demo/reset", headers={"X-DejaDeploy-Token": "admin-secret"})
    assert ok.status_code == 200
    rows = api_client.get("/audit", headers={"X-DejaDeploy-Token": "admin-secret"}).json()
    assert rows[0]["path"] == "/demo/reset"
    assert rows[0]["status_code"] == 200
    assert rows[0]["actor"] == "admin-token"
    assert rows[0]["method"] == "POST"
    assert rows[0]["duration_ms"] >= 0

    # Reads are not audited
    before = len(rows)
    api_client.get("/prs", headers={"X-DejaDeploy-Token": "admin-secret"})
    after = api_client.get("/audit", headers={"X-DejaDeploy-Token": "admin-secret"}).json()
    assert len(after) == before


def test_metrics_and_request_id(api_client, monkeypatch) -> None:
    resp = api_client.get("/health", headers={"X-Request-ID": "req-abc-123"})
    assert resp.headers["x-request-id"] == "req-abc-123"
    assert "x-response-time-ms" in resp.headers

    metrics = api_client.get("/metrics")
    assert metrics.status_code == 200
    body = metrics.text
    assert "http_requests_total" in body
    assert 'path="/health"' in body
    assert "http_request_duration_seconds_count" in body

    # /metrics is protected when an admin token is configured
    monkeypatch.setattr(settings, "dejadeploy_admin_token", "admin-secret")
    assert api_client.get("/metrics").status_code == 401
    authed = api_client.get("/metrics", headers={"X-DejaDeploy-Token": "admin-secret"})
    assert authed.status_code == 200


@pytest.mark.asyncio
async def test_redis_rate_limiter_uses_lua_eval() -> None:
    class _FakeRedis:
        def __init__(self) -> None:
            self.calls: list[tuple] = []
            self.reply = 1

        async def eval(self, *args):
            self.calls.append(args)
            return self.reply

    fake = _FakeRedis()
    limiter = RedisRateLimiter("redis://unused", client=fake)
    assert await limiter.aallow("1.2.3.4", 10) is True
    assert fake.calls[0][2] == "dejadeploy:rl:1.2.3.4"
    assert fake.calls[0][5] == 10

    fake.reply = 0
    assert await limiter.aallow("1.2.3.4", 10) is False


def test_rate_limit_middleware_prefers_redis(api_client, monkeypatch) -> None:
    class _FakeRedisLimiter:
        def __init__(self) -> None:
            self.calls = 0

        async def aallow(self, key: str, limit: int) -> bool:
            self.calls += 1
            return self.calls <= 2

    fake = _FakeRedisLimiter()
    monkeypatch.setattr(settings, "redis_url", "redis://fake")
    monkeypatch.setattr(settings, "rate_limit_per_minute", 2)
    monkeypatch.setattr("app.security._get_redis_limiter", lambda: fake)

    codes = [api_client.get("/prs").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert fake.calls == 3


def test_secret_file_loading(monkeypatch, tmp_path) -> None:
    secret_file = tmp_path / "admin_token"
    secret_file.write_text("file-admin-secret\n", encoding="utf-8")
    monkeypatch.setenv("DEJADEPLOY_ADMIN_TOKEN_FILE", str(secret_file))
    monkeypatch.setenv("DEJADEPLOY_ADMIN_TOKEN", "")

    loaded = Settings(_env_file=None)
    assert loaded.dejadeploy_admin_token == "file-admin-secret"
    assert loaded.has_admin_token is True


def test_secret_redaction_in_logs(monkeypatch) -> None:
    monkeypatch.setattr(settings, "dejadeploy_admin_token", "super-secret-admin-token")

    redacted = redact_text("header super-secret-admin-token and Bearer abc.def.ghi api_key=plainvalue")
    assert "super-secret-admin-token" not in redacted
    assert "abc.def.ghi" not in redacted
    assert "plainvalue" not in redacted

    record = logging.LogRecord(
        "dejadeploy", logging.INFO, __file__, 1, "token=%s", ("super-secret-admin-token",), None
    )
    SecretRedactionFilter().filter(record)
    assert "super-secret-admin-token" not in record.getMessage()


def test_alembic_migrations_fresh_and_legacy(tmp_path) -> None:
    from app.db_migrate import run_migrations

    fresh_url = f"sqlite:///{tmp_path / 'fresh.db'}"
    run_migrations(fresh_url)
    fresh_tables = set(inspect(create_engine(fresh_url)).get_table_names())
    assert {
        "storedanalysis",
        "storedfeedback",
        "storedincident",
        "audit_log",
        "alembic_version",
    } <= fresh_tables

    # Simulate a pre-Alembic database: existing baseline table, no alembic_version
    legacy_url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = create_engine(legacy_url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE storedanalysis ("
            "id INTEGER PRIMARY KEY, pr_number INTEGER, service VARCHAR, "
            "memory_used BOOLEAN, risk_score INTEGER, risk_level VARCHAR, "
            "report_json VARCHAR, created_at VARCHAR)"
        )
        conn.exec_driver_sql(
            "CREATE TABLE storedfeedback ("
            "id INTEGER PRIMARY KEY, analysis_id INTEGER, pr_number INTEGER, "
            "service VARCHAR, warning_id VARCHAR, warning_title VARCHAR, "
            "config_keys_json VARCHAR, verdict VARCHAR, reason VARCHAR, "
            "reviewer VARCHAR, created_at VARCHAR)"
        )
        conn.exec_driver_sql(
            "CREATE TABLE storedincident ("
            "id INTEGER PRIMARY KEY, incident_id VARCHAR, title VARCHAR, "
            "severity VARCHAR, service VARCHAR, started_at VARCHAR, "
            "duration_min INTEGER, customer_impact VARCHAR, root_cause_commit_sha VARCHAR, "
            "root_cause_summary VARCHAR, config_keys_json VARCHAR, resolution VARCHAR, "
            "resolved_by VARCHAR, error_logs_json VARCHAR, tags_json VARCHAR, "
            "postmortem_md VARCHAR, created_at VARCHAR)"
        )
        conn.exec_driver_sql("CREATE UNIQUE INDEX ix_storedincident_incident_id ON storedincident (incident_id)")
    engine.dispose()

    run_migrations(legacy_url)
    legacy_tables = set(inspect(create_engine(legacy_url)).get_table_names())
    assert "audit_log" in legacy_tables
    assert "alembic_version" in legacy_tables
    # Re-running is idempotent
    run_migrations(legacy_url)
