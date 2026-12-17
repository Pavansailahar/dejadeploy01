"""Organization profile loader: per-org services, keywords, risk keys, deploy windows.

Profiles live in ``<backend>/config/orgs/<DEJADEPLOY_ORG>.yaml``. Keeping them in
data files makes DéjàDeploy reusable across organizations without editing Python.
When the file is missing the built-in PayKaro defaults are used (and a warning is logged).
"""

from __future__ import annotations

import logging
from contextvars import ContextVar, Token
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from app.config import settings

logger = logging.getLogger(__name__)

_PROFILE_DIR = Path(__file__).resolve().parents[1] / "config" / "orgs"

# Request-scoped organization override used for multi-tenant deployments.
# When unset, requests operate on DEJADEPLOY_ORG.
_current_org: ContextVar[str | None] = ContextVar("dejadeploy_current_org", default=None)


def current_org() -> str:
    """Return the active organization id for the current request (or configured default)."""
    return _current_org.get() or settings.dejadeploy_org


def set_current_org(org: str) -> Token[str | None]:
    """Bind an organization id to the current async context."""
    return _current_org.set(org)


def reset_current_org(token: Token[str | None]) -> None:
    """Restore the previous organization context."""
    _current_org.reset(token)

_FALLBACK_SERVICES: dict[str, tuple[str, ...]] = {
    "payments-service": ("payments", "upi", "npci", "pgbouncer", "db_pool_max", "retry_backoff"),
    "ledger-service": ("ledger", "settlement", "hikari", "batch_size", "isolation_level"),
    "notification-service": ("notif", "notification", "kafka", "sms_provider", "otpconsumer"),
    "auth-service": ("auth", "jwt", "jwks", "redis_maxconn", "otp_rate_limit"),
    "kyc-service": ("kyc", "aadhaar", "pan", "vendor_timeout", "max_upload_mb", "s3_uploader"),
}

_FALLBACK_HIGH_RISK_KEYS: frozenset[str] = frozenset(
    {
        "DB_POOL_MAX",
        "KAFKA_CONSUMER_CONCURRENCY",
        "JWT_TTL",
        "VENDOR_TIMEOUT",
        "REDIS_MAXCONN",
        "ISOLATION_LEVEL",
        "BATCH_SIZE",
        "NPCI_TIMEOUT_MS",
        "RETRY_BACKOFF_MS",
    }
)

_FALLBACK_KEY_FIXES: dict[str, str] = {
    "DB_POOL_MAX": "Raise PgBouncer max_client_conn proportionally and validate Postgres max_connections.",
    "KAFKA_CONSUMER_CONCURRENCY": "Cap KAFKA_CONSUMER_CONCURRENCY to the topic partition count and ensure idempotent deduplication.",
    "JWT_TTL": "Keep JWT_TTL short and verify token refresh / revocation paths in staging.",
    "VENDOR_TIMEOUT": "Verify vendor timeout is aligned with retry and circuit-breaker budgets.",
    "REDIS_MAXCONN": "Size REDIS_MAXCONN against connection limits and add backpressure.",
    "ISOLATION_LEVEL": "Confirm the isolation level change against locking behaviour and test under load.",
    "BATCH_SIZE": "Reduce BATCH_SIZE and verify downstream consumers can drain the backlog.",
    "NPCI_TIMEOUT_MS": "Restore a safe NPCI timeout and confirm retry/idempotency handling.",
    "RETRY_BACKOFF_MS": "Use exponential backoff with jitter and verify retry budgets.",
}

_FALLBACK_FEEDBACK_SAFEGUARDS: dict[str, tuple[str, ...]] = {
    "pgbouncer": ("pgbouncer", "max_client_conn"),
    "presigned": ("presigned",),
}

_FALLBACK_KEY_SAFEGUARDS: dict[str, str] = {
    "DB_POOL_MAX": "pgbouncer",
}


@dataclass(frozen=True)
class RiskyWindow:
    """A deploy window (service + day-of-week + hour) with elevated rollback risk."""

    service: str
    day: str
    from_hour: int
    advice: str = ""


@dataclass(frozen=True)
class OrgProfile:
    """Typed organization profile used to tailor routing and scoring."""

    org: str
    display_name: str
    default_service: str
    services: dict[str, tuple[str, ...]]
    high_risk_keys: frozenset[str]
    risky_windows: tuple[RiskyWindow, ...]
    key_fixes: dict[str, str]
    feedback_safeguards: dict[str, tuple[str, ...]]
    key_safeguards: dict[str, str]


def _fallback_profile(org: str) -> OrgProfile:
    return OrgProfile(
        org=org,
        display_name=org,
        default_service="payments-service",
        services=dict(_FALLBACK_SERVICES),
        high_risk_keys=_FALLBACK_HIGH_RISK_KEYS,
        risky_windows=(
            RiskyWindow(
                service="payments-service",
                day="Friday",
                from_hour=17,
                advice=(
                    "Avoid Friday evening deploy — historical payments-service deploys after "
                    "17:00 on Fridays have high rollback rates; schedule Monday 11:00 IST."
                ),
            ),
        ),
        key_fixes=dict(_FALLBACK_KEY_FIXES),
        feedback_safeguards=dict(_FALLBACK_FEEDBACK_SAFEGUARDS),
        key_safeguards=dict(_FALLBACK_KEY_SAFEGUARDS),
    )


