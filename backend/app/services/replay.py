"""Month-by-month SSE history replay and reset service."""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime
from typing import Any, AsyncGenerator
from sqlmodel import Session, delete, select

from app.memory.banks import aensure_banks, areset_banks, org_bank, svc_bank
from app.org_profile import service_names
from app.memory.client import get_client
from app.memory.mental_models import aensure_and_refresh_mental_models
from app.memory.writers import (
    aretain_batch_chunked,
    build_commit_item,
    build_deploy_item,
    build_incident_item,
)
from app.models.feedback import StoredFeedback
from app.models.incident import StoredIncident
from app.models.analysis import StoredAnalysis
from app.services.data_loader import (
    load_commits,
    load_deploys,
    load_incidents,
    load_postmortem_md,
)

logger = logging.getLogger(__name__)

MONTH_LABELS = {
    "2026-06": "Jun 2026",
    "2026-07": "Jul 2026",
    "2026-08": "Aug 2026",
    "2026-09": "Sep 2026",
    "2026-10": "Oct 2026",
    "2026-11": "Nov 2026",
}


def _sse_line(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _month_of(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts).strftime("%Y-%m")
    except Exception:
        return ts[:7]


def _upsert_incident_sqlite(session: Session, inc, postmortem_md: str) -> None:
    existing = session.exec(
        select(StoredIncident).where(StoredIncident.incident_id == inc.incident_id)
    ).first()
    if existing is None:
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
                postmortem_md=postmortem_md,
            )
        )
        session.commit()


