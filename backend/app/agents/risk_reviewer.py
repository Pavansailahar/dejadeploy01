"""Risk Reviewer agent: diff parsing, Hindsight recall/reflect, LLM JSON review, and scoring."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app import org_profile
from app.llm.groq_client import JsonLLMClient, get_llm_client
from app.llm.prompts import build_risk_review_prompt, risk_review_system_prompt
from app.memory.banks import svc_bank
from app.memory.client import get_client
from app.memory.readers import arecall_for_pr
from app.memory.writers import aretain_analysis
from app.models.analysis import Evidence, RecalledMemoryItem, RiskReport, StoredAnalysis, Warning
from app.models.feedback import StoredFeedback
from app.models.pull_request import PullRequest
from app.services.diff_parser import ParsedDiff, parse_unified_diff
from app.services.risk_scoring import (
    apply_hallucination_guard,
    blend_risk_score,
    compute_deterministic_score,
    extract_change_relevant_memories,
    extract_incident_ids_from_memories,
    has_negative_feedback_match,
    score_to_level,
)

logger = logging.getLogger(__name__)

_HANDLE_RE = re.compile(r"@([a-z]+\.[a-z]+)")


class _LLMRiskOutput(BaseModel):
    """Subset schema requested from the LLM before deterministic blending."""

    risk_score: int = 15
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    summary: str = ""
    warnings: list[Warning] = Field(default_factory=list)
    similar_incidents: list[str] = Field(default_factory=list)
    suggested_reviewers: list[str] = Field(default_factory=list)
    deploy_window_advice: str = "Standard deploy window."


def _parse_pr_time(created_at: str) -> tuple[str, int]:
    try:
        dt = datetime.fromisoformat(created_at)
        return dt.strftime("%A"), dt.hour
    except Exception:
        now = datetime.now(timezone.utc)
        return now.strftime("%A"), now.hour


def _extract_reviewers_from_memories(recalled: list[RecalledMemoryItem]) -> list[str]:
    found: list[str] = []
    for item in recalled:
        for m in _HANDLE_RE.finditer(item.text):
            handle = m.group(1)
            if handle not in found:
                found.append(handle)
    return found


def _build_degraded_llm_output(
    service: str,
    parsed: ParsedDiff,
    day_of_week: str,
    hour: int,
    memory_enabled: bool,
    recalled: list[RecalledMemoryItem],
    feedback_suppressed: bool,
    suppression_reason: str | None,
) -> _LLMRiskOutput:
    """Construct a safe deterministic fallback when the LLM provider is unavailable."""
    if not memory_enabled:
        return _LLMRiskOutput(
            risk_score=15,
            risk_level="LOW",
            summary=(
                f"Generic diff review for {service}: {parsed.diff_summary}. "
                "Code structure looks reasonable; consider adding unit tests and verifying staging metrics."
            ),
            warnings=[
                Warning(
                    id="w1",
                    title="Verify configuration change in staging",
                    detail="Consider adding automated tests and checking baseline telemetry after deploy.",
                    severity="low",
                    evidence=[],
                    suggested_fix="Add unit/integration test coverage for the updated config path.",
                )
            ],
            similar_incidents=[],
            suggested_reviewers=[],
            deploy_window_advice="No historical deploy-window constraints available (Memory OFF).",
        )

    if not recalled:
        return _LLMRiskOutput(
            risk_score=12,
            risk_level="LOW",
            summary=(
                f"No similar historical incidents found in Hindsight memory for {service}. "
                "If this is a fresh environment, replay 6 months of history first."
            ),
            warnings=[],
            similar_incidents=[],
            suggested_reviewers=[],
            deploy_window_advice="No similar history found; follow standard rollout checks.",
        )

    if feedback_suppressed:
        return _LLMRiskOutput(
            risk_score=18,
            risk_level="LOW",
            summary=(
                f"Previously raised config warning on {service} ({', '.join(parsed.config_keys_changed)}) "
                "was suppressed based on reviewer feedback confirming safeguards are present."
            ),
            warnings=[
                Warning(
                    id="w1",
                    title=f"Suppressed warning for {', '.join(parsed.config_keys_changed) or service}",
                    detail=suppression_reason or "Marked not relevant by reviewer feedback.",
                    severity="low",
                    evidence=[
                        Evidence(
                            memory_text=suppression_reason or "Reviewer feedback marked not relevant",
                            memory_type="experience",
                            source_id=None,
                            relevance="Prior reviewer feedback suppressed this warning",
                        )
                    ],
                    suggested_fix=None,
                    suppressed=True,
                    suppression_reason=suppression_reason,
                )
            ],
            similar_incidents=[],
            suggested_reviewers=_extract_reviewers_from_memories(recalled)[:2],
            deploy_window_advice="Standard canary rollout recommended.",
        )

    change_memories = extract_change_relevant_memories(recalled, parsed)
    matched_incs = sorted(extract_incident_ids_from_memories(change_memories))
    reviewers = _extract_reviewers_from_memories(recalled)
    if not matched_incs and not org_profile.is_risky_window(service, day_of_week, hour):
        return _LLMRiskOutput(
            risk_score=14,
            risk_level="LOW",
            summary=(
                f"No similar outage history found for the files or config keys changed in {service}. "
                "Standard review and tests are sufficient."
            ),
            warnings=[],
            similar_incidents=[],
            suggested_reviewers=reviewers[:2],
            deploy_window_advice="Safe for standard weekday deploy windows.",
        )

    evidence_list = [
        Evidence(
            memory_text=m.text[:260],
            memory_type=m.memory_type,
            source_id=m.source_id,
            relevance=f"Recalled for query: {m.query}",
        )
        for m in change_memories[:4]
    ]
    warnings: list[Warning] = []
    if matched_incs or parsed.config_keys_changed:
        keys_label = ", ".join(parsed.config_keys_changed) or "service config"
        fix = org_profile.suggested_fix_for(parsed.config_keys_changed, parsed.pgbouncer_changed)
        warnings.append(
            Warning(
                id="w1",
                title=f"Changes {keys_label} in {service} matching past outages",
                detail=(
                    f"Hindsight recalled {len(recalled)} relevant memories"
                    + (f" citing {', '.join(matched_incs)}." if matched_incs else ".")
                ),
                severity="high" if matched_incs else "medium",
                evidence=evidence_list,
                suggested_fix=fix,
            )
        )

    risky_window = org_profile.is_risky_window(service, day_of_week, hour)
    deploy_advice = (
        org_profile.risky_window_advice(service, day_of_week, hour)
        if risky_window
        else "Deploy during weekday morning hours with canary monitoring."
    ) or "Deploy during weekday morning hours with canary monitoring."

    return _LLMRiskOutput(
        risk_score=78 if matched_incs else 45,
        risk_level="HIGH" if matched_incs else "MEDIUM",
        summary=(
            f"Historical risk detected for {service}: changes to {', '.join(parsed.config_keys_changed) or 'files'} "
            f"resemble {', '.join(matched_incs) or 'past incidents'}."
        ),
        warnings=warnings,
        similar_incidents=matched_incs,
        suggested_reviewers=reviewers[:2],
        deploy_window_advice=deploy_advice,
    )


def _load_suppressed_keys(session: Session | None, service: str) -> set[str]:
    if session is None:
        return set()
    rows = session.exec(
        select(StoredFeedback).where(
            StoredFeedback.service == service,
            StoredFeedback.verdict == "not_relevant",
        )
    ).all()
    keys: set[str] = set()
    for row in rows:
        try:
            for k in json.loads(row.config_keys_json):
                keys.add(str(k))
        except Exception:
            continue
    return keys


async def _analyze_single_service(
    pr: PullRequest,
    service: str,
    parsed: ParsedDiff,
    memory_enabled: bool,
    session: Session | None,
    llm_client: JsonLLMClient,
    hindsight_client=None,
) -> RiskReport:
    day_of_week, hour = _parse_pr_time(pr.created_at)
    recalled: list[RecalledMemoryItem] = []
    reflect_summary: str | None = None
    degraded_reasons: list[str] = []

    if memory_enabled:
        hc = hindsight_client or get_client()
        try:
            recalled, recall_errs = await arecall_for_pr(
                service=service,
                config_keys=parsed.config_keys_changed,
                files_changed=parsed.files_changed,
                day_of_week=day_of_week,
                hour=hour,
                diff_summary=parsed.diff_summary,
                client=hc,
            )
            if recall_errs and not recalled:
                degraded_reasons.append("Hindsight recall returned errors; running in degraded mode.")
        except Exception as exc:
            logger.warning("Hindsight recall failed: %s", exc)
            degraded_reasons.append(f"Hindsight recall unavailable: {exc}")

        if recalled:
            try:
                reflect_resp = await hc.areflect(
                    bank_id=svc_bank(service),
                    query=(
                        f"Is PR #{pr.pr_number} ('{pr.title}') risky given our history? "
                        f"Changed: {parsed.diff_summary}. Opened {day_of_week} {hour:02d}:00."
                    ),
                    budget="mid",
                    context="pre-merge risk review of a pull request",
                )
                reflect_summary = getattr(reflect_resp, "text", None)
            except Exception as exc:
                logger.warning("Hindsight reflect skipped/failed: %s", exc)

    suppressed_keys_db = _load_suppressed_keys(session, service) if memory_enabled else set()
    feedback_suppressed, suppression_reason = (
        has_negative_feedback_match(recalled, service, parsed.config_keys_changed, suppressed_keys_db, parsed=parsed)
        if memory_enabled
        else (False, None)
    )

    prompt_memories = [m.model_dump() for m in recalled]
    user_prompt = build_risk_review_prompt(
        pr_number=pr.pr_number,
        title=pr.title,
        author=pr.author,
        service=service,
        created_at=pr.created_at,
        day_of_week=day_of_week,
        hour=hour,
        diff_summary=parsed.diff_summary,
        truncated_diff=parsed.truncated_diff,
        config_keys=parsed.config_keys_changed,
        memory_enabled=memory_enabled,
        recalled_memories=prompt_memories,
        reflect_summary=reflect_summary,
    )

    llm_out, llm_meta = await llm_client.complete_json(
        system=risk_review_system_prompt(),
        user=user_prompt,
        schema=_LLMRiskOutput,
        fallback_factory=lambda _err: _build_degraded_llm_output(
            service=service,
            parsed=parsed,
            day_of_week=day_of_week,
            hour=hour,
            memory_enabled=memory_enabled,
            recalled=recalled,
            feedback_suppressed=feedback_suppressed,
            suppression_reason=suppression_reason,
        ),
    )

    if llm_meta.degraded and llm_meta.error:
        degraded_reasons.append(f"LLM fallback used ({llm_meta.error[:120]})")

    det_score = compute_deterministic_score(
        service=service,
        parsed=parsed,
        day_of_week=day_of_week,
        hour=hour,
        recalled=recalled,
        memory_enabled=memory_enabled,
        feedback_suppressed=feedback_suppressed,
    )
    final_score = blend_risk_score(
        llm_score=llm_out.risk_score,
        deterministic_score=det_score,
        memory_enabled=memory_enabled,
        recalled=recalled,
        feedback_suppressed=feedback_suppressed,
    )
    final_level = score_to_level(final_score)

    # Hallucination guard: only keep incident IDs actually present in recalled memories
    allowed_incidents = extract_incident_ids_from_memories(recalled) if memory_enabled else set()
    clean_incidents, clean_warnings = apply_hallucination_guard(
        llm_out.similar_incidents,
        llm_out.warnings,
        allowed_incidents,
    )

    # If negative feedback suppressed this pattern, mark warnings suppressed
    if feedback_suppressed:
        clean_warnings = [
            w.model_copy(
                update={
                    "severity": "low",
                    "suppressed": True,
                    "suppression_reason": suppression_reason,
                }
            )
            for w in clean_warnings
        ]
        clean_incidents = []

    # Merge any reviewer handles explicitly found in memory if LLM omitted them
    reviewers = list(llm_out.suggested_reviewers)
    if memory_enabled and not feedback_suppressed:
        for rev in _extract_reviewers_from_memories(recalled):
            if rev not in reviewers:
                reviewers.append(rev)
    if not memory_enabled:
        clean_incidents = []
        reviewers = []

    status: Literal["ok", "degraded"] = "degraded" if degraded_reasons else "ok"
    score_breakdown = {
        "method": "weighted_blend",
        "weights": {"llm": 0.6, "deterministic": 0.4},
        "llm_score": llm_out.risk_score,
        "deterministic_score": det_score,
        "final_score": final_score,
        "memory_enabled": memory_enabled,
        "feedback_suppressed": feedback_suppressed,
        "artificial_caps_or_floors": False,
    }

    return RiskReport(
        pr_number=pr.pr_number,
        service=service,
        risk_score=final_score,
        risk_level=final_level,  # type: ignore[arg-type]
        summary=llm_out.summary,
        warnings=clean_warnings,
        similar_incidents=clean_incidents,
        suggested_reviewers=reviewers[:4],
        deploy_window_advice=llm_out.deploy_window_advice,
        memory_used=memory_enabled,
        memories_consulted=len(recalled),
        recalled_memories=recalled,
        reflect_summary=reflect_summary,
        status=status,
        degraded_reason="; ".join(degraded_reasons) if degraded_reasons else None,
        score_breakdown=score_breakdown,
    )


def _merge_reports(reports: list[RiskReport]) -> RiskReport:
    if len(reports) == 1:
        return reports[0]
    primary = max(reports, key=lambda r: r.risk_score)
    merged_warnings: list[Warning] = []
    merged_incidents: list[str] = []
    merged_reviewers: list[str] = []
    merged_recalled: list[RecalledMemoryItem] = []
    seen_warn: set[str] = set()

    for rep in reports:
        for w in rep.warnings:
            if w.title not in seen_warn:
                seen_warn.add(w.title)
                merged_warnings.append(w)
        for inc in rep.similar_incidents:
            if inc not in merged_incidents:
                merged_incidents.append(inc)
        for rev in rep.suggested_reviewers:
            if rev not in merged_reviewers:
                merged_reviewers.append(rev)
        merged_recalled.extend(rep.recalled_memories)

    merged_breakdown = dict(primary.score_breakdown or {})
    merged_breakdown["per_service"] = [
        {"service": r.service, "score_breakdown": r.score_breakdown} for r in reports
    ]
    return primary.model_copy(
        update={
            "service": ", ".join(r.service for r in reports),
            "summary": " | ".join(f"[{r.service}] {r.summary}" for r in reports),
            "warnings": merged_warnings,
            "similar_incidents": merged_incidents,
            "suggested_reviewers": merged_reviewers,
            "memories_consulted": sum(r.memories_consulted for r in reports),
            "recalled_memories": merged_recalled,
            "status": "degraded" if any(r.status == "degraded" for r in reports) else "ok",
            "score_breakdown": merged_breakdown,
        }
    )


async def analyze_pr(
    pr: PullRequest,
    memory_enabled: bool = True,
    session: Session | None = None,
    llm_client: JsonLLMClient | None = None,
    hindsight_client=None,
) -> RiskReport:
    """Analyze a pull request (including multi-service diffs) and persist the RiskReport."""
    parsed = parse_unified_diff(pr.unified_diff, default_service=pr.service)
    services = parsed.services_touched or [pr.service]
    llm = llm_client or get_llm_client()

    per_service_reports: list[RiskReport] = []
    for svc in services:
        rep = await _analyze_single_service(
            pr=pr,
            service=svc,
            parsed=parsed,
            memory_enabled=memory_enabled,
            session=session,
            llm_client=llm,
            hindsight_client=hindsight_client,
        )
        per_service_reports.append(rep)

    final_report = _merge_reports(per_service_reports)

    if session is not None:
        stored = StoredAnalysis(
            pr_number=final_report.pr_number,
            service=final_report.service,
            memory_used=final_report.memory_used,
            risk_score=final_report.risk_score,
            risk_level=final_report.risk_level,
            report_json=final_report.model_dump_json(),
        )
        session.add(stored)
        session.commit()
        session.refresh(stored)
        final_report = final_report.model_copy(update={"analysis_id": stored.id})
        stored.report_json = final_report.model_dump_json()
        session.add(stored)
        session.commit()

    if memory_enabled and final_report.memories_consulted > 0:
        try:
            await aretain_analysis(final_report, client=hindsight_client)
        except Exception as exc:
            logger.debug("Retaining analysis experience failed silently: %s", exc)

    return final_report
