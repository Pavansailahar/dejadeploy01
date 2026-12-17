"""Hindsight memory writers for incidents, deploys, commits, feedback, and analyses."""

from __future__ import annotations

import logging
from typing import Any
from hindsight_client import Hindsight

from app.memory.banks import aensure_bank, feedback_bank, org_bank, svc_bank
from app.memory.client import get_client
from app.models.analysis import RiskReport
from app.models.deploy import CommitRecord, Deploy
from app.models.incident import Incident

logger = logging.getLogger(__name__)


def format_incident_fact(inc: Incident, postmortem_md: str = "") -> str:
    """Convert an Incident and optional Markdown postmortem into rich natural-language facts."""
    keys = ", ".join(inc.config_keys) if inc.config_keys else "configuration"
    logs = "\n".join(inc.error_logs[:5])
    parts = [
        f"Incident {inc.incident_id} ({inc.severity}) on {inc.service} started {inc.started_at}, "
        f"lasted {inc.duration_min} minutes. Title: {inc.title}.",
        f"Customer impact: {inc.customer_impact}.",
        f"Root cause: commit {inc.root_cause_commit_sha} changed {keys}. {inc.root_cause_summary}",
        f"Resolution: {inc.resolution} Resolved by @{inc.resolved_by}.",
    ]
    if logs:
        parts.append(f"Key error logs:\n{logs}")
    if postmortem_md.strip():
        parts.append(f"Postmortem:\n{postmortem_md.strip()[:2500]}")
    return "\n\n".join(parts)


def format_deploy_fact(deploy: Deploy) -> str:
    """Convert a Deploy record into a natural-language fact capturing timing and outcome."""
    linked = f" Linked incident: {deploy.linked_incident_id}." if deploy.linked_incident_id else ""
    return (
        f"Deploy {deploy.deploy_id} of {deploy.service} by @{deploy.deployer} "
        f"on {deploy.day_of_week} at {deploy.hour:02d}:00 ({deploy.timestamp}) "
        f"for commit {deploy.commit_sha} resulted in outcome={deploy.outcome}.{linked}"
    )


def format_commit_fact(commit: CommitRecord) -> str:
    """Convert a CommitRecord into a natural-language fact."""
    keys = ", ".join(commit.config_keys_changed) if commit.config_keys_changed else "none"
    files = ", ".join(commit.files_changed) if commit.files_changed else "none"
    return (
        f"Commit {commit.sha} in {commit.service} by @{commit.author} at {commit.timestamp}: "
        f"'{commit.message}'. Files changed: {files}. Config keys changed: {keys}. "
        f"Summary: {commit.diff_summary}"
    )


def build_incident_item(inc: Incident, postmortem_md: str = "") -> dict[str, Any]:
    """Build a retain_batch item dictionary for an incident."""
    return {
        "content": format_incident_fact(inc, postmortem_md),
        "context": "incident_postmortem",
        "timestamp": inc.started_at,
        "document_id": inc.incident_id,
        "metadata": {
            "type": "incident",
            "incident_id": inc.incident_id,
            "service": inc.service,
            "severity": inc.severity,
            "resolved_by": inc.resolved_by,
        },
        "tags": [inc.service, inc.severity.lower(), *inc.config_keys],
    }


def build_deploy_item(deploy: Deploy) -> dict[str, Any]:
    """Build a retain_batch item dictionary for a deploy."""
    tags = [deploy.service, deploy.outcome, deploy.day_of_week.lower()]
    if deploy.linked_incident_id:
        tags.append(deploy.linked_incident_id)
    return {
        "content": format_deploy_fact(deploy),
        "context": "deploy_outcome",
        "timestamp": deploy.timestamp,
        "document_id": deploy.deploy_id,
        "metadata": {
            "type": "deploy",
            "deploy_id": deploy.deploy_id,
            "service": deploy.service,
            "outcome": deploy.outcome,
            "day_of_week": deploy.day_of_week,
            "hour": str(deploy.hour),
        },
        "tags": tags,
    }


def build_commit_item(commit: CommitRecord) -> dict[str, Any]:
    """Build a retain_batch item dictionary for a commit."""
    return {
        "content": format_commit_fact(commit),
        "context": "config_commit",
        "timestamp": commit.timestamp,
        "document_id": f"commit-{commit.sha}",
        "metadata": {
            "type": "commit",
            "sha": commit.sha,
            "service": commit.service,
            "author": commit.author,
        },
        "tags": [commit.service, *commit.config_keys_changed],
    }


async def aretain_incident(
    inc: Incident,
    postmortem_md: str = "",
    client: Hindsight | None = None,
) -> None:
    """Retain an incident and its postmortem into both the service bank and org bank."""
    c = client or get_client()
    item = build_incident_item(inc, postmortem_md)
    for bank_id in (svc_bank(inc.service), org_bank()):
        await aensure_bank(bank_id, client=c)
        await c.aretain(
            bank_id=bank_id,
            content=item["content"],
            context=item["context"],
            timestamp=item["timestamp"],
            document_id=item["document_id"],
            metadata=item["metadata"],
            tags=item["tags"],
        )


