"""Offline accuracy evaluation harness for retrieval, warnings, and feedback safeguards.

Runs the real diff parser, deterministic scorer, incident extractor, and feedback
suppression logic against golden-labelled demo PRs using memories synthesized
from the active dataset. It measures the deterministic/retrieval pipeline and does
not call external LLM/Hindsight APIs (see tests/test_live_integration.py for live checks).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app import org_profile
from app.config import settings
from app.models.analysis import RecalledMemoryItem
from app.models.pull_request import PullRequest
from app.services.data_loader import load_demo_pr, load_deploys, load_incidents
from app.services.diff_parser import ParsedDiff, parse_unified_diff
from app.services.risk_scoring import (
    compute_deterministic_score,
    extract_change_relevant_memories,
    extract_incident_ids_from_memories,
    has_negative_feedback_match,
)

GOLDEN_PATH = Path(__file__).resolve().parents[2] / "config" / "eval" / "paykaro_golden.json"


@dataclass
class CaseResult:
    case_id: str
    expected_incidents: list[str]
    predicted_incidents: list[str]
    expected_active_warning: bool
    predicted_active_warning: bool
    expected_suppressed: bool
    predicted_suppressed: bool
    det_off: int
    det_on: int
    expect_high_risk: bool
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)


def _incident_memories(service: str, parsed: ParsedDiff) -> list[RecalledMemoryItem]:
    keys = {k.lower() for k in parsed.config_keys_changed}
    if not keys:
        return []
    memories: list[RecalledMemoryItem] = []
    for inc in load_incidents():
        if inc.service != service:
            continue
        inc_keys = {k.lower() for k in inc.config_keys}
        if not (keys & inc_keys):
            continue
        text = (
            f"Incident {inc.incident_id} ({inc.severity}) on {inc.service}: {inc.title}. "
            f"Root cause: {inc.root_cause_summary} Config keys: {', '.join(inc.config_keys)}. "
            f"Resolved by @{inc.resolved_by}."
        )
        memories.append(
            RecalledMemoryItem(
                text=text,
                memory_type="world",
                source_id=inc.incident_id,
                query=" | ".join(parsed.config_keys_changed),
                bank_id=f"paykaro-svc-{service}",
            )
        )
    return memories


def _deploy_window_memory(service: str, day_of_week: str, hour: int) -> list[RecalledMemoryItem]:
    if not org_profile.is_risky_window(service, day_of_week, hour):
        return []
    rolled = [
        d
        for d in load_deploys()
        if d.service == service and d.day_of_week.lower() == day_of_week.lower() and d.outcome == "rolled_back"
    ]
    if not rolled:
        return []
    sample = rolled[:3]
    text = "Deploy outcomes: " + "; ".join(
        f"{d.deploy_id} {d.service} {d.day_of_week} {d.hour:02d}:00 rolled_back" for d in sample
    )
    return [
        RecalledMemoryItem(
            text=text,
            memory_type="world",
            source_id=sample[0].deploy_id,
            query=day_of_week,
            bank_id="paykaro-org",
        )
    ]


def _feedback_memory() -> RecalledMemoryItem:
    return RecalledMemoryItem(
        text=(
            "Reviewer feedback: warning on kyc-service MAX_UPLOAD_MB is not relevant / false positive "
            "because USE_PRESIGNED_S3_MULTIPART=true uses presigned S3 uploads."
        ),
        memory_type="experience",
        source_id=None,
        query="MAX_UPLOAD_MB",
        bank_id="paykaro-feedback",
        context="reviewer_feedback",
    )


def evaluate_case(case: dict[str, Any]) -> CaseResult:
    pr: PullRequest | None = load_demo_pr(int(case["pr_number"]))
    if pr is None:
        raise ValueError(f"Demo PR #{case['pr_number']} not found")
    diff = case.get("diff_override") or pr.unified_diff
    service = pr.service
    day = str(case.get("day_of_week", "Wednesday"))
    hour = int(case.get("hour", 11))
    parsed = parse_unified_diff(diff, default_service=service)

    recalled = _incident_memories(service, parsed) + _deploy_window_memory(service, day, hour)
    if case.get("feedback"):
        recalled.append(_feedback_memory())

    change_memories = extract_change_relevant_memories(recalled, parsed)
    predicted_incidents = sorted(extract_incident_ids_from_memories(change_memories))

    suppressed = False
    if case.get("feedback"):
        suppressed, _reason = has_negative_feedback_match(
            recalled, service, parsed.config_keys_changed, parsed=parsed
        )

    det_off = compute_deterministic_score(
        service=service,
        parsed=parsed,
        day_of_week=day,
        hour=hour,
        recalled=[],
        memory_enabled=False,
    )
    det_on = compute_deterministic_score(
        service=service,
        parsed=parsed,
        day_of_week=day,
        hour=hour,
        recalled=recalled,
        memory_enabled=True,
        feedback_suppressed=suppressed,
    )

    predicted_warning = bool(predicted_incidents) or bool(parsed.config_keys_changed)
    predicted_active_warning = predicted_warning and not suppressed
    expected_active_warning = bool(case.get("expected_active_warning", case["expected_warning"]))
    expected_incidents = sorted(case.get("expected_incidents", []))
    expected_suppressed = bool(case.get("expect_suppressed", False))
    expect_high_risk = bool(case.get("expect_high_risk", False))

    checks = {
        "incidents": predicted_incidents == expected_incidents,
        "warning_presence": predicted_warning == bool(case["expected_warning"]),
        "active_warning": predicted_active_warning == expected_active_warning,
        "suppression": suppressed == expected_suppressed,
        "score_separation": (det_on > det_off) if expect_high_risk else (det_on < 30),
    }
    return CaseResult(
        case_id=str(case["id"]),
        expected_incidents=expected_incidents,
        predicted_incidents=predicted_incidents,
        expected_active_warning=expected_active_warning,
        predicted_active_warning=predicted_active_warning,
        expected_suppressed=expected_suppressed,
        predicted_suppressed=suppressed,
        det_off=det_off,
        det_on=det_on,
        expect_high_risk=expect_high_risk,
        passed=all(checks.values()),
        checks=checks,
    )


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 1.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}


def run_eval(golden_path: Path | None = None) -> dict[str, Any]:
    path = golden_path or GOLDEN_PATH
    raw = json.loads(path.read_text(encoding="utf-8"))
    results = [evaluate_case(c) for c in raw.get("cases", [])]

    inc_tp = inc_fp = inc_fn = 0
    warn_tp = warn_fp = warn_fn = 0
    active_tp = active_fp = active_fn = 0
    suppression_correct = suppression_total = 0
    separation_correct = 0

    for r in results:
        exp = set(r.expected_incidents)
        pred = set(r.predicted_incidents)
        inc_tp += len(exp & pred)
        inc_fp += len(pred - exp)
        inc_fn += len(exp - pred)

        exp_w = bool(r.expected_incidents) or r.checks["warning_presence"]
        # Warning-level ground truth from the golden case (expected warning presence)
        if r.predicted_active_warning:
            active_tp += 1 if r.expected_active_warning else 0
            active_fp += 0 if r.expected_active_warning else 1
        elif r.expected_active_warning:
            active_fn += 1
        if r.predicted_suppressed:
            warn_tp += 1 if r.expected_suppressed else 0
            warn_fp += 0 if r.expected_suppressed else 1
        elif r.expected_suppressed:
            warn_fn += 1
        suppression_total += 1
        suppression_correct += 1 if r.predicted_suppressed == r.expected_suppressed else 0
        separation_correct += 1 if r.checks["score_separation"] else 0
        del exp_w

    metrics = {
        "incident_retrieval": _prf(inc_tp, inc_fp, inc_fn),
        "active_warning": _prf(active_tp, active_fp, active_fn),
        "feedback_suppression": {
            "accuracy": round(suppression_correct / suppression_total, 4) if suppression_total else 1.0,
            "correct": suppression_correct,
            "total": suppression_total,
        },
        "score_separation_accuracy": round(separation_correct / len(results), 4) if results else 1.0,
        "cases_passed": sum(1 for r in results if r.passed),
        "cases_total": len(results),
        "note": "Offline deterministic/retrieval benchmark; does not measure live LLM prose quality.",
    }
    return {
        "org": raw.get("org"),
        "golden_file": str(path),
        "metrics": metrics,
        "cases": [
            {
                "id": r.case_id,
                "passed": r.passed,
                "expected_incidents": r.expected_incidents,
                "predicted_incidents": r.predicted_incidents,
                "expected_active_warning": r.expected_active_warning,
                "predicted_active_warning": r.predicted_active_warning,
                "predicted_suppressed": r.predicted_suppressed,
                "det_off": r.det_off,
                "det_on": r.det_on,
                "checks": r.checks,
            }
            for r in results
        ],
        "default_org": settings.dejadeploy_org,
    }
