"""FastAPI entrypoint for DéjàDeploy."""

import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from app import org_profile
from app.api.routes_audit import router as audit_router
from app.api.routes_demo import router as demo_router
from app.api.routes_github import router as github_router
from app.api.routes_incidents import router as incidents_router
from app.api.routes_memory import router as memory_router
from app.api.routes_prs import router as prs_router
from app.audit import AuditMiddleware
from app.config import settings
from app.db import init_db
from app.memory.client import acheck_hindsight_health
from app.observability import ObservabilityMiddleware, install_secret_redaction, render_prometheus
from app.security import (
    BodySizeAndHeadersMiddleware,
    OrgContextMiddleware,
    RateLimitMiddleware,
    require_admin_token,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite tables on startup and surface unsafe configuration."""
    install_secret_redaction()
    init_db()
    org_profile.get_profile()
    if not settings.has_admin_token and not settings.org_tokens and not settings.has_oidc:
        logger.warning(
            "DEJADEPLOY_ADMIN_TOKEN is not set: console/admin endpoints are unauthenticated "
            "(fine for local demos; set a strong token for any shared deployment)."
        )
    if not settings.has_webhook_token and not settings.org_tokens:
        logger.warning(
            "DEJADEPLOY_WEBHOOK_TOKEN is not configured: POST /analyze is disabled until it is set."
        )
    logger.info("DéjàDeploy backend ready for org=%s", org_profile.current_org())
    yield


app = FastAPI(
    title="DéjàDeploy API",
    version="1.1.0",
    description="PR-time AI reviewer powered by Hindsight memory and Groq/OpenRouter",
    lifespan=lifespan,
)

# Starlette wraps in add order: the LAST middleware added is outermost.
# CORS is outermost so it decorates rate-limit / auth errors too.
app.add_middleware(AuditMiddleware)
app.add_middleware(BodySizeAndHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(OrgContextMiddleware)
app.add_middleware(ObservabilityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(prs_router)
app.include_router(github_router)
app.include_router(incidents_router)
app.include_router(memory_router)
app.include_router(demo_router)
app.include_router(audit_router)


@app.get("/health")
async def health() -> dict[str, object]:
    """Return service health and configured integration status."""
    llm_provider = (
        "groq" if settings.has_groq_key else ("openrouter" if settings.has_openrouter_key else "none")
    )
    hindsight_ok = await acheck_hindsight_health()
    return {
        "status": "ok",
        "version": app.version,
        "org": org_profile.current_org(),
        "hindsight_configured": settings.has_hindsight_key,
        "hindsight_reachable": hindsight_ok,
        "hindsight_url": settings.hindsight_api_url,
        "llm_configured": settings.has_groq_key or settings.has_openrouter_key,
        "llm_provider": llm_provider,
        "groq_configured": settings.has_groq_key,
        "openrouter_configured": settings.has_openrouter_key,
        "auth": {
            "admin_token_configured": settings.has_admin_token,
            "webhook_token_configured": settings.has_webhook_token,
            "org_tokens_configured": len(settings.org_tokens),
            "oidc_configured": settings.has_oidc,
        },
        "demo_enabled": settings.dejadeploy_demo_enabled,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "rate_limiter": "redis" if settings.redis_url.strip() else "in-process",
        "band_enabled": settings.band_enabled,
    }


@app.get("/metrics", dependencies=[Depends(require_admin_token)])
async def metrics() -> PlainTextResponse:
    """Prometheus metrics endpoint (admin-protected when auth is configured)."""
    return PlainTextResponse(render_prometheus(), media_type="text/plain; version=0.0.4; charset=utf-8")
