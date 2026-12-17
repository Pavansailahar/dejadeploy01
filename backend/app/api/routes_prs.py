"""Pull request listing, analysis, and reviewer feedback endpoints."""

from __future__ import annotations

import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.agents.risk_reviewer import analyze_pr
from app.db import get_session
from app.memory.writers import aretain_feedback
from app.models.analysis import RiskReport, StoredAnalysis
from app.models.feedback import FeedbackRequest, StoredFeedback
from app.models.pull_request import AnalyzePRRequest, PullRequest
from app.security import require_admin_token
from app.services.data_loader import load_demo_pr, load_demo_prs
from app.services.diff_parser import parse_unified_diff

logger = logging.getLogger(__name__)

router = APIRouter(tags=["pull-requests"], dependencies=[Depends(require_admin_token)])


@router.get("/prs", response_model=list[PullRequest])
async def list_prs() -> list[PullRequest]:
    """List all demo pull requests."""
    return load_demo_prs()


@router.get("/prs/{pr_number}")
async def get_pr(pr_number: int, session: Session = Depends(get_session)) -> dict:
    """Return PR details, unified diff, and latest cached analyses (memory ON & OFF)."""
    pr = load_demo_pr(pr_number)
    if pr is None:
        raise HTTPException(status_code=404, detail=f"PR #{pr_number} not found")

    analyses = session.exec(
        select(StoredAnalysis)
        .where(StoredAnalysis.pr_number == pr_number)
        .order_by(StoredAnalysis.id.desc())  # type: ignore[union-attr]
    ).all()
    latest_on = next((json.loads(a.report_json) for a in analyses if a.memory_used), None)
    latest_off = next((json.loads(a.report_json) for a in analyses if not a.memory_used), None)

    return {
        "pr": pr.model_dump(),
        "parsed_diff": {
            "files_changed": parse_unified_diff(pr.unified_diff, pr.service).files_changed,
            "config_keys_changed": parse_unified_diff(pr.unified_diff, pr.service).config_keys_changed,
        },
        "latest_analysis_on": latest_on,
        "latest_analysis_off": latest_off,
    }


@router.post("/prs/{pr_number}/analyze", response_model=RiskReport)
async def analyze_demo_pr(
    pr_number: int,
    body: AnalyzePRRequest,
    session: Session = Depends(get_session),
) -> RiskReport:
    """Analyze a demo PR with Hindsight memory ON or OFF."""
    pr = load_demo_pr(pr_number)
    if pr is None:
        raise HTTPException(status_code=404, detail=f"PR #{pr_number} not found")
    return await analyze_pr(pr=pr, memory_enabled=body.memory_enabled, session=session)


@router.post("/analyses/{analysis_id}/feedback")
async def submit_feedback(
    analysis_id: int,
    body: FeedbackRequest,
    session: Session = Depends(get_session),
) -> dict:
    """Record human reviewer feedback on a warning and retain it in Hindsight."""
    analysis = session.get(StoredAnalysis, analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found")

    report = RiskReport.model_validate_json(analysis.report_json)
    target_warning = next((w for w in report.warnings if w.id == body.warning_id), None)
    if target_warning is None:
        raise HTTPException(status_code=404, detail=f"Warning '{body.warning_id}' not found")

    pr = load_demo_pr(report.pr_number)
    config_keys = (
        parse_unified_diff(pr.unified_diff, pr.service).config_keys_changed if pr else []
    )

    fb = StoredFeedback(
        analysis_id=analysis_id,
        pr_number=report.pr_number,
        service=report.service,
        warning_id=body.warning_id,
        warning_title=target_warning.title,
        config_keys_json=json.dumps(config_keys),
        verdict=body.verdict,
        reason=body.reason,
        reviewer=body.reviewer,
    )
    session.add(fb)
    session.commit()
    session.refresh(fb)

    retained_to_hindsight = False
    try:
        await aretain_feedback(
            analysis_id=analysis_id,
            pr_number=report.pr_number,
            service=report.service,
            warning_id=body.warning_id,
            warning_title=target_warning.title,
            config_keys=config_keys,
            verdict=body.verdict,
            reason=body.reason,
            reviewer=body.reviewer,
        )
        retained_to_hindsight = True
    except Exception as exc:
        logger.warning("Failed retaining feedback to Hindsight: %s", exc)

    return {
        "status": "recorded",
        "feedback_id": fb.id,
        "analysis_id": analysis_id,
        "verdict": body.verdict,
        "retained_to_hindsight": retained_to_hindsight,
    }
