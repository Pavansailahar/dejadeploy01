"""Request tracing, Prometheus metrics, and secret redaction for logs."""

from __future__ import annotations

import logging
import re
import threading
import time
import uuid
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings

_ID_RE = re.compile(r"/\d+")
_REQUEST_ID_RE = re.compile(r"[^A-Za-z0-9._-]")

_metrics_lock = threading.Lock()
_http_requests: dict[tuple[str, str, str], int] = {}
_http_duration_sum: dict[tuple[str, str], float] = {}
_http_duration_count: dict[tuple[str, str], int] = {}


def _normalize_path(path: str) -> str:
    return _ID_RE.sub("/{id}", path)


def record_request(method: str, path: str, status_code: int, duration_sec: float) -> None:
    key = (method, _normalize_path(path), str(status_code))
    dur_key = (method, key[1])
    with _metrics_lock:
        _http_requests[key] = _http_requests.get(key, 0) + 1
        _http_duration_sum[dur_key] = _http_duration_sum.get(dur_key, 0.0) + duration_sec
        _http_duration_count[dur_key] = _http_duration_count.get(dur_key, 0) + 1


def reset_metrics() -> None:
    with _metrics_lock:
        _http_requests.clear()
        _http_duration_sum.clear()
        _http_duration_count.clear()


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render_prometheus() -> str:
    """Render collected metrics in Prometheus text exposition format."""
    lines = [
        "# HELP http_requests_total Total HTTP requests processed.",
        "# TYPE http_requests_total counter",
    ]
    with _metrics_lock:
        for (method, path, status), count in sorted(_http_requests.items()):
            labels = (
                f'method="{_escape_label(method)}",path="{_escape_label(path)}",'
                f'status="{_escape_label(status)}"'
            )
            lines.append(f"http_requests_total{{{labels}}} {count}")
        lines.extend(
            [
                "# HELP http_request_duration_seconds_sum Sum of HTTP request durations.",
                "# TYPE http_request_duration_seconds_sum counter",
            ]
        )
        for (method, path), total in sorted(_http_duration_sum.items()):
            labels = f'method="{_escape_label(method)}",path="{_escape_label(path)}"'
            lines.append(f"http_request_duration_seconds_sum{{{labels}}} {total:.6f}")
        lines.extend(
            [
                "# HELP http_request_duration_seconds_count Count of timed HTTP requests.",
                "# TYPE http_request_duration_seconds_count counter",
            ]
        )
        for (method, path), count in sorted(_http_duration_count.items()):
            labels = f'method="{_escape_label(method)}",path="{_escape_label(path)}"'
            lines.append(f"http_request_duration_seconds_count{{{labels}}} {count}")
    return "\n".join(lines) + "\n"


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, measure latency, and record Prometheus counters."""

    async def dispatch(self, request, call_next):
        incoming = request.headers.get("x-request-id") or ""
        request_id = _REQUEST_ID_RE.sub("", incoming)[:64] or uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            record_request(request.method, request.url.path, 500, time.perf_counter() - started)
            raise
        duration = time.perf_counter() - started
        record_request(request.method, request.url.path, response.status_code, duration)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{duration * 1000:.1f}"
        return response


# --- Secret redaction for logs ---------------------------------------------


def _configured_secrets() -> list[str]:
    values = [
        settings.dejadeploy_admin_token,
        settings.dejadeploy_webhook_token,
        settings.hindsight_api_key,
        settings.groq_api_key,
        settings.openrouter_api_key,
        *settings.org_tokens.keys(),
    ]
    return [v for v in values if v and len(v.strip()) >= 6]


_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+")
_TOKEN_ASSIGN_RE = re.compile(r"(?i)((?:token|api_key|secret|password)\s*[=:]\s*)\S+")


def redact_text(text: str) -> str:
    """Redact configured secrets, bearer tokens, and key=value secrets from ``text``."""
    result = text
    for secret in _configured_secrets():
        result = result.replace(secret, "***")
    result = _BEARER_RE.sub(r"\1***", result)
    result = _TOKEN_ASSIGN_RE.sub(r"\1***", result)
    return result


class SecretRedactionFilter(logging.Filter):
    """Logging filter that scrubs API tokens/keys before records are emitted."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        redacted = redact_text(message)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def install_secret_redaction() -> None:
    """Attach the redaction filter to all current root handlers (idempotent)."""
    root = logging.getLogger()
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactionFilter) for f in handler.filters):
            handler.addFilter(SecretRedactionFilter())


def log_event(logger: logging.Logger, message: str, **fields: Any) -> None:
    """Emit a simple structured log line with key=value fields."""
    extra = " ".join(f"{k}={v}" for k, v in fields.items())
    logger.info(f"{message} {extra}".strip())
