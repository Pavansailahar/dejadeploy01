"""Unified diff parser extracting files, services, config keys, and bounded summaries."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app import org_profile

_FILE_RE = re.compile(r"^\+\+\+\s+b/(.+)$", re.MULTILINE)
_GIT_FILE_RE = re.compile(r"^diff --git a/(\S+)\s+b/(\S+)$", re.MULTILINE)
_CONFIG_KEY_RE = re.compile(r"\b([A-Z][A-Z0-9_]{2,}|max_client_conn|default_pool_size|pool_size)\b")


@dataclass
class ParsedDiff:
    """Structured features extracted from a unified git diff."""

    files_changed: list[str] = field(default_factory=list)
    services_touched: list[str] = field(default_factory=list)
    config_keys_changed: list[str] = field(default_factory=list)
    pgbouncer_changed: bool = False
    safeguards_detected: list[str] = field(default_factory=list)
    added_lines: list[str] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)
    truncated_diff: str = ""
    diff_summary: str = ""
    was_truncated: bool = False


def infer_services_from_file(path: str) -> list[str]:
    """Infer configured service(s) referenced by a file path."""
    lower = path.lower()
    matched: list[str] = []
    for svc, kws in org_profile.service_keywords().items():
        if any(kw in lower for kw in kws):
            matched.append(svc)
    return matched


def parse_unified_diff(
    diff_text: str,
    default_service: str | None = None,
    max_chars: int = 12000,
) -> ParsedDiff:
    """Parse files, touched services, config keys, and safe summary from a unified diff."""
    files: list[str] = []
    seen_files: set[str] = set()

    for m in _GIT_FILE_RE.finditer(diff_text):
        path = m.group(2).strip()
        if path != "/dev/null" and path not in seen_files:
            seen_files.add(path)
            files.append(path)

    for m in _FILE_RE.finditer(diff_text):
        path = m.group(1).strip()
        if path != "/dev/null" and path not in seen_files:
            seen_files.add(path)
            files.append(path)

    added: list[str] = []
    removed: list[str] = []
    changed_keys: list[str] = []
    seen_keys: set[str] = set()

    ignore_tokens = {"HEAD", "NULL", "TRUE", "FALSE", "INFO", "WARN", "ERROR", "FATAL", "HTTP", "HTTPS", "JSON", "README", "TODO", "UTF"}

    for line in diff_text.splitlines():
        if line.startswith("+++") or line.startswith("---") or line.startswith("diff --git") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            body = line[1:]
            added.append(body)
            for km in _CONFIG_KEY_RE.finditer(body):
                key = km.group(1)
                if key not in ignore_tokens and key not in seen_keys:
                    seen_keys.add(key)
                    changed_keys.append(key)
        elif line.startswith("-"):
            body = line[1:]
            removed.append(body)
            for km in _CONFIG_KEY_RE.finditer(body):
                key = km.group(1)
                if key not in ignore_tokens and key not in seen_keys:
                    seen_keys.add(key)
                    changed_keys.append(key)

    # Detect configured safeguards present in added lines (e.g. PgBouncer max_client_conn)
    added_lower = "\n".join(added).lower()
    safeguards_detected: list[str] = []
    for guard_key, tokens in org_profile.feedback_safeguards().items():
        candidates = {guard_key, *tokens}
        if any(tok in added_lower for tok in candidates):
            safeguards_detected.append(guard_key)
    pgbouncer_changed = any(
        tok in added_lower for tok in ("pgbouncer", "max_client_conn")
    )

    services: list[str] = []
    for f in files:
        for svc in infer_services_from_file(f):
            if svc not in services:
                services.append(svc)
    # Also inspect config keys in case diff paths are generic
    joined_keys = " ".join(changed_keys).lower()
    for svc, kws in org_profile.service_keywords().items():
        if any(kw in joined_keys for kw in kws) and svc not in services:
            services.append(svc)
    if not services and default_service:
        services = [default_service]
    if default_service and default_service not in services and len(services) == 0:
        services.append(default_service)

    was_truncated = len(diff_text) > max_chars
    if was_truncated:
        per_file_header = f"[Diff truncated from {len(diff_text)} chars; files: {', '.join(files[:20])}]\n"
        truncated = per_file_header + diff_text[: max_chars - len(per_file_header)]
    else:
        truncated = diff_text

    summary_parts = [
        f"Files ({len(files)}): {', '.join(files[:8]) or 'none'}",
        f"Config keys: {', '.join(changed_keys[:10]) or 'none'}",
        f"+{len(added)} / -{len(removed)} lines",
    ]
    return ParsedDiff(
        files_changed=files,
        services_touched=services,
        config_keys_changed=changed_keys,
        pgbouncer_changed=pgbouncer_changed,
        safeguards_detected=safeguards_detected,
        added_lines=added,
        removed_lines=removed,
        truncated_diff=truncated,
        diff_summary="; ".join(summary_parts),
        was_truncated=was_truncated,
    )
