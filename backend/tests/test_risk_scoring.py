"""Tests for deterministic + blended risk scoring."""

from app.models.analysis import RecalledMemoryItem
from app.services.data_loader import load_demo_pr
from app.services.diff_parser import parse_unified_diff
from app.services.risk_scoring import blend_risk_score, compute_deterministic_score, score_to_level


def test_pr_412_high_risk_with_memory_low_without() -> None:
    pr412 = load_demo_pr(412)
    assert pr412 is not None
    parsed = parse_unified_diff(pr412.unified_diff, default_service=pr412.service)

    off_det = compute_deterministic_score(
        service="payments-service",
        parsed=parsed,
        day_of_week="Friday",
        hour=18,
        recalled=[],
        memory_enabled=False,
    )
    off_final = blend_risk_score(18, off_det, memory_enabled=False, recalled=[])
    assert score_to_level(off_final) == "LOW"

    recalled = [
        RecalledMemoryItem(
            text="Incident INC-2041 (SEV1) on payments-service: DB_POOL_MAX raised without PgBouncer max_client_conn.",
            memory_type="world",
            source_id="INC-2041",
            query="DB_POOL_MAX",
            bank_id="paykaro-svc-payments-service",
        ),
        RecalledMemoryItem(
            text="Incident INC-1987 (SEV1) on payments-service: DB_POOL_MAX exhausted Postgres slots. Resolved by @ravi.k.",
            memory_type="world",
            source_id="INC-1987",
            query="DB_POOL_MAX",
            bank_id="paykaro-svc-payments-service",
        ),
        RecalledMemoryItem(
            text="Deploy DEP-1105 payments-service Friday 18:20 rolled_back.",
            memory_type="world",
            source_id="DEP-1105",
            query="Friday",
            bank_id="paykaro-org",
        ),
    ]
    on_det = compute_deterministic_score(
        service="payments-service",
        parsed=parsed,
        day_of_week="Friday",
        hour=18,
        recalled=recalled,
        memory_enabled=True,
    )
    on_final = blend_risk_score(82, on_det, memory_enabled=True, recalled=recalled)
    assert on_final >= 60
    assert score_to_level(on_final) in ("HIGH", "CRITICAL")


def test_pr_414_stays_low_with_memory_on() -> None:
    pr414 = load_demo_pr(414)
    assert pr414 is not None
    parsed = parse_unified_diff(pr414.unified_diff, default_service=pr414.service)
    on_det = compute_deterministic_score(
        service="ledger-service",
        parsed=parsed,
        day_of_week="Wednesday",
        hour=11,
        recalled=[],
        memory_enabled=True,
    )
    on_final = blend_risk_score(10, on_det, memory_enabled=True, recalled=[])
    assert score_to_level(on_final) == "LOW"
