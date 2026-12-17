"""Deterministic + LLM blended risk scoring and feedback suppression."""

from __future__ import annotations

import re
from app import org_profile
from app.models.analysis import RecalledMemoryItem, Warning
from app.services.diff_parser import ParsedDiff

_INC_RE = re.compile(r"\bINC-\d+\b")


def score_to_level(score: int) -> str:
    """Convert a 0-100 risk score into LOW / MEDIUM / HIGH / CRITICAL."""
    if score >= 85:
        return "CRITICAL"
    if score >= 60:
        return "HIGH"
    if score >= 30:
        return "MEDIUM"
    return "LOW"


def extract_incident_ids_from_memories(recalled: list[RecalledMemoryItem]) -> set[str]:
    """Return every incident ID actually present in recalled Hindsight memories."""
    found: set[str] = set()
    for item in recalled:
        if item.source_id and _INC_RE.fullmatch(item.source_id.strip()):
            found.add(item.source_id.strip())
        for m in _INC_RE.finditer(item.text):
            found.add(m.group(0))
        if item.chunk_text:
            for m in _INC_RE.finditer(item.chunk_text):
                found.add(m.group(0))
    return found


def has_negative_feedback_match(
    recalled: list[RecalledMemoryItem],
    service: str,
    config_keys: list[str],
    suppressed_keys_from_db: set[str] | None = None,
    parsed: ParsedDiff | None = None,
) -> tuple[bool, str | None]:
    """Detect whether reviewer feedback explicitly marked warnings on these keys/service as not relevant."""
    if suppressed_keys_from_db:
        overlap = set(config_keys) & suppressed_keys_from_db
        if overlap:
            return True, f"Suppressed by prior reviewer feedback on {', '.join(sorted(overlap))}"

    safeguards = org_profile.feedback_safeguards()
    for item in recalled:
        text_lower = item.text.lower()
        is_feedback = (
            item.context == "reviewer_feedback"
            or "not relevant" in text_lower
            or "false positive" in text_lower
        )
        if not is_feedback:
            continue
        if service.lower() not in text_lower:
            continue

        # Safeguard validation: don't apply feedback if the stated mitigation is absent in this PR
        if parsed is not None:
            missing_safeguard = False
            for guard_key in safeguards:
                if guard_key in text_lower and guard_key not in parsed.safeguards_detected:
                    missing_safeguard = True
                    break
            if missing_safeguard:
                continue

        if not config_keys or any(k.lower() in text_lower for k in config_keys):
            return True, item.text
    return False, None


def extract_change_relevant_memories(
    recalled: list[RecalledMemoryItem],
    parsed: ParsedDiff,
) -> list[RecalledMemoryItem]:
    """Filter recalled memories to those specifically matching the PR's changed files or config keys."""
    if not recalled:
        return []
    code_files = [
        f.lower()
        for f in parsed.files_changed
        if not f.lower().endswith((".md", ".txt", ".rst")) and "readme" not in f.lower()
    ]
    key_tokens = [k.lower() for k in parsed.config_keys_changed]
    relevant: list[RecalledMemoryItem] = []
    for item in recalled:
        q_l = item.query.lower()
        # Exclude pure reviewer/deploy-window queries unless they match a changed key or file
        is_meta_query = q_l.startswith("who has successfully resolved") or q_l.startswith("deploy outcomes for")
        text_l = item.text.lower()
        key_hit = any(k in text_l for k in key_tokens)
        file_hit = any(f in text_l or f.rsplit("/", 1)[-1] in text_l for f in code_files)
        if not is_meta_query and (key_hit or file_hit):
            relevant.append(item)
    return relevant


