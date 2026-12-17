"""GitHub Action arbitrary-diff analysis endpoint."""

from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import org_profile
from app.agents.risk_reviewer import analyze_pr
from app.db import get_session
from app.models.analysis import RiskReport
from app.models.pull_request import AnalyzeDiffRequest, PullRequest
from app.security import require_analyze_token
from app.services.diff_parser import parse_unified_diff

router = APIRouter(tags=["github-action"])


@router.post("/analyze", response_model=RiskReport, dependencies=[Depends(require_analyze_token)])
async def analyze_arbitrary_diff(
    body: AnalyzeDiffRequest,
    session: Session = Depends(get_session),
) -> RiskReport:
    """Analyze an arbitrary unified diff (invoked by GitHub Actions)."""
    fallback_service = org_profile.default_service()
    parsed = parse_unified_diff(body.unified_diff, default_service=body.service or fallback_service)
    service = body.service or (parsed.services_touched[0] if parsed.services_touched else fallback_service)
    pr = PullRequest(
        pr_number=body.pr_number,
        title=body.title,
        author=body.author,
        service=service,
        base_branch=body.base_branch,
        created_at=body.created_at or datetime.now(timezone.utc).isoformat(),
        unified_diff=body.unified_diff,
    )
    return await analyze_pr(pr=pr, memory_enabled=body.memory_enabled, session=session)
