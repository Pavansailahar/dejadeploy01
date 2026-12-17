"""Hindsight bank definitions, idempotent creation, and reset helpers."""

from __future__ import annotations

import logging
from hindsight_client import Hindsight

from app.memory.client import get_client
from app.org_profile import current_org, service_names

logger = logging.getLogger(__name__)

DEFAULT_SERVICES = service_names()


def svc_bank(service: str) -> str:
    """Return the Hindsight bank ID for a microservice."""
    return f"{current_org()}-svc-{service}"


def org_bank() -> str:
    """Return the org-wide Hindsight bank ID."""
    return f"{current_org()}-org"


def feedback_bank() -> str:
    """Return the human feedback Hindsight bank ID."""
    return f"{current_org()}-feedback"


def all_banks(services: list[str] | None = None) -> list[str]:
    """Return all service banks plus the org and feedback banks."""
    svcs = services or service_names()
    return [svc_bank(s) for s in svcs] + [org_bank(), feedback_bank()]


def _bank_spec(bank_id: str) -> dict[str, object]:
    org = current_org()
    if bank_id == f"{org}-org":
        return {
            "name": f"{org} org reliability memory",
            "mission": (
                f"You are the organization-wide reliability memory for {org}. "
                "Track cross-service outage patterns, deploy-window rollback rates by day and hour, "
                "and which engineers successfully resolved incidents in each service."
            ),
            "skepticism": 4,
            "literalism": 3,
            "empathy": 2,
        }
    if bank_id == f"{org}-feedback":
        return {
            "name": f"{org} reviewer feedback memory",
            "mission": (
                f"You are the reviewer feedback memory for {org}. "
                "Remember every human verdict ('relevant' or 'not_relevant'), the exact warning title, "
                "config keys, and reason so DéjàDeploy stops raising false-positive warnings."
            ),
            "skepticism": 3,
            "literalism": 4,
            "empathy": 3,
        }
    svc = bank_id.removeprefix(f"{org}-svc-")
    return {
        "name": f"{svc} reliability memory",
        "mission": (
            f"You are the reliability memory of {org}'s {svc}. "
            "Track every code/config change, deploy outcome, incident, root cause, fix, "
            "and who fixed it. Prioritise causal links between config changes and incidents."
        ),
        "skepticism": 4,
        "literalism": 3,
        "empathy": 2,
    }


async def aensure_bank(bank_id: str, client: Hindsight | None = None) -> None:
    """Idempotently create or update a Hindsight bank with its mission and disposition."""
    c = client or get_client()
    spec = _bank_spec(bank_id)
    try:
        await c.acreate_bank(
            bank_id=bank_id,
            name=str(spec["name"]),
            mission=str(spec["mission"]),
            reflect_mission=str(spec["mission"]),
            disposition_skepticism=int(spec["skepticism"]),
            disposition_literalism=int(spec["literalism"]),
            disposition_empathy=int(spec["empathy"]),
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "already exists" in msg or "409" in msg:
            logger.debug("Bank %s already exists", bank_id)
        else:
            raise


async def aensure_banks(services: list[str] | None = None, client: Hindsight | None = None) -> list[str]:
    """Ensure all DéjàDeploy banks exist in Hindsight."""
    c = client or get_client()
    banks = all_banks(services)
    for bank_id in banks:
        await aensure_bank(bank_id, client=c)
    return banks


async def areset_banks(services: list[str] | None = None, client: Hindsight | None = None) -> list[str]:
    """Delete and recreate all DéjàDeploy banks in Hindsight."""
    c = client or get_client()
    banks = all_banks(services)
    for bank_id in banks:
        try:
            await c.adelete_bank(bank_id)
        except Exception as exc:
            msg = str(exc).lower()
            if "404" in msg or "not found" in msg:
                logger.debug("Bank %s did not exist during reset", bank_id)
            else:
                logger.warning("Failed deleting bank %s during reset: %s", bank_id, exc)
    await aensure_banks(services, client=c)
    return banks


def ensure_banks(services: list[str] | None = None, client: Hindsight | None = None) -> list[str]:
    """Synchronous helper to ensure all DéjàDeploy banks exist."""
    import asyncio

    return asyncio.run(aensure_banks(services=services, client=client))