async def aretain_deploy(deploy: Deploy, client: Hindsight | None = None) -> None:
    """Retain a deploy event into the service bank and org bank."""
    c = client or get_client()
    item = build_deploy_item(deploy)
    for bank_id in (svc_bank(deploy.service), org_bank()):
        await aensure_bank(bank_id, client=c)
        await c.aretain(
            bank_id=bank_id,
            content=item["content"],
            context=item["context"],
            timestamp=item["timestamp"],
            document_id=item["document_id"],
            metadata=item["metadata"],
            tags=item["tags"],
        )


async def aretain_commit(commit: CommitRecord, client: Hindsight | None = None) -> None:
    """Retain an incident-linked or config-changing commit into its service bank."""
    c = client or get_client()
    item = build_commit_item(commit)
    bank_id = svc_bank(commit.service)
    await aensure_bank(bank_id, client=c)
    await c.aretain(
        bank_id=bank_id,
        content=item["content"],
        context=item["context"],
        timestamp=item["timestamp"],
        document_id=item["document_id"],
        metadata=item["metadata"],
        tags=item["tags"],
    )


async def aretain_feedback(
    analysis_id: int,
    pr_number: int,
    service: str,
    warning_id: str,
    warning_title: str,
    config_keys: list[str],
    verdict: str,
    reason: str,
    reviewer: str,
    client: Hindsight | None = None,
) -> None:
    """Retain human reviewer feedback so future PR reviews adapt."""
    c = client or get_client()
    keys_str = ", ".join(config_keys) if config_keys else "general"
    if verdict == "not_relevant":
        text = (
            f"Reviewer feedback (NOT RELEVANT / FALSE POSITIVE) on PR #{pr_number} for {service} "
            f"by @{reviewer}: Warning '{warning_title}' regarding config keys [{keys_str}] "
            f"was marked NOT RELEVANT and should be suppressed in future similar PRs. "
            f"Reason: {reason or 'Safeguard already present.'}"
        )
    else:
        text = (
            f"Reviewer feedback (CONFIRMED RELEVANT) on PR #{pr_number} for {service} "
            f"by @{reviewer}: Warning '{warning_title}' regarding [{keys_str}] was confirmed valid. "
            f"Reason: {reason or 'Accurate risk warning.'}"
        )

    doc_id = f"feedback-{analysis_id}-{warning_id}"
    meta = {
        "type": "feedback",
        "verdict": verdict,
        "service": service,
        "warning_id": warning_id,
        "pr_number": str(pr_number),
        "reviewer": reviewer,
    }
    tags = [service, f"verdict:{verdict}", *config_keys]
    for bank_id in (feedback_bank(), svc_bank(service)):
        await aensure_bank(bank_id, client=c)
        await c.aretain(
            bank_id=bank_id,
            content=text,
            context="reviewer_feedback",
            document_id=doc_id,
            metadata=meta,
            tags=tags,
        )


async def aretain_analysis(report: RiskReport, client: Hindsight | None = None) -> None:
    """Retain the agent's own PR review verdict as experience memory."""
    c = client or get_client()
    bank_id = svc_bank(report.service)
    await aensure_bank(bank_id, client=c)
    warn_titles = "; ".join(w.title for w in report.warnings) or "none"
    inc_str = ", ".join(report.similar_incidents) or "none"
    text = (
        f"DéjàDeploy review experience for PR #{report.pr_number} on {report.service}: "
        f"Assigned risk={report.risk_level} ({report.risk_score}/100). "
        f"Summary: {report.summary}. Warnings: {warn_titles}. "
        f"Matched incidents: {inc_str}. Suggested reviewers: {', '.join(report.suggested_reviewers) or 'none'}."
    )
    await c.aretain(
        bank_id=bank_id,
        content=text,
        context="agent_experience",
        document_id=f"analysis-pr-{report.pr_number}-{report.analysis_id or 'latest'}",
        metadata={
            "type": "agent_experience",
            "pr_number": str(report.pr_number),
            "service": report.service,
            "risk_level": report.risk_level,
        },
        tags=[report.service, f"pr-{report.pr_number}"],
    )


async def aretain_batch_chunked(
    bank_id: str,
    items: list[dict[str, Any]],
    retain_async: bool = False,
    chunk_size: int = 25,
    client: Hindsight | None = None,
) -> int:
    """Retain items in chunks using Hindsight's retain_batch endpoint."""
    if not items:
        return 0
    c = client or get_client()
    await aensure_bank(bank_id, client=c)
    total = 0
    for start in range(0, len(items), chunk_size):
        batch = items[start : start + chunk_size]
        await c.aretain_batch(bank_id=bank_id, items=batch, retain_async=retain_async)
        total += len(batch)
    return total
