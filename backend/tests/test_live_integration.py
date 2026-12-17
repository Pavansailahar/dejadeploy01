"""Optional live integration checks against real Hindsight Cloud and LLM providers.

Skipped by default. Run with real keys in ``.env`` and::

    DEJADEPLOY_LIVE_TEST=1 pytest -q tests/test_live_integration.py
"""

import os
import pytest
from pydantic import BaseModel

from app.config import settings

pytestmark = pytest.mark.skipif(
    os.getenv("DEJADEPLOY_LIVE_TEST") != "1",
    reason="Set DEJADEPLOY_LIVE_TEST=1 with real Hindsight/LLM keys to run live checks",
)


@pytest.mark.asyncio
async def test_live_hindsight_reachable() -> None:
    from app.memory.client import acheck_hindsight_health

    assert settings.has_hindsight_key, "HINDSIGHT_API_KEY must be configured"
    assert await acheck_hindsight_health() is True


@pytest.mark.asyncio
async def test_live_llm_returns_valid_json() -> None:
    from app.llm.groq_client import JsonLLMClient

    class _Ping(BaseModel):
        ok: bool

    assert settings.has_groq_key or settings.has_openrouter_key, "An LLM API key must be configured"
    client = JsonLLMClient()
    out, meta = await client.complete_json(
        system='Return strictly JSON: {"ok": true}.',
        user="Return JSON now.",
        schema=_Ping,
        fallback_factory=lambda _err: _Ping(ok=False),
    )
    assert meta.degraded is False
    assert out.ok is True
