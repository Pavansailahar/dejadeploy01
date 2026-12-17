"""Pydantic schemas for pull requests and analysis requests."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PullRequest(BaseModel):
    """Pull request representation with unified diff."""

    pr_number: int
    title: str
    author: str
    service: str
    base_branch: str = "main"
    head_branch: str = ""
    created_at: str
    unified_diff: str


class AnalyzePRRequest(BaseModel):
    """Request body for POST /prs/{n}/analyze."""

    memory_enabled: bool = True


class AnalyzeDiffRequest(BaseModel):
    """Request body for POST /analyze (used by GitHub Action)."""

    pr_number: int = 0
    title: str = "Pull Request"
    author: str = "unknown"
    service: str | None = None
    base_branch: str = "main"
    created_at: str | None = None
    unified_diff: str = Field(min_length=1, max_length=200_000)
    memory_enabled: bool = True
