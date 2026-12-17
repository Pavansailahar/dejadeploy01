"""Incident Scribe agent: extracts structured incident facts from Markdown postmortems."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from app import org_profile
from app.llm.groq_client import JsonLLMClient, get_llm_client
from app.llm.prompts import INCIDENT_SCRIBE_SYSTEM_PROMPT, build_incident_scribe_prompt
from app.memory.writers import aretain_incident, format_incident_fact
from app.models.incident import Incident

logger = logging.getLogger(__name__)

_INC_ID_RE = re.compile(r"\b(INC-\d+)\b")
_SEV_RE = re.compile(r"\b(SEV[123])\b", re.IGNORECASE)
_CFG_RE = re.compile(r"\b([A-Z][A-Z0-9_]{3,})\b")
_HANDLE_RE = re.compile(r"@([a-z]+\.[a-z]+)")


def _service_pattern() -> re.Pattern[str]:
    """Build a service-name regex from the active organization profile."""
    names = sorted((re.escape(s) for s in org_profile.service_names()), key=len, reverse=True)
    if not names:
        return re.compile(r"(?!x)x")
    return re.compile(r"\b(" + "|".join(names) + r")\b", re.IGNORECASE)


def _fallback_extract_incident(
    markdown: str,
    incident_id: str | None = None,
    service: str | None = None,
) -> Incident:
    """Deterministic Markdown parser fallback when LLM extraction is unavailable."""
    lines = [ln.strip() for ln in markdown.splitlines() if ln.strip()]
    first_heading = next((ln.lstrip("# ").strip() for ln in lines if ln.startswith("#")), "Postmortem Incident")
    inc_match = _INC_ID_RE.search(markdown)
    inc_id = incident_id or (inc_match.group(1) if inc_match else f"INC-{int(datetime.now(timezone.utc).timestamp()) % 9000 + 1000}")
    sev_match = _SEV_RE.search(markdown)
    severity = sev_match.group(1).upper() if sev_match else "SEV2"
    svc_match = _service_pattern().search(markdown)
    canonical = {s.lower(): s for s in org_profile.service_names()}
    parsed_svc = canonical.get(svc_match.group(1).lower(), svc_match.group(1)) if svc_match else None
    svc = service or parsed_svc or org_profile.default_service()
    handle_match = _HANDLE_RE.search(markdown)
    resolved_by = handle_match.group(1) if handle_match else "on-call"

    ignore = {"SEV1", "SEV2", "SEV3", "ERROR", "WARN", "INFO", "FATAL", "HTTP", "HTTPS", "SQLSTATE", "README"}
    cfg_keys: list[str] = []
    for m in _CFG_RE.finditer(markdown):
        tok = m.group(1)
        if tok not in ignore and not tok.startswith("INC") and tok not in cfg_keys:
            cfg_keys.append(tok)

    def _section_text(name: str) -> str:
        pat = re.compile(rf"##\s*{name}\s*\n(.*?)(?=\n##|\Z)", re.IGNORECASE | re.DOTALL)
        m = pat.search(markdown)
        return m.group(1).strip() if m else ""

    root_cause = _section_text("Root Cause") or _section_text("Summary") or first_heading
    resolution = _section_text("Resolution") or "Mitigated and rolled back offending change."
    impact = _section_text("Impact") or "Production service degradation reported in postmortem."
    error_logs = [ln for ln in lines if ("ERROR" in ln or "FATAL" in ln or "WARN" in ln)][:5]

    return Incident(
        incident_id=inc_id,
        title=first_heading.replace(f"{inc_id}:", "").strip() or first_heading,
        severity=severity,
        service=svc,
        started_at=datetime.now(timezone.utc).isoformat(),
        duration_min=25,
        customer_impact=impact[:400],
        root_cause_commit_sha="manual-pm",
        root_cause_summary=root_cause[:600],
        config_keys=cfg_keys[:6],
        resolution=resolution[:600],
        resolved_by=resolved_by,
        error_logs=error_logs,
        tags=[svc, severity.lower()],
    )


async def extract_and_retain_postmortem(
    markdown: str,
    incident_id: str | None = None,
    service: str | None = None,
    llm_client: JsonLLMClient | None = None,
    hindsight_client=None,
) -> tuple[Incident, str, bool]:
    """Extract structured Incident fields from Markdown and retain into Hindsight."""
    llm = llm_client or get_llm_client()
    extracted, _meta = await llm.complete_json(
        system=INCIDENT_SCRIBE_SYSTEM_PROMPT,
        user=build_incident_scribe_prompt(markdown),
        schema=Incident,
        fallback_factory=lambda _err: _fallback_extract_incident(markdown, incident_id, service),
    )

    if incident_id:
        extracted = extracted.model_copy(update={"incident_id": incident_id})
    if service:
        extracted = extracted.model_copy(update={"service": service})

    facts_text = format_incident_fact(extracted, markdown)
    retained = False
    try:
        await aretain_incident(extracted, markdown, client=hindsight_client)
        retained = True
    except Exception as exc:
        logger.warning("Failed retaining postmortem %s to Hindsight: %s", extracted.incident_id, exc)

    return extracted, facts_text, retained
