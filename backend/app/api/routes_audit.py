"""Admin audit-log query endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.db import get_session
from app.models.audit import AuditLog
from app.security import require_admin_token

router = APIRouter(tags=["audit"], dependencies=[Depends(require_admin_token)])


@router.get("/audit")
async def list_audit(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> list[dict]:
    """List recent audited requests (most recent first)."""
    rows = session.exec(
        select(AuditLog).order_by(AuditLog.id.desc()).offset(offset).limit(limit)  # type: ignore[union-attr]
    ).all()
    return [
        {
            "id": row.id,
            "created_at": row.created_at,
            "org": row.org,
            "actor": row.actor,
            "method": row.method,
            "path": row.path,
            "status_code": row.status_code,
            "duration_ms": row.duration_ms,
            "client_ip": row.client_ip,
        }
        for row in rows
    ]
