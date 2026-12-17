"""Tests proving risk scoring uses one honest weighted blend with no caps/floors."""

from app.models.analysis import RecalledMemoryItem
from app.services.risk_scoring import blend_risk_score


def _recalled() -> list[RecalledMemoryItem]:
    return [
        RecalledMemoryItem(
            text="Incident INC-2041 (SEV1) on payments-service: DB_POOL_MAX",
            memory_type="world",
            source_id="INC-2041",
            query="DB_POOL_MAX",
            bank_id="paykaro-svc-payments-service",
        )
    ]


def test_blend_is_pure_weighted_average_without_caps_or_floors() -> None:
    recalled = _recalled()
    # Memory OFF: no artificial 25 cap
    assert blend_risk_score(0, 100, memory_enabled=False, recalled=[]) == 40
    assert blend_risk_score(100, 0, memory_enabled=False, recalled=[]) == 60
    # Memory ON: no artificial 72 floor and no suppression cap
    assert blend_risk_score(10, 80, memory_enabled=True, recalled=recalled) == 38
    assert (
        blend_risk_score(10, 80, memory_enabled=True, recalled=recalled, feedback_suppressed=True)
        == 38
    )
    # Empty memory: identical pure formula
    assert blend_risk_score(50, 15, memory_enabled=True, recalled=[]) == 36


def test_analysis_response_exposes_score_breakdown(api_client) -> None:
    resp = api_client.post("/prs/414/analyze", json={"memory_enabled": False})
    assert resp.status_code == 200
    breakdown = resp.json()["score_breakdown"]
    assert breakdown["method"] == "weighted_blend"
    assert breakdown["weights"] == {"llm": 0.6, "deterministic": 0.4}
    assert breakdown["artificial_caps_or_floors"] is False
    assert breakdown["memory_enabled"] is False
    assert breakdown["final_score"] == resp.json()["risk_score"]
