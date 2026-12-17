"""Pydantic schemas for commits and deploy events."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CommitRecord(BaseModel):
    """Commit metadata linked to services and config changes."""

    sha: str
    service: str
    author: str
    timestamp: str
    message: str
    files_changed: list[str] = Field(default_factory=list)
    config_keys_changed: list[str] = Field(default_factory=list)
    diff_summary: str = ""


class Deploy(BaseModel):
    """Deployment event with timing and outcome."""

    deploy_id: str
    service: str
    commit_sha: str
    timestamp: str
    day_of_week: str
    hour: int
    deployer: str
    outcome: str
    linked_incident_id: str | None = None
