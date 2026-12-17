"""Hindsight mental model creation, refresh, and retrieval per service."""

from __future__ import annotations

import logging
from typing import Any
from hindsight_client import Hindsight

from app.memory.banks import aensure_bank, svc_bank
from app.memory.client import get_client
from app.org_profile import service_names

logger = logging.getLogger(__name__)


def _mental_model_specs(service: str) -> list[dict[str, str]]:
    return [
        {
            "id": f"{service}-breaks",
            "name": f"What breaks {service}",
            "source_query": (
                f"What kinds of code or config changes cause incidents or rollbacks in {service}, "
                "and what fixes resolved them?"
            ),
        },
        {
            "id": f"{service}-experts",
            "name": f"Go-to people for {service}",
            "source_query": f"Who are the engineers and SREs who have resolved incidents in {service}?",
        },
        {
            "id": f"{service}-windows",
            "name": f"Safe deploy windows for {service}",
            "source_query": (
                f"When is it safe or risky to deploy {service} based on historical deploy outcomes "
                "by day of week and hour?"
            ),
        },
    ]


async def aensure_and_refresh_mental_models(
    services: list[str] | None = None,
    client: Hindsight | None = None,
) -> dict[str, int]:
    """Create (if missing) and trigger refresh for all service mental models."""
    c = client or get_client()
    targets = services or service_names()
    refreshed = 0

    for service in targets:
        bank_id = svc_bank(service)
        await aensure_bank(bank_id, client=c)
        existing_ids: set[str] = set()
        try:
            listed = await c.alist_mental_models(bank_id=bank_id, detail="basic")
            for mm in getattr(listed, "items", None) or []:
                mm_id = getattr(mm, "id", None)
                if mm_id:
                    existing_ids.add(str(mm_id))
        except Exception as exc:
            logger.debug("Could not list mental models for %s: %s", bank_id, exc)

        for spec in _mental_model_specs(service):
            mm_id = spec["id"]
            if mm_id not in existing_ids:
                try:
                    await c.acreate_mental_model(
                        bank_id=bank_id,
                        id=mm_id,
                        name=spec["name"],
                        source_query=spec["source_query"],
                        max_tokens=1024,
                    )
                    refreshed += 1
                    continue
                except Exception as exc:
                    if "already exists" not in str(exc).lower() and "409" not in str(exc):
                        logger.warning("Failed creating mental model %s: %s", mm_id, exc)
                        continue
            try:
                await c.arefresh_mental_model(bank_id=bank_id, mental_model_id=mm_id)
                refreshed += 1
            except Exception as exc:
                logger.warning("Failed refreshing mental model %s: %s", mm_id, exc)

    return {"services": len(targets), "refreshed": refreshed}


async def aget_mental_models(
    service: str,
    client: Hindsight | None = None,
) -> list[dict[str, Any]]:
    """Fetch mental models for a service bank."""
    c = client or get_client()
    bank_id = svc_bank(service)
    try:
        listed = await c.alist_mental_models(bank_id=bank_id, detail="full")
        out: list[dict[str, Any]] = []
        for mm in getattr(listed, "items", None) or []:
            out.append(
                {
                    "id": getattr(mm, "id", ""),
                    "name": getattr(mm, "name", ""),
                    "source_query": getattr(mm, "source_query", ""),
                    "content": getattr(mm, "content", "") or "",
                    "last_refreshed_at": str(getattr(mm, "last_refreshed_at", "") or ""),
                    "is_stale": bool(getattr(mm, "is_stale", False)),
                }
            )
        return out
    except Exception as exc:
        logger.warning("Failed listing mental models for %s: %s", bank_id, exc)
        return []
