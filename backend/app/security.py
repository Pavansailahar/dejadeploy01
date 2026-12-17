"""Authentication dependencies, rate limiting, and HTTP security middleware."""

from __future__ import annotations

import hmac
import json
import logging
import threading
import time
import uuid
from collections import deque
from typing import Any

from fastapi import Header, HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings

logger = logging.getLogger(__name__)


def _tokens_match(provided: str | None, expected: str) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def _match_org_token(provided: str | None) -> str | None:
    """Return the org bound to ``provided`` if it matches a configured org token."""
    if not provided:
        return None
    for token, org in settings.org_tokens.items():
        if _tokens_match(provided, token):
            return org
    return None


def _admin_token_matches(provided: str | None) -> bool:
    return settings.has_admin_token and _tokens_match(provided, settings.dejadeploy_admin_token.strip())


def _auth_required() -> bool:
    return settings.has_admin_token or bool(settings.org_tokens) or settings.has_oidc


def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        return token or None
    return None


# --- OIDC / SSO bearer token verification ---------------------------------

_jwks_clients: dict[str, Any] = {}


def _get_jwks_client(url: str) -> Any:
    if url not in _jwks_clients:
        import jwt

        _jwks_clients[url] = jwt.PyJWKClient(url, cache_keys=True, lifespan=300)
    return _jwks_clients[url]


def _verify_oidc_token(token: str) -> dict[str, Any]:
    """Verify an OIDC JWT against the configured JWKS endpoint and claims."""
    import jwt

    jwks_url = settings.dejadeploy_oidc_jwks_url.strip()
    signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
    audience = settings.dejadeploy_oidc_audience.strip()
    issuer = settings.dejadeploy_oidc_issuer.strip()
    kwargs: dict[str, Any] = {
        "algorithms": ["RS256", "RS384", "RS512", "ES256", "ES384", "ES512"],
        "options": {"verify_aud": bool(audience)},
    }
    if audience:
        kwargs["audience"] = audience
    if issuer:
        kwargs["issuer"] = issuer
    claims: dict[str, Any] = jwt.decode(token, signing_key.key, **kwargs)
    return claims


def _has_admin_role(claims: dict[str, Any]) -> bool:
    required_role = settings.dejadeploy_oidc_admin_role.strip()
    if not required_role:
        return True
    raw = claims.get(settings.dejadeploy_oidc_roles_claim.strip() or "roles")
    if isinstance(raw, str):
        roles = raw.split()
    elif isinstance(raw, (list, tuple, set)):
        roles = [str(r) for r in raw]
    else:
        roles = []
    return required_role in roles


def identify_actor(request: Request) -> str:
    """Best-effort audit actor identifier for the current request (never logs raw secrets)."""
    provided = request.headers.get("x-dejadeploy-token")
    if provided:
        if _admin_token_matches(provided):
            return "admin-token"
        org = _match_org_token(provided)
        if org:
            return f"org-token:{org}"
        return "invalid-token"
    if _extract_bearer(request):
        claims = getattr(request.state, "oidc_claims", None) or {}
        return str(claims.get("email") or claims.get("sub") or "oidc-bearer")
    return "anonymous" if not _auth_required() else "unauthenticated"


# --- FastAPI dependencies --------------------------------------------------


async def require_analyze_token(
    x_dejadeploy_token: str | None = Header(default=None, alias="X-DejaDeploy-Token"),
) -> None:
    """Dependency for ``POST /analyze``: requires the configured webhook token.

    Fails closed: if no real token is configured the endpoint is disabled (503)
    rather than silently accepting any caller-supplied value. Multi-tenant org
    tokens are also accepted and scope the request to their organization.
    """
    if not settings.has_webhook_token and not settings.org_tokens:
        raise HTTPException(
            status_code=503,
            detail="DEJADEPLOY_WEBHOOK_TOKEN is not configured; /analyze is disabled.",
        )
    if settings.has_webhook_token and _tokens_match(
        x_dejadeploy_token, settings.dejadeploy_webhook_token.strip()
    ):
        return
    if _match_org_token(x_dejadeploy_token):
        return
    raise HTTPException(status_code=401, detail="Invalid or missing X-DejaDeploy-Token")


async def require_admin_token(
    request: Request,
    x_dejadeploy_token: str | None = Header(default=None, alias="X-DejaDeploy-Token"),
) -> None:
    """Dependency for console/admin endpoints.

    Accepted credentials:
    - ``X-DejaDeploy-Token`` matching ``DEJADEPLOY_ADMIN_TOKEN`` (default org)
    - Per-org token from ``DEJADEPLOY_ORG_TOKENS`` (scopes request to that org)
    - ``Authorization: Bearer <jwt>`` from the configured OIDC provider with the admin role

    For read-only GET requests a ``token`` query parameter is accepted because
    browser ``EventSource`` cannot set headers. When no auth is configured the
    API runs in local demo mode and logs a warning at startup.
    """
    if not _auth_required():
        return
    provided = x_dejadeploy_token
    if not provided and request.method == "GET":
        provided = request.query_params.get("token")
    if _admin_token_matches(provided) or _match_org_token(provided):
        return
    if settings.has_oidc:
        bearer = _extract_bearer(request)
        if bearer:
            try:
                claims = _verify_oidc_token(bearer)
            except Exception as exc:  # invalid signature, expired, JWKS outage, etc.
                logger.warning("OIDC bearer token rejected: %s", exc)
                raise HTTPException(status_code=401, detail="Invalid or expired bearer token") from exc
            if not _has_admin_role(claims):
                raise HTTPException(status_code=403, detail="Bearer token lacks required admin role")
            request.state.oidc_claims = claims
            return
    raise HTTPException(status_code=401, detail="Invalid or missing credentials")


