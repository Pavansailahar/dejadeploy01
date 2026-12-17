"""SQLModel storage for the admin/security audit trail."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlmodel import Field, SQLModel


class AuditLog(SQLModel, table=True):
    """One audited API action (state-changing request or auth failure)."""

    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(), index=True
    )
    org: str = Field(index=True)
    actor: str = Field(index=True)
    method: str
    path: str
    status_code: int
    duration_ms: int = 0
    client_ip: str = ""
