"""Schemas and SQLite storage for human reviewer feedback."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel
from sqlmodel import Field, SQLModel


class FeedbackRequest(BaseModel):
    """Request payload for POST /analyses/{id}/feedback."""

    warning_id: str
    verdict: Literal["relevant", "not_relevant"]
    reason: str = ""
    reviewer: str = "sre.reviewer"


class StoredFeedback(SQLModel, table=True):
    """Persisted feedback event linked to an analysis and warning."""

    id: int | None = Field(default=None, primary_key=True)
    analysis_id: int = Field(index=True)
    pr_number: int = Field(index=True)
    service: str = Field(index=True)
    warning_id: str
    warning_title: str
    config_keys_json: str = "[]"
    verdict: str
    reason: str = ""
    reviewer: str = "sre.reviewer"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
