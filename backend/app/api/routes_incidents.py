"""Incidents and service overview endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.agents.incident_scribe import extract_and_retain_postmortem
from app.db import get_session
from app.models.incident import PostmortemSubmission, StoredIncident
from app.security import require_admin_token
from app.services.data_loader import load_incidents, load_postmortem_md, load_services

router = APIRouter(tags=["incidents"], dependencies=[Depends(require_admin_token)])


@router.get("/incidents")
async def list_incidents(session: Session = Depends(get_session)) -> list[dict]:
    """List incidents from dataset merged with any newly submitted incidents in SQLite."""
    dataset_incs = {i.incident_id: i.model_dump() for i in load_incidents()}
    for inc_id, data in dataset_incs.items():
        data["postmortem_md"] = load_postmortem_md(inc_id)

    stored_rows = session.exec(select(StoredIncident)).all()
    for row in stored_rows:
        dataset_incs[row.incident_id] = {
            "incident_id": row.incident_id,
            "title": row.title,
            "severity": row.severity,
            "service": row.service,
            "started_at": row.started_at,
            "duration_min": row.duration_min,
            "customer_impact": row.customer_impact,
            "root_cause_commit_sha": row.root_cause_commit_sha,
            "root_cause_summary": row.root_cause_summary,
            "config_keys": json.loads(row.config_keys_json),
            "resolution": row.resolution,
            "resolved_by": row.resolved_by,
            "error_logs": json.loads(row.error_logs_json),
            "tags": json.loads(row.tags_json),
            "postmortem_md": row.postmortem_md or load_postmortem_md(row.incident_id),
        }

    items = list(dataset_incs.values())
    items.sort(key=lambda x: x["started_at"], reverse=True)
    return items


@router.post("/incidents")
async def submit_postmortem(
    body: PostmortemSubmission,
    session: Session = Depends(get_session),
) -> dict:
    """Extract facts from a Markdown postmortem using Incident Scribe and retain in Hindsight."""
    if not body.markdown.strip():
        raise HTTPException(status_code=400, detail="Postmortem markdown cannot be empty")

    inc, facts_text, retained = await extract_and_retain_postmortem(
        markdown=body.markdown,
        incident_id=body.incident_id,
        service=body.service,
    )

    existing = session.exec(
        select(StoredIncident).where(StoredIncident.incident_id == inc.incident_id)
    ).first()
    if existing:
        existing.title = inc.title
        existing.severity = inc.severity
        existing.service = inc.service
        existing.root_cause_summary = inc.root_cause_summary
        existing.config_keys_json = json.dumps(inc.config_keys)
        existing.resolution = inc.resolution
        existing.resolved_by = inc.resolved_by
        existing.postmortem_md = body.markdown
        session.add(existing)
    else:
        session.add(
            StoredIncident(
                incident_id=inc.incident_id,
                title=inc.title,
                severity=inc.severity,
                service=inc.service,
                started_at=inc.started_at,
                duration_min=inc.duration_min,
                customer_impact=inc.customer_impact,
                root_cause_commit_sha=inc.root_cause_commit_sha,
                root_cause_summary=inc.root_cause_summary,
                config_keys_json=json.dumps(inc.config_keys),
                resolution=inc.resolution,
                resolved_by=inc.resolved_by,
                error_logs_json=json.dumps(inc.error_logs),
                tags_json=json.dumps(inc.tags),
                postmortem_md=body.markdown,
            )
        )
    session.commit()

    return {
        "incident": inc.model_dump(),
        "extracted_facts": facts_text,
        "retained_to_hindsight": retained,
    }


@router.get("/services")
async def list_services() -> list[dict]:
    """List configured service metadata for the active organization."""
    return load_services()