def profile_path(org: str | None = None) -> Path:
    """Return the YAML profile path for an org (defaults to the active org)."""
    return _PROFILE_DIR / f"{org or current_org()}.yaml"


@lru_cache(maxsize=16)
def _load_profile(org: str) -> OrgProfile:
    path = profile_path(org)
    if not path.exists():
        if org != "paykaro":
            logger.warning(
                "No org profile at %s for org '%s'; using built-in PayKaro defaults.",
                path,
                org,
            )
        return _fallback_profile(org)

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    services_raw = raw.get("services") or {}
    services = {
        str(name): tuple(str(k).lower() for k in (kws or []))
        for name, kws in services_raw.items()
    }
    if not services:
        services = dict(_FALLBACK_SERVICES)

    default_svc = str(raw.get("default_service") or next(iter(services)))
    if default_svc not in services:
        services[default_svc] = (default_svc.split("-")[0].lower(),)

    risk_keys = frozenset(str(k) for k in (raw.get("high_risk_keys") or _FALLBACK_HIGH_RISK_KEYS))
    key_fixes = {str(k): str(v) for k, v in (raw.get("key_fixes") or {}).items()} or dict(_FALLBACK_KEY_FIXES)
    feedback_safeguards: dict[str, tuple[str, ...]] = {}
    for key, tokens in (raw.get("feedback_safeguards") or {}).items():
        if isinstance(tokens, str):
            token_list = (tokens.lower(),)
        else:
            token_list = tuple(str(t).lower() for t in (tokens or []))
        feedback_safeguards[str(key).lower()] = token_list
    if not feedback_safeguards:
        feedback_safeguards = dict(_FALLBACK_FEEDBACK_SAFEGUARDS)
    key_safeguards = {
        str(k): str(v).lower() for k, v in (raw.get("key_safeguards") or {}).items()
    } or dict(_FALLBACK_KEY_SAFEGUARDS)

    windows: list[RiskyWindow] = []
    for item in raw.get("risky_deploy_windows") or []:
        try:
            windows.append(
                RiskyWindow(
                    service=str(item["service"]),
                    day=str(item.get("day", "Friday")),
                    from_hour=int(item.get("from_hour", 17)),
                    advice=str(item.get("advice", "")),
                )
            )
        except Exception as exc:  # malformed entry should not take the service down
            logger.warning("Ignoring malformed risky_deploy_windows entry in %s: %s", path, exc)

    return OrgProfile(
        org=str(raw.get("org") or org),
        display_name=str(raw.get("display_name") or org),
        default_service=default_svc,
        services=services,
        high_risk_keys=risk_keys,
        risky_windows=tuple(windows),
        key_fixes=key_fixes,
        feedback_safeguards=feedback_safeguards,
        key_safeguards=key_safeguards,
    )


def get_profile(org: str | None = None) -> OrgProfile:
    """Return the cached profile for ``org`` (defaults to the active org)."""
    return _load_profile(org or current_org())


def reload_profile() -> OrgProfile:
    """Clear the cached profiles and reload the configured org (useful for tests/ops)."""
    _load_profile.cache_clear()
    return get_profile()


def service_names() -> list[str]:
    """Return configured service names in profile order."""
    return list(get_profile().services.keys())


def service_keywords() -> dict[str, tuple[str, ...]]:
    """Return the service -> keyword mapping for diff routing."""
    return dict(get_profile().services)


def high_risk_keys() -> frozenset[str]:
    """Return config keys with historically high incident correlation."""
    return get_profile().high_risk_keys


def default_service() -> str:
    """Return the fallback service name when a diff cannot be routed."""
    return get_profile().default_service


def org_display_name() -> str:
    """Return the human-readable org name used in prompts."""
    return get_profile().display_name


def feedback_safeguards() -> dict[str, tuple[str, ...]]:
    """Return feedback safeguard key -> tokens that must appear in the diff."""
    return dict(get_profile().feedback_safeguards)


def risky_window_for(service: str, day_of_week: str, hour: int) -> RiskyWindow | None:
    """Return the matching risky deploy window, if any."""
    for window in get_profile().risky_windows:
        if (
            window.service == service
            and window.day.lower() == day_of_week.lower()
            and hour >= window.from_hour
        ):
            return window
    return None


def is_risky_window(service: str, day_of_week: str, hour: int) -> bool:
    """Return True when the service/day/hour falls inside a risky deploy window."""
    return risky_window_for(service, day_of_week, hour) is not None


def risky_window_advice(service: str, day_of_week: str, hour: int) -> str | None:
    """Return the configured deploy-window advice for this service/time, if risky."""
    window = risky_window_for(service, day_of_week, hour)
    if window and window.advice:
        return window.advice
    if window:
        return (
            f"Avoid deploying {service} on {window.day} after {window.from_hour:02d}:00 — "
            "historically elevated rollback risk."
        )
    return None


def suggested_fix_for(parsed_config_keys: list[str], parsed_pgbouncer_changed: bool = False) -> str | None:
    """Return configured remediation hints for changed keys, if any.

    ``parsed_pgbouncer_changed`` lets callers indicate that a known safeguard is
    already present so the corresponding key fix is skipped.
    """
    profile = get_profile()
    for key in parsed_config_keys:
        guard = profile.key_safeguards.get(key)
        if guard and guard == "pgbouncer" and parsed_pgbouncer_changed:
            continue
        if key in profile.key_fixes:
            return profile.key_fixes[key]
    return None