async def require_demo_enabled() -> None:
    """Dependency that disables demo replay/reset endpoints when demo mode is off."""
    if not settings.dejadeploy_demo_enabled:
        raise HTTPException(status_code=403, detail="Demo endpoints are disabled on this deployment.")


# --- Organization context middleware --------------------------------------


class OrgContextMiddleware(BaseHTTPMiddleware):
    """Bind a per-org token to its organization profile/dataset/memory banks."""

    async def dispatch(self, request: Request, call_next):
        if settings.org_tokens:
            provided = request.headers.get("x-dejadeploy-token")
            if not provided and request.method == "GET":
                provided = request.query_params.get("token")
            org = _match_org_token(provided)
            if org:
                from app import org_profile

                token = org_profile.set_current_org(org)
                try:
                    return await call_next(request)
                finally:
                    org_profile.reset_current_org(token)
        return await call_next(request)


# --- Rate limiting ---------------------------------------------------------


class SlidingWindowRateLimiter:
    """In-process per-client sliding-window rate limiter (single instance only)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_sec: float = 60.0) -> bool:
        now = time.monotonic()
        cutoff = now - window_sec
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class RedisRateLimiter:
    """Shared sliding-window rate limiter backed by Redis sorted sets.

    Requires the optional ``redis`` package (``pip install '.[redis]'``).
    """

    _LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local cutoff = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
local ttl = tonumber(ARGV[5])
redis.call('ZREMRANGEBYSCORE', key, 0, cutoff)
local count = redis.call('ZCARD', key)
if count >= limit then return 0 end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, ttl)
return 1
"""

    def __init__(self, url: str = "", client: Any = None, prefix: str = "dejadeploy:rl") -> None:
        self._url = url
        self._client = client
        self._prefix = prefix

    async def _get_client(self) -> Any:
        if self._client is None:
            import redis.asyncio as aioredis

            self._client = aioredis.from_url(
                self._url, socket_timeout=1, socket_connect_timeout=1, decode_responses=True
            )
        return self._client

    async def aallow(self, key: str, limit: int, window_sec: float = 60.0) -> bool:
        client = await self._get_client()
        now_ms = int(time.time() * 1000)
        member = f"{now_ms}-{uuid.uuid4().hex}"
        result = await client.eval(
            self._LUA,
            1,
            f"{self._prefix}:{key}",
            now_ms,
            now_ms - int(window_sec * 1000),
            limit,
            member,
            int(window_sec * 1000),
        )
        return int(result) == 1

    async def areset(self) -> None:
        """Flush keys under this limiter's prefix (used by tests/admin resets)."""
        client = await self._get_client()
        keys = [k async for k in client.scan_iter(f"{self._prefix}:*")]
        if keys:
            await client.delete(*keys)


rate_limiter = SlidingWindowRateLimiter()
_redis_limiters: dict[str, RedisRateLimiter] = {}


def _get_redis_limiter() -> RedisRateLimiter:
    url = settings.redis_url.strip()
    if url not in _redis_limiters:
        _redis_limiters[url] = RedisRateLimiter(url)
    return _redis_limiters[url]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests exceeding ``settings.rate_limit_per_minute`` per client IP.

    Uses Redis when ``REDIS_URL`` is configured (shared across replicas); falls
    back to the in-process limiter if Redis is unavailable.
    """

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health" or request.method == "OPTIONS":
            return await call_next(request)
        limit = settings.rate_limit_per_minute
        if limit > 0:
            client_host = request.client.host if request.client else "unknown"
            allowed = True
            if settings.redis_url.strip():
                try:
                    allowed = await _get_redis_limiter().aallow(client_host, limit)
                except Exception as exc:
                    logger.warning("Redis rate limiter unavailable (%s); using in-process fallback", exc)
                    allowed = rate_limiter.allow(client_host, limit)
            else:
                allowed = rate_limiter.allow(client_host, limit)
            if not allowed:
                return Response(
                    content=json.dumps({"detail": "Rate limit exceeded. Try again shortly."}),
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": "60"},
                )
        return await call_next(request)


class BodySizeAndHeadersMiddleware(BaseHTTPMiddleware):
    """Enforce a maximum request body size and attach baseline security headers."""

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > settings.max_request_bytes:
                    return Response(
                        content=json.dumps({"detail": "Request body too large."}),
                        status_code=413,
                        media_type="application/json",
                    )
            except ValueError:
                pass
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response
