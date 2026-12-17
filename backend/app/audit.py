"""Audit trail recording for state-changing requests and auth failures."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from fastapi import Request
from sqlmodel import Session
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.models.audit import AuditLog
from app.org_profile import current_org
from app.security import identify_actor

logger = logging.getLogger(__name__)

_AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass
class AuditEvent:
    org: str
    actor: str
    method: str
    path: str
    status_code: int
    duration_ms: int
    client_ip: str


def record_audit(event: AuditEvent) -> None:
    """Persist an audit event using the configured database engine."""
    from app import db as db_module

    with Session(db_module.engine) as session:
        session.add(
            AuditLog(
                org=event.org,
                actor=event.actor,
                method=event.method,
                path=event.path,
                status_code=event.status_code,
                duration_ms=event.duration_ms,
                client_ip=event.client_ip,
            )
        )
        session.commit()


class AuditMiddleware(BaseHTTPMiddleware):
    """Record writes and denied requests in the ``audit_log`` table."""

    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = int((time.perf_counter() - started) * 1000)
        should_log = (
            settings.dejadeploy_audit_enabled
            and (request.method in _AUDITED_METHODS or response.status_code in (401, 403))
        )
        if should_log:
            try:
                record_audit(
                    AuditEvent(
                        org=current_org(),
                        actor=identify_actor(request),
                        method=request.method,
                        path=request.url.path,
                        status_code=response.status_code,
                        duration_ms=duration_ms,
                        client_ip=request.client.host if request.client else "unknown",
                    )
                )
            except Exception as exc:  # never break request handling because auditing failed
                logger.warning("Failed to write audit log: %s", exc)
        return response
