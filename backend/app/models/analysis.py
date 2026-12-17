"""Schemas and SQLite storage model for PR risk analyses."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field as PydanticField
from sqlmodel import Field, SQLModel


class Evidence(BaseModel):
    """A concrete piece of Hindsight evidence backing a warning."""

    memory_text: str
    memory_type: Literal["world", "experience", "observation", "mental_model"] = "world"
    source_id: str | None = None
    relevance: str = ""


class Warning(BaseModel):
    """An individual risk warning raised on a PR."""

    id: str
    title: str
    detail: str
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    evidence: list[Evidence] = PydanticField(default_factory=list)
    suggested_fix: str | None = None
    suppressed: bool = False
    suppression_reason: str | None = None


class RecalledMemoryItem(BaseModel):
    """Recalled memory entry surfaced to the frontend 'Why?' panel."""

    text: str
    memory_type: Literal["world", "experience", "observation", "mental_model"] = "world"
    source_id: str | None = None
    query: str
    bank_id: str
    chunk_text: str | None = None
    context: str | None = None


class RiskReport(BaseModel):
    """Complete risk analysis output returned by the backend API."""

    analysis_id: int | None = None
    pr_number: int
    service: str
    risk_score: int
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    summary: str
    warnings: list[Warning] = PydanticField(default_factory=list)
    similar_incidents: list[str] = PydanticField(default_factory=list)
    suggested_reviewers: list[str] = PydanticField(default_factory=list)
    deploy_window_advice: str
    memory_used: bool
    memories_consulted: int
    recalled_memories: list[RecalledMemoryItem] = PydanticField(default_factory=list)
    reflect_summary: str | None = None
    band_room_url: str | None = None
    status: Literal["ok", "degraded"] = "ok"
    degraded_reason: str | None = None
    score_breakdown: dict[str, Any] | None = None


class StoredAnalysis(SQLModel, table=True):
    """Persisted PR risk analysis in SQLite."""

    id: int | None = Field(default=None, primary_key=True)
    pr_number: int = Field(index=True)
    service: str = Field(index=True)
    memory_used: bool = Field(index=True)
    risk_score: int
    risk_level: str
    report_json: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
