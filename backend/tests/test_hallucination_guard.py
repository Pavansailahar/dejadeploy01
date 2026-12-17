"""Tests for hallucination guard stripping ungrounded incident IDs."""

from app.models.analysis import Evidence, Warning
from app.services.risk_scoring import apply_hallucination_guard


def test_unknown_incident_ids_are_stripped() -> None:
    warnings = [
        Warning(
            id="w1",
            title="Pool change",
            detail="Matches past incident",
            severity="high",
            evidence=[
                Evidence(
                    memory_text="INC-2041 outage",
                    memory_type="world",
                    source_id="INC-2041",
                    relevance="exact match",
                ),
                Evidence(
                    memory_text="Made up incident",
                    memory_type="world",
                    source_id="INC-9999",
                    relevance="hallucinated",
                ),
            ],
            suggested_fix="Raise PgBouncer",
        )
    ]
    cleaned_incs, cleaned_warns = apply_hallucination_guard(
        similar_incidents=["INC-2041", "INC-9999", "INC-1234"],
        warnings=warnings,
        allowed_incident_ids={"INC-2041", "INC-1987"},
    )
    assert cleaned_incs == ["INC-2041"]
    assert cleaned_warns[0].evidence[0].source_id == "INC-2041"
    assert cleaned_warns[0].evidence[1].source_id is None
