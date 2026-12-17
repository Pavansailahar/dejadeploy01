"""Tests proving negative reviewer feedback suppresses warnings on PR #415."""

from types import SimpleNamespace

from app.memory.writers import aretain_incident
from app.services.data_loader import load_incidents, load_postmortem_md


def _mock_llm_for_kyc(monkeypatch):
    class _StubLLM:
        async def complete_json(self, *, system, user, schema, fallback_factory):
            return (
                fallback_factory("mock"),
                SimpleNamespace(model_used="mock", attempts=1, latency_ms=1, total_tokens=10, degraded=False, error=None),
            )

    monkeypatch.setattr("app.agents.risk_reviewer.get_llm_client", lambda: _StubLLM())


async def test_feedback_suppresses_warning_on_pr_415(api_client, fake_hindsight, monkeypatch) -> None:
    _mock_llm_for_kyc(monkeypatch)

    # Seed INC-1994 (kyc-service MAX_UPLOAD_MB incident) so PR #415 initially triggers a warning
    inc_1994 = next(i for i in load_incidents() if i.incident_id == "INC-1994")
    await aretain_incident(inc_1994, load_postmortem_md("INC-1994"), client=fake_hindsight)

    # 1. First analysis of PR #415 raises warning citing INC-1994
    resp1 = api_client.post("/prs/415/analyze", json={"memory_enabled": True})
    assert resp1.status_code == 200
    r1 = resp1.json()
    assert r1["analysis_id"] is not None
    assert len(r1["warnings"]) >= 1
    assert r1["warnings"][0]["suppressed"] is False

    # 2. Reviewer marks warning as not_relevant
    fb_resp = api_client.post(
        f"/analyses/{r1['analysis_id']}/feedback",
        json={
            "warning_id": r1["warnings"][0]["id"],
            "verdict": "not_relevant",
            "reason": "PR #415 enables USE_PRESIGNED_S3_MULTIPART=true so FastAPI workers no longer buffer uploads.",
            "reviewer": "meera.j",
        },
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json()["retained_to_hindsight"] is True

    # 3. Re-analyze PR #415 -> warning is suppressed and risk drops to LOW
    resp2 = api_client.post("/prs/415/analyze", json={"memory_enabled": True})
    assert resp2.status_code == 200
    r2 = resp2.json()
    assert r2["risk_level"] == "LOW"
    assert r2["risk_score"] < r1["risk_score"]
    assert all(w["suppressed"] is True for w in r2["warnings"])