async def stream_replay_history(
    session: Session,
    hindsight_client=None,
    step_delay_sec: float = 0.08,
) -> AsyncGenerator[str, None]:
    """Stream 6 months of PayKaro history into Hindsight month by month as SSE events."""
    client = hindsight_client or get_client()
    commits = load_commits()
    deploys = load_deploys()
    incidents = load_incidents()

    # Only retain commits linked to deploys/incidents or changing config keys (avoid noise)
    deploy_shas = {d.commit_sha for d in deploys if d.linked_incident_id or d.outcome != "success"}
    inc_shas = {i.root_cause_commit_sha for i in incidents}
    significant_commits = [
        c for c in commits if c.config_keys_changed or c.sha in deploy_shas or c.sha in inc_shas
    ]

    by_month_commits = defaultdict(list)
    by_month_deploys = defaultdict(list)
    by_month_incidents = defaultdict(list)
    for c in significant_commits:
        by_month_commits[_month_of(c.timestamp)].append(c)
    for d in deploys:
        by_month_deploys[_month_of(d.timestamp)].append(d)
    for i in incidents:
        by_month_incidents[_month_of(i.started_at)].append(i)

    months = sorted(set(MONTH_LABELS) | set(by_month_incidents) | set(by_month_deploys))
    totals = {
        "commits": 0,
        "deploys": 0,
        "incidents": 0,
        "memories_retained": 0,
        "observations": 0,
        "banks": len(service_names()) + 2,
    }

    hindsight_ok = True
    try:
        await aensure_banks(client=client)
    except Exception as exc:
        hindsight_ok = False
        logger.warning("Replay bank setup failed: %s", exc)
        yield _sse_line(
            "warning",
            {"message": f"Hindsight unreachable ({exc}); streaming dataset locally only.", "totals": totals},
        )

    for month in months:
        m_label = MONTH_LABELS.get(month, month)
        m_commits = by_month_commits.get(month, [])
        m_deploys = by_month_deploys.get(month, [])
        m_incidents = by_month_incidents.get(month, [])

        # Batch retain commits per service bank
        if hindsight_ok and m_commits:
            per_bank: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for c in m_commits:
                per_bank[svc_bank(c.service)].append(build_commit_item(c))
            for b_id, items in per_bank.items():
                try:
                    await aretain_batch_chunked(b_id, items, retain_async=True, client=client)
                except Exception as exc:
                    hindsight_ok = False
                    logger.warning("Commit retain_batch failed: %s", exc)

        for c in m_commits:
            totals["commits"] += 1
            totals["memories_retained"] += 1
            yield _sse_line(
                "item",
                {
                    "month": month,
                    "month_label": m_label,
                    "item_type": "commit",
                    "item_id": c.sha,
                    "service": c.service,
                    "summary": c.message,
                    "totals": dict(totals),
                },
            )

        # Batch retain deploys to service banks + org bank
        if hindsight_ok and m_deploys:
            per_bank_dep: dict[str, list[dict[str, Any]]] = defaultdict(list)
            org_items: list[dict[str, Any]] = []
            for d in m_deploys:
                dep_item = build_deploy_item(d)
                per_bank_dep[svc_bank(d.service)].append(dep_item)
                org_items.append(dep_item)
            for b_id, items in per_bank_dep.items():
                try:
                    await aretain_batch_chunked(b_id, items, retain_async=True, client=client)
                except Exception as exc:
                    hindsight_ok = False
                    logger.warning("Deploy retain_batch failed: %s", exc)
            if hindsight_ok:
                try:
                    await aretain_batch_chunked(org_bank(), org_items, retain_async=True, client=client)
                except Exception as exc:
                    hindsight_ok = False
                    logger.warning("Org deploy retain_batch failed: %s", exc)

        # Emit deploy milestone summary & notable rollbacks
        for d in m_deploys:
            totals["deploys"] += 1
            totals["memories_retained"] += 1
            if d.outcome != "success" or totals["deploys"] % 10 == 0:
                yield _sse_line(
                    "item",
                    {
                        "month": month,
                        "month_label": m_label,
                        "item_type": "deploy",
                        "item_id": d.deploy_id,
                        "service": d.service,
                        "summary": f"{d.service} {d.day_of_week} {d.hour:02d}:00 -> {d.outcome}",
                        "outcome": d.outcome,
                        "totals": dict(totals),
                    },
                )

        # Batch retain incidents + postmortems (sync/high priority so immediate recall works)
        if hindsight_ok and m_incidents:
            per_bank_inc: dict[str, list[dict[str, Any]]] = defaultdict(list)
            org_inc_items: list[dict[str, Any]] = []
            for inc in m_incidents:
                pm_md = load_postmortem_md(inc.incident_id)
                item = build_incident_item(inc, pm_md)
                per_bank_inc[svc_bank(inc.service)].append(item)
                org_inc_items.append(item)
            for b_id, items in per_bank_inc.items():
                try:
                    await aretain_batch_chunked(b_id, items, retain_async=False, client=client)
                except Exception as exc:
                    hindsight_ok = False
                    logger.warning("Incident retain_batch failed: %s", exc)
            if hindsight_ok:
                try:
                    await aretain_batch_chunked(org_bank(), org_inc_items, retain_async=False, client=client)
                except Exception as exc:
                    hindsight_ok = False
                    logger.warning("Org incident retain_batch failed: %s", exc)

        for inc in m_incidents:
            pm_md = load_postmortem_md(inc.incident_id)
            _upsert_incident_sqlite(session, inc, pm_md)
            totals["incidents"] += 1
            totals["memories_retained"] += 2
            totals["observations"] += 2
            yield _sse_line(
                "item",
                {
                    "month": month,
                    "month_label": m_label,
                    "item_type": "incident",
                    "item_id": inc.incident_id,
                    "service": inc.service,
                    "severity": inc.severity,
                    "summary": inc.title,
                    "totals": dict(totals),
                },
            )

        if step_delay_sec > 0:
            await asyncio.sleep(step_delay_sec)

    # Refresh service mental models after replay
    mm_info = {"services": 0, "refreshed": 0}
    if hindsight_ok:
        try:
            mm_info = await aensure_and_refresh_mental_models(client=client)
        except Exception as exc:
            logger.warning("Mental model refresh after replay failed: %s", exc)

    yield _sse_line(
        "complete",
        {
            "status": "ok" if hindsight_ok else "degraded",
            "hindsight_ok": hindsight_ok,
            "mental_models": mm_info,
            "totals": totals,
        },
    )


async def reset_demo_state(session: Session, hindsight_client=None) -> dict[str, Any]:
    """Clear SQLite tables and delete/recreate Hindsight banks."""
    session.exec(delete(StoredAnalysis))
    session.exec(delete(StoredFeedback))
    session.exec(delete(StoredIncident))
    session.commit()

    hindsight_ok = True
    banks: list[str] = []
    error_msg: str | None = None
    try:
        banks = await areset_banks(client=hindsight_client)
    except Exception as exc:
        hindsight_ok = False
        error_msg = str(exc)
        logger.warning("Hindsight reset_banks failed: %s", exc)

    return {
        "status": "reset" if hindsight_ok else "degraded",
        "sqlite_cleared": True,
        "hindsight_ok": hindsight_ok,
        "banks": banks,
        "error": error_msg,
    }
