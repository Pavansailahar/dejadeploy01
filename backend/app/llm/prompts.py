"""Centralized prompt templates for DéjàDeploy LLM calls."""

from __future__ import annotations

import json
from typing import Any

from app.org_profile import org_display_name


def risk_review_system_prompt() -> str:
    """Return the system prompt for the active organization."""
    org = org_display_name()
    return f"""You are DéjàDeploy, a senior SRE pull-request risk reviewer for {org}.
Analyze the pull request diff and return STRICT JSON matching the requested schema.

Rules:
- Only cite incident IDs (e.g. INC-2041) that explicitly appear in the provided Hindsight memories. Never invent incident IDs.
- If no Hindsight memories are provided (Memory OFF or empty bank), give a brief, conventional code-review assessment based solely on the diff without speculating about past outages.
- If Hindsight memories show reviewer feedback marking a warning as NOT RELEVANT with a valid safeguard present in the diff, do not raise that warning as high risk (or omit/mark it suppressed).
- Suggest concrete fixes and engineers who resolved similar incidents when shown in memory.
- Output valid JSON only — no markdown fences, no prose outside JSON."""


# Backwards-compatible module-level constant (PayKaro default org)
RISK_REVIEW_SYSTEM_PROMPT = risk_review_system_prompt()


def build_risk_review_prompt(
    pr_number: int,
    title: str,
    author: str,
    service: str,
    created_at: str,
    day_of_week: str,
    hour: int,
    diff_summary: str,
    truncated_diff: str,
    config_keys: list[str],
    memory_enabled: bool,
    recalled_memories: list[dict[str, Any]],
    reflect_summary: str | None,
) -> str:
    """Build the user prompt for RiskReport generation."""
    schema_hint = {
        "risk_score": "integer 0-100",
        "risk_level": "LOW | MEDIUM | HIGH | CRITICAL",
        "summary": "concise 1-3 sentence assessment",
        "warnings": [
            {
                "id": "w1",
                "title": "short warning title",
                "detail": "detailed explanation referencing diff & memory",
                "severity": "low | medium | high | critical",
                "evidence": [
                    {
                        "memory_text": "exact recalled fact",
                        "memory_type": "world | experience | observation | mental_model",
                        "source_id": "INC-2041 or null",
                        "relevance": "why this memory applies",
                    }
                ],
                "suggested_fix": "actionable remediation or null",
            }
        ],
        "similar_incidents": ["INC-2041"],
        "suggested_reviewers": ["engineer.handle"],
        "deploy_window_advice": "guidance on when it is safe to deploy",
    }

    if not memory_enabled:
        return (
            f"PR #{pr_number}: {title}\n"
            f"Author: {author} | Service: {service} | Created: {created_at}\n"
            f"Memory Mode: OFF (do not assume any historical incidents; review diff as a generic baseline).\n"
            f"Changed config keys: {config_keys}\n\n"
            f"Diff summary: {diff_summary}\n\n"
            f"Diff:\n{truncated_diff}\n\n"
            f"Return JSON matching:\n{json.dumps(schema_hint, indent=2)}"
        )

    mem_block = json.dumps(recalled_memories[:18], indent=2) if recalled_memories else "[]"
    return (
        f"PR #{pr_number}: {title}\n"
        f"Author: {author} | Service: {service} | Created: {created_at} ({day_of_week} {hour:02d}:00)\n"
        f"Memory Mode: ON\n"
        f"Changed config keys: {config_keys}\n\n"
        f"Diff summary: {diff_summary}\n\n"
        f"Diff:\n{truncated_diff}\n\n"
        f"Hindsight Reflect Opinion:\n{reflect_summary or 'No reflect summary available.'}\n\n"
        f"Hindsight Recalled Memories:\n{mem_block}\n\n"
        f"Return JSON matching:\n{json.dumps(schema_hint, indent=2)}"
    )


REPAIR_SYSTEM_PROMPT = """You repair malformed JSON so it strictly validates against the target JSON schema.
Return ONLY valid JSON, with no markdown code fences or extra text."""


def build_repair_prompt(bad_output: str, error_msg: str, schema_json: dict[str, Any]) -> str:
    """Build a JSON repair prompt containing the validation error and bad output."""
    return (
        f"Validation error:\n{error_msg}\n\n"
        f"Target JSON schema:\n{json.dumps(schema_json, indent=2)[:2500]}\n\n"
        f"Malformed output to fix:\n{bad_output[:3000]}\n\n"
        "Return corrected JSON only."
    )


INCIDENT_SCRIBE_SYSTEM_PROMPT = """You are Incident Scribe for DéjàDeploy.
Extract structured incident facts from a Markdown postmortem into strict JSON.
Return JSON only with fields:
incident_id, title, severity (SEV1|SEV2|SEV3), service, started_at, duration_min (int),
customer_impact, root_cause_commit_sha, root_cause_summary, config_keys (list[str]),
resolution, resolved_by, error_logs (list[str]), tags (list[str])."""


def build_incident_scribe_prompt(markdown: str) -> str:
    """Build prompt to extract structured Incident fields from Markdown."""
    return f"Extract structured incident fields from this postmortem:\n\n{markdown[:6000]}"
