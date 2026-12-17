"""Singleton Hindsight client wrapper with availability helpers."""

from __future__ import annotations

import logging
from hindsight_client import Hindsight

from app.config import settings

logger = logging.getLogger(__name__)

_client: Hindsight | None = None


def get_client() -> Hindsight:
    """Return a singleton Hindsight client configured from settings."""
    global _client
    if _client is None:
        _client = Hindsight(
            base_url=settings.hindsight_api_url,
            api_key=settings.hindsight_api_key,
            timeout=60.0,
        )
    return _client


def reset_client() -> None:
    """Reset cached client singleton (useful in tests)."""
    global _client
    _client = None


async def acheck_hindsight_health() -> bool:
    """Probe Hindsight connectivity cheaply; returns False on error."""
    if not settings.has_hindsight_key:
        return False
    try:
        client = get_client()
        await client.aget_version()
        return True
    except Exception as exc:
        logger.warning("Hindsight health check failed: %s", exc)
        return False
