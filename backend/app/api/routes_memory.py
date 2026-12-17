"""Memory stats, memory explorer list, and mental models endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app import org_profile
from app.memory.banks import all_banks
from app.memory.mental_models import aensure_and_refresh_mental_models, aget_mental_models
from app.memory.readers import aget_memory_stats, alist_memories_safe
from app.security import require_admin_token
from app.services.data_loader import load_incidents

router = APIRouter(prefix="/memory", tags=["memory"], dependencies=[Depends(require_admin_token)])


@router.get("/stats")
async def memory_stats() -> dict:
    """Return memory counts per bank and per type, with graceful degraded status if offline."""
    try:
        stats = await aget_memory_stats()
        return {"status": "ok", "banks": all_banks(), **stats}
    except Exception as exc:
        return {
            "status": "degraded",
            "error": str(exc),
            "banks": all_banks(),
            "banks_count": len(all_banks()),
            "totals": {"world": 0, "experience": 0, "observation": 0, "total": 0},
            "per_bank": {},
        }


@router.get("/list")
async def list_memories(
    bank: str = Query(default=""),
    type: str = Query(default=""),
    q: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    """Browse memories stored in Hindsight banks with optional filters."""
    try:
        data = await alist_memories_safe(
            bank_id=bank or None,
            memory_type=type or None,
            search_query=q or None,
            limit=limit,
        )
        return {"status": "ok", "banks": all_banks(), **data}
    except Exception as exc:
        return {"status": "degraded", "error": str(exc), "banks": all_banks(), "total": 0, "items": []}


@router.get("/mental-models/{service}")
async def get_service_mental_models(service: str) -> dict:
    """Return learned mental models and incident timeline data for a service."""
    models = await aget_mental_models(service)
    if not models:
        # Provide deterministic fallback structure if Hindsight mental models aren't populated yet
        svc_incs = [i for i in load_incidents() if i.service == service]
        resolvers = sorted({i.resolved_by for i in svc_incs})
        cfg_keys = sorted({k for i in svc_incs for k in i.config_keys})
        models = [
            {
                "id": f"{service}-breaks",
                "name": f"What breaks {service}",
                "source_query": f"What kinds of changes break {service}?",
                "content": (
                    f"Historical incidents in {service} ({len(svc_incs)} recorded) frequently involve "
                    f"config changes to {', '.join(cfg_keys) or 'core config'}."
                    if svc_incs
                    else f"No incidents recorded yet for {service}."
                ),
                "last_refreshed_at": "",
                "is_stale": True,
            },
            {
                "id": f"{service}-experts",
                "name": f"Go-to people for {service}",
                "source_query": f"Who are the go-to people for {service}?",
                "content": (
                    f"Top incident resolvers: {', '.join('@' + r for r in resolvers)}."
                    if resolvers
                    else "No resolver history yet."
                ),
                "last_refreshed_at": "",
                "is_stale": True,
            },
            {
                "id": f"{service}-windows",
                "name": f"Safe deploy windows for {service}",
                "source_query": f"When is it safe to deploy {service}?",
                "content": (
                    org_profile.risky_window_advice(service, "Friday", 18)
                    or "Prefer weekday daytime windows with canary monitoring."
                ),
                "last_refreshed_at": "",
                "is_stale": True,
            },
        ]

    # Build monthly incidents-over-time series for charts
    monthly: dict[str, int] = {f"2026-{m:02d}": 0 for m in range(6, 12)}
    for inc in load_incidents():
        if inc.service == service:
            ym = inc.started_at[:7]
            if ym in monthly:
                monthly[ym] += 1

    return {
        "service": service,
        "mental_models": models,
        "incidents_over_time": [{"month": k, "incidents": v} for k, v in monthly.items()],
    }


@router.post("/mental-models/refresh")
async def refresh_all_mental_models() -> dict:
    """Trigger mental model creation/refresh across all services."""
    return await aensure_and_refresh_mental_models()
