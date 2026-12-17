"""Hindsight memory readers: parallel recall fan-out, listing, and stats."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any
from hindsight_client import Hindsight

from app.memory.banks import all_banks, feedback_bank, org_bank, svc_bank
from app.memory.client import get_client
from app.models.analysis import RecalledMemoryItem

logger = logging.getLogger(__name__)

_INC_PATTERN = re.compile(r"\bINC-\d+\b")


def _extract_source_id(item: Any) -> str | None:
    doc_id = getattr(item, "document_id", None)
    if doc_id:
        return str(doc_id)
    meta = getattr(item, "metadata", None) or {}
    if isinstance(meta, dict) and meta.get("incident_id"):
        return str(meta["incident_id"])
    text = getattr(item, "text", "") or ""
    match = _INC_PATTERN.search(text)
    return match.group(0) if match else None


def _normalize_memory_type(raw_type: str | None) -> str:
    val = (raw_type or "world").lower()
    if val in ("world", "experience", "observation", "mental_model"):
        return val
    return "world"


async def arecall_query(
    bank_id: str,
    query: str,
    types: list[str] | None = None,
    budget: str = "mid",
    max_tokens: int = 2048,
    client: Hindsight | None = None,
) -> list[RecalledMemoryItem]:
    """Run a single Hindsight recall query and normalize results with chunk evidence."""
    c = client or get_client()
    resp = await c.arecall(
        bank_id=bank_id,
        query=query,
        types=types or ["world", "experience", "observation"],
        budget=budget,
        max_tokens=max_tokens,
        include_chunks=True,
        max_chunk_tokens=400,
    )
    chunks = getattr(resp, "chunks", None) or {}
    items: list[RecalledMemoryItem] = []
    for res in getattr(resp, "results", None) or []:
        chunk_id = getattr(res, "chunk_id", None)
        chunk_text = None
        if chunk_id and isinstance(chunks, dict) and chunk_id in chunks:
            chunk_obj = chunks[chunk_id]
            chunk_text = getattr(chunk_obj, "text", None)
        items.append(
            RecalledMemoryItem(
                text=str(getattr(res, "text", "")),
                memory_type=_normalize_memory_type(getattr(res, "type", None)),  # type: ignore[arg-type]
                source_id=_extract_source_id(res),
                query=query,
                bank_id=bank_id,
                chunk_text=chunk_text,
                context=getattr(res, "context", None),
            )
        )
    return items


async def arecall_for_pr(
    service: str,
    config_keys: list[str],
    files_changed: list[str],
    day_of_week: str,
    hour: int,
    diff_summary: str,
    client: Hindsight | None = None,
) -> tuple[list[RecalledMemoryItem], int]:
    """Run parallel targeted recall queries across service, org, and feedback banks."""
    c = client or get_client()
    tasks: list[Any] = []

    for key in config_keys[:4]:
        q = f"Past incidents or rollbacks caused by changing {key} in {service}"
        tasks.append(arecall_query(svc_bank(service), q, client=c))

    if files_changed:
        files_str = ", ".join(files_changed[:5])
        q_files = f"What went wrong when files {files_str} were changed in {service}?"
        tasks.append(arecall_query(svc_bank(service), q_files, client=c))
    else:
        q_sum = f"Past incidents similar to: {diff_summary[:200]}"
        tasks.append(arecall_query(svc_bank(service), q_sum, client=c))

    q_rev = f"Who has successfully resolved incidents in {service}?"
    tasks.append(arecall_query(org_bank(), q_rev, client=c))

    q_win = f"Deploy outcomes for {service} on {day_of_week} around {hour:02d}:00"
    tasks.append(arecall_query(org_bank(), q_win, client=c))

    keys_str = ", ".join(config_keys) if config_keys else diff_summary[:120]
    q_fb = f"Reviewer feedback not relevant or false positive overrides for {service} {keys_str}"
    tasks.append(arecall_query(feedback_bank(), q_fb, client=c))
    tasks.append(arecall_query(svc_bank(service), q_fb, client=c))

    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    dedup: dict[tuple[str, str | None], RecalledMemoryItem] = {}
    errors = 0
    for res in raw_results:
        if isinstance(res, Exception):
            errors += 1
            logger.warning("Recall query failed: %s", res)
            continue
        for item in res:
            key = (item.text.strip(), item.source_id)
            if key not in dedup:
                dedup[key] = item

    return list(dedup.values()), errors


async def alist_memories_safe(
    bank_id: str | None = None,
    memory_type: str | None = None,
    search_query: str | None = None,
    limit: int = 50,
    offset: int = 0,
    services: list[str] | None = None,
    client: Hindsight | None = None,
) -> dict[str, Any]:
    """List memories from one bank or across all configured banks."""
    c = client or get_client()
    target_banks = [bank_id] if bank_id else all_banks(services)
    collected: list[dict[str, Any]] = []
    total = 0

    for b_id in target_banks:
        try:
            resp = await c.alist_memories(
                bank_id=b_id,
                type=memory_type or None,
                search_query=search_query or None,
                limit=limit,
                offset=offset,
            )
            total += int(getattr(resp, "total", 0) or 0)
            for item in getattr(resp, "items", None) or []:
                if isinstance(item, dict):
                    entry = dict(item)
                elif hasattr(item, "model_dump"):
                    entry = item.model_dump()
                else:
                    entry = {
                        "id": getattr(item, "id", None),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "type", "world"),
                        "context": getattr(item, "context", None),
                        "document_id": getattr(item, "document_id", None),
                        "occurred_start": getattr(item, "occurred_start", None),
                        "metadata": getattr(item, "metadata", None),
                    }
                entry["bank_id"] = b_id
                collected.append(entry)
        except Exception as exc:
            logger.debug("alist_memories skipped bank %s: %s", b_id, exc)

    return {
        "total": total or len(collected),
        "items": collected[:limit],
    }


async def aget_memory_stats(
    services: list[str] | None = None,
    client: Hindsight | None = None,
) -> dict[str, Any]:
    """Aggregate memory counts per bank and per memory type."""
    c = client or get_client()
    banks = all_banks(services)
    per_bank: dict[str, dict[str, int]] = {}
    totals = {"world": 0, "experience": 0, "observation": 0, "total": 0}

    async def _count_bank(b_id: str) -> tuple[str, dict[str, int]]:
        counts = {"world": 0, "experience": 0, "observation": 0, "total": 0}
        for mem_type in ("world", "experience", "observation"):
            try:
                resp = await c.alist_memories(bank_id=b_id, type=mem_type, limit=1)
                n = int(getattr(resp, "total", 0) or 0)
                counts[mem_type] = n
                counts["total"] += n
            except Exception as exc:
                logger.debug("Stats query failed for %s (%s): %s", b_id, mem_type, exc)
        return b_id, counts

    results = await asyncio.gather(*[_count_bank(b) for b in banks], return_exceptions=True)
    for res in results:
        if isinstance(res, Exception):
            continue
        b_id, counts = res
        per_bank[b_id] = counts
        for k in ("world", "experience", "observation", "total"):
            totals[k] += counts[k]

    return {
        "banks_count": len(banks),
        "totals": totals,
        "per_bank": per_bank,
    }
