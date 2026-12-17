"""Regression gate for the offline accuracy benchmark."""

from __future__ import annotations

from app.services.eval_harness import run_eval


def test_golden_eval_metrics_are_perfect() -> None:
    report = run_eval()
    metrics = report["metrics"]
    assert metrics["cases_passed"] == metrics["cases_total"]
    assert metrics["incident_retrieval"]["precision"] == 1.0
    assert metrics["incident_retrieval"]["recall"] == 1.0
    assert metrics["active_warning"]["precision"] == 1.0
    assert metrics["active_warning"]["recall"] == 1.0
    assert metrics["feedback_suppression"]["accuracy"] == 1.0
    assert metrics["score_separation_accuracy"] == 1.0
