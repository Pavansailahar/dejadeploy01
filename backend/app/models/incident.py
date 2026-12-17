"""Pydantic and SQLModel schemas for incidents and postmortems."""

from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field as PydanticField
from sqlmodel import Field, SQLModel


class Incident(BaseModel):
    """Incident record loaded from synthetic data or submitted via Incident Scribe."""

    incident_id: str
    title: str
    severity: str
    service: str
    started_at: str
    duration_min: int
    customer_impact: str
    root_cause_commit_sha: str = ""
    root_cause_summary: str
    config_keys: list[str] = PydanticField(default_factory=list)
    resolution: str
    resolved_by: str
    error_logs: list[str] = PydanticField(default_factory=list)
    tags: list[str] = PydanticField(default_factory=list)


class PostmortemSubmission(BaseModel):
    """Markdown postmortem submission payload for POST /incidents."""

    markdown: str
    incident_id: str | None = None
    service: str | None = None


class StoredIncident(SQLModel, table=True):
    """SQLite record of incidents submitted or retained."""

    id: int | None = Field(default=None, primary_key=True)
    incident_id: str = Field(index=True, unique=True)
    title: str
    severity: str
    service: str = Field(index=True)
    started_at: str
    duration_min: int = 0
    customer_impact: str = ""
    root_cause_commit_sha: str = ""
    root_cause_summary: str = ""
    config_keys_json: str = "[]"
    resolution: str = ""
    resolved_by: str = ""
    error_logs_json: str = "[]"
    tags_json: str = "[]"
    postmortem_md: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
