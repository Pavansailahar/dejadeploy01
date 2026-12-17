"""Live smoke test: retain the newest dataset incident into Hindsight and recall it."""

from __future__ import annotations

import asyncio

from app.config import settings
from app.memory.banks import aensure_banks, svc_bank
from app.memory.client import get_client
from app.memory.readers import arecall_query
from app.memory.writers import aretain_incident
from app.services.data_loader import load_incidents, load_postmortem_md


async def run_smoke() -> None:
    if not settings.has_hindsight_key:
        raise RuntimeError("HINDSIGHT_API_KEY is not configured in .env")

    incidents = load_incidents()
    if not incidents:
        raise RuntimeError("No incidents found in the active dataset")
    inc = incidents[0]
    pm_md = load_postmortem_md(inc.incident_id)
    config_key = inc.config_keys[0] if inc.config_keys else "configuration"

    client = get_client()
    try:
        print(f"Ensuring Hindsight banks at {settings.hindsight_api_url} ...")
        await aensure_banks(client=client)

        print(f"Retaining {inc.incident_id} ...")
        await aretain_incident(inc, pm_md, client=client)

        query = f"Past incidents or rollbacks caused by changing {config_key} in {inc.service}"
        print(f"Recalling from {svc_bank(inc.service)}: {query}")
        recalled = await arecall_query(svc_bank(inc.service), query, client=client)
        print(f"Recalled {len(recalled)} memories:")
        for idx, item in enumerate(recalled[:5], start=1):
            print(f"  {idx}. [{item.memory_type}] ({item.source_id}) {item.text[:180]}")

        assert recalled, "Expected at least one recalled memory!"
        print("Smoke test PASSED.")
    finally:
        await client.aclose()


if __name__ == "__main__":
    asyncio.run(run_smoke())