def compute_deterministic_score(
    service: str,
    parsed: ParsedDiff,
    day_of_week: str,
    hour: int,
    recalled: list[RecalledMemoryItem],
    memory_enabled: bool,
    feedback_suppressed: bool = False,
) -> int:
    """Compute the 0-100 deterministic signal score."""
    if not memory_enabled:
        # Memory-OFF baseline: generic static score unrelated to incident history
        return 18 if parsed.config_keys_changed else 10

    if not recalled:
        # Empty memory bank: honest low baseline without hallucinated risk
        return 15 if parsed.config_keys_changed else 8

    change_memories = extract_change_relevant_memories(recalled, parsed)
    if not change_memories and not org_profile.is_risky_window(service, day_of_week, hour):
        # Routine/docs/logging PR with no historical match to changed files or config keys
        return 14

    score = 12
    matched_incidents = extract_incident_ids_from_memories(change_memories)

    # 1. Incident match weight
    sev1_hits = sum(1 for m in change_memories if "sev1" in m.text.lower())
    sev2_hits = sum(1 for m in change_memories if "sev2" in m.text.lower())
    score += min(45, len(matched_incidents) * 14 + sev1_hits * 8 + sev2_hits * 4)

    # 2. Historical config-key correlation (from org profile)
    risky_keys = [k for k in parsed.config_keys_changed if k in org_profile.high_risk_keys()]
    if risky_keys:
        mem_blob = " ".join(m.text.lower() for m in change_memories)
        confirmed_keys = [k for k in risky_keys if k.lower() in mem_blob]
        score += min(30, len(confirmed_keys) * 18)

    # 2b. Key/safeguard combinations: risky key changed without its configured safeguard
    profile = org_profile.get_profile()
    for key, guard_key in profile.key_safeguards.items():
        if key in parsed.config_keys_changed and guard_key not in parsed.safeguards_detected:
            mem_blob = " ".join(m.text.lower() for m in change_memories)
            guard_tokens = (guard_key, *profile.feedback_safeguards.get(guard_key, ()))
            if any(tok in mem_blob for tok in guard_tokens) or key.lower() in mem_blob:
                score += 20
            break

    # 3. Deploy timing signal (org-configured risky windows)
    if org_profile.is_risky_window(service, day_of_week, hour):
        mem_blob = " ".join(m.text.lower() for m in recalled)
        if "friday" in mem_blob or "rolled_back" in mem_blob or "rolled back" in mem_blob:
            score += 18

    # 4. Feedback suppression reduction
    if feedback_suppressed:
        score = max(12, score - 55)

    return max(0, min(100, score))


def blend_risk_score(
    llm_score: int,
    deterministic_score: int,
    memory_enabled: bool,
    recalled: list[RecalledMemoryItem],
    feedback_suppressed: bool = False,
) -> int:
    """Blend LLM score (60%) and deterministic score (40%) using one fixed formula.

    The same weighted formula applies in every mode — there are no artificial
    caps or minimum floors, so the Memory ON vs OFF comparison reflects the
    actual inputs rather than post-processing. The extra parameters are kept
    for call-site compatibility.
    """
    llm_clamped = max(0, min(100, llm_score))
    det_clamped = max(0, min(100, deterministic_score))
    return max(0, min(100, round(0.6 * llm_clamped + 0.4 * det_clamped)))


def apply_hallucination_guard(
    similar_incidents: list[str],
    warnings: list[Warning],
    allowed_incident_ids: set[str],
) -> tuple[list[str], list[Warning]]:
    """Strip any incident IDs not backed by recalled Hindsight memories."""
    filtered_incidents: list[str] = []
    for inc in similar_incidents:
        inc_clean = inc.strip().upper()
        if inc_clean in allowed_incident_ids and inc_clean not in filtered_incidents:
            filtered_incidents.append(inc_clean)

    # Also ensure recalled hero incidents are represented if warnings cite them
    cleaned_warnings: list[Warning] = []
    for w in warnings:
        kept_evidence = []
        for ev in w.evidence:
            src = ev.source_id.strip().upper() if ev.source_id else None
            if src and _INC_RE.fullmatch(src) and src not in allowed_incident_ids:
                ev = ev.model_copy(update={"source_id": None})
            kept_evidence.append(ev)
        cleaned_warnings.append(w.model_copy(update={"evidence": kept_evidence}))

    return filtered_incidents, cleaned_warnings
