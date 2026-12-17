"""End-to-end API tests (health, PRs, analyze ON/OFF, GitHub Action, SSE replay, Scribe, memory)."""

from types import SimpleNamespace

from app.config import settings


def _patch_llm_clean(monkeypatch):
    class _StubLLM:
        async def complete_json(self, *, system, user, schema, fallback_factory):
            return (
                fallback_factory("mocked"),
                SimpleNamespace(model_used="mock", attempts=1, latency_ms=1, total_tokens=10, degraded=False, error=None),
            )

    monkeypatch.setattr("app.agents.risk_reviewer.get_llm_client", lambda: _StubLLM())
    monkeypatch.setattr("app.agents.incident_scribe.get_llm_client", lambda: _StubLLM())


def test_pr_412_memory_off_vs_replay_then_on(api_client, monkeypatch) -> None:
    _patch_llm_clean(monkeypatch)

    # 1. Reset demo state
    reset_r = api_client.post("/demo/reset")
    assert reset_r.status_code == 200
    assert reset_r.json()["sqlite_cleared"] is True

    # 2. Analyze PR #412 with memory OFF -> LOW generic
    off_r = api_client.post("/prs/412/analyze", json={"memory_enabled": False})
    assert off_r.status_code == 200
    off_data = off_r.json()
    assert off_data["memory_used"] is False
    assert off_data["risk_level"] == "LOW"
    assert off_data["similar_incidents"] == []

    # 3. Analyze PR #412 with empty memory ON -> still LOW (no hallucination)
    empty_on_r = api_client.post("/prs/412/analyze", json={"memory_enabled": True})
    assert empty_on_r.status_code == 200
    assert empty_on_r.json()["risk_level"] == "LOW"

    # 4. Stream SSE replay of 6 months of history
    replay_r = api_client.get("/demo/replay")
    assert replay_r.status_code == 200
    assert "event: complete" in replay_r.text
    assert "INC-2041" in replay_r.text

    # 5. Re-analyze PR #412 with memory ON -> HIGH RISK citing INC-2041 & INC-1987 + ravi.k + Friday
    on_r = api_client.post("/prs/412/analyze", json={"memory_enabled": True})
    assert on_r.status_code == 200
    on_data = on_r.json()
    assert on_data["memory_used"] is True
    assert on_data["risk_level"] in ("HIGH", "CRITICAL")
    assert "INC-2041" in on_data["similar_incidents"]
    assert "INC-1987" in on_data["similar_incidents"]
    assert "ravi.k" in on_data["suggested_reviewers"]
    assert "Friday" in on_data["deploy_window_advice"]
    assert len(on_data["recalled_memories"]) > 0

    # 6. PR #414 stays LOW even with full memory ON
    pr414_r = api_client.post("/prs/414/analyze", json={"memory_enabled": True})
    assert pr414_r.status_code == 200
    assert pr414_r.json()["risk_level"] == "LOW"


def test_github_action_analyze_auth_and_incident_scribe(api_client, monkeypatch) -> None:
    _patch_llm_clean(monkeypatch)
    monkeypatch.setattr(settings, "dejadeploy_webhook_token", "secret-token-123")

    unauth = api_client.post("/analyze", json={"unified_diff": "+DB_POOL_MAX: 200"})
    assert unauth.status_code == 401

    ok = api_client.post(
        "/analyze",
        headers={"X-DejaDeploy-Token": "secret-token-123"},
        json={
            "pr_number": 999,
            "title": "test pr",
            "author": "sneha.p",
            "unified_diff": "diff --git a/config/payments.yaml b/config/payments.yaml\n+  DB_POOL_MAX: 200\n",
            "memory_enabled": False,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["pr_number"] == 999

    # Submit a postmortem to Incident Scribe
    pm = (
        "# INC-2999: Test payment timeout\n\n"
        "- **Severity:** SEV1\n"
        "- **Service:** `payments-service`\n"
        "- **Resolved By:** `@ravi.k`\n\n"
        "## Root Cause\nChanged NPCI_TIMEOUT_MS too low.\n\n"
        "## Resolution\nRestored NPCI_TIMEOUT_MS=8000.\n"
    )
    inc_r = api_client.post("/incidents", json={"markdown": pm})
    assert inc_r.status_code == 200
    assert inc_r.json()["incident"]["incident_id"] == "INC-2999"
    assert inc_r.json()["retained_to_hindsight"] is True

    # Memory endpoints & mental models
    stats_r = api_client.get("/memory/stats")
    assert stats_r.status_code == 200
    mm_r = api_client.get("/memory/mental-models/payments-service")
    assert mm_r.status_code == 200
    assert len(mm_r.json()["mental_models"]) == 3
