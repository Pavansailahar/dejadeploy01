"""Groq / OpenRouter JSON-safe LLM client with retry, JSON repair, and fallback model."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

from groq import AsyncGroq
from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.llm.prompts import REPAIR_SYSTEM_PROMPT, build_repair_prompt

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)


@dataclass
class LLMCallMetadata:
    """Observability metadata for an LLM JSON completion."""

    model_used: str
    attempts: int
    latency_ms: int
    total_tokens: int
    degraded: bool
    error: str | None = None


def _strip_fences(raw: str) -> str:
    cleaned = raw.strip()
    cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    # Extract outermost JSON object if extra prose crept in
    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return cleaned


class JsonLLMClient:
    """Resilient JSON completion client supporting Groq primary/fallback + OpenRouter."""

    def __init__(
        self,
        groq_client: AsyncGroq | None = None,
        openrouter_client: AsyncOpenAI | None = None,
        max_attempts: int = 3,
        base_backoff_sec: float = 0.4,
    ) -> None:
        self._groq = groq_client
        self._openrouter = openrouter_client
        self.max_attempts = max_attempts
        self.base_backoff_sec = base_backoff_sec

    def _get_groq(self) -> AsyncGroq | None:
        if self._groq is not None:
            return self._groq
        if settings.has_groq_key:
            self._groq = AsyncGroq(api_key=settings.groq_api_key)
        return self._groq

    def _get_openrouter(self) -> AsyncOpenAI | None:
        if self._openrouter is not None:
            return self._openrouter
        if settings.has_openrouter_key:
            self._openrouter = AsyncOpenAI(
                base_url=settings.openrouter_api_url,
                api_key=settings.openrouter_api_key,
            )
        return self._openrouter

    async def _call_provider(
        self,
        provider: str,
        model: str,
        system: str,
        user: str,
    ) -> tuple[str, int]:
        if provider == "groq":
            client = self._get_groq()
            if client is None:
                raise RuntimeError("GROQ_API_KEY not configured")
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
        else:
            client = self._get_openrouter()
            if client is None:
                raise RuntimeError("OPENROUTER_API_KEY not configured")
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )

        content = resp.choices[0].message.content or "{}"
        usage = getattr(resp, "usage", None)
        tokens = int(getattr(usage, "total_tokens", 0) or 0)
        return content, tokens

    def _model_candidates(self) -> list[tuple[str, str]]:
        candidates: list[tuple[str, str]] = []
        if self._groq is not None or settings.has_groq_key:
            candidates.append(("groq", settings.groq_model))
            candidates.append(("groq", settings.groq_fallback_model))
        if self._openrouter is not None or settings.has_openrouter_key:
            candidates.append(("openrouter", settings.openrouter_model))
            candidates.append(("openrouter", settings.openrouter_fallback_model))
        return candidates

    async def complete_json(
        self,
        system: str,
        user: str,
        schema: type[T],
        fallback_factory: Callable[[str], T],
    ) -> tuple[T, LLMCallMetadata]:
        """Run JSON completion with retry, JSON repair, fallback model, and safe degradation."""
        t0 = time.perf_counter()
        candidates = self._model_candidates()
        if not candidates:
            elapsed = int((time.perf_counter() - t0) * 1000)
            return fallback_factory("No LLM API key configured"), LLMCallMetadata(
                model_used="none",
                attempts=0,
                latency_ms=elapsed,
                total_tokens=0,
                degraded=True,
                error="No LLM API key configured",
            )

        attempts = 0
        total_tokens = 0
        last_error = "Unknown LLM error"
        schema_json = schema.model_json_schema()

        # Primary provider/model gets up to 2 attempts before switching to fallback model
        primary_provider, primary_model = candidates[0]
        fallback_candidates = candidates[1:]

        sequence: list[tuple[str, str]] = [
            (primary_provider, primary_model),
            (primary_provider, primary_model),
        ]
        if fallback_candidates:
            sequence.append(fallback_candidates[0])
            if len(fallback_candidates) > 1:
                sequence.append(fallback_candidates[1])

        for idx, (provider, model) in enumerate(sequence[: max(self.max_attempts, len(sequence))]):
            attempts += 1
            try:
                raw, tokens = await self._call_provider(provider, model, system, user)
                total_tokens += tokens
                try:
                    parsed = json.loads(_strip_fences(raw))
                    validated = schema.model_validate(parsed)
                    elapsed = int((time.perf_counter() - t0) * 1000)
                    logger.info(
                        "LLM JSON ok provider=%s model=%s attempts=%d tokens=%d latency_ms=%d",
                        provider,
                        model,
                        attempts,
                        total_tokens,
                        elapsed,
                    )
                    return validated, LLMCallMetadata(
                        model_used=model,
                        attempts=attempts,
                        latency_ms=elapsed,
                        total_tokens=total_tokens,
                        degraded=False,
                    )
                except (json.JSONDecodeError, ValidationError) as parse_err:
                    last_error = f"{type(parse_err).__name__}: {parse_err}"
                    logger.warning("LLM output invalid on %s (%s); attempting repair", model, last_error)
                    repair_user = build_repair_prompt(raw, last_error, schema_json)
                    repaired_raw, rep_tokens = await self._call_provider(
                        provider, model, REPAIR_SYSTEM_PROMPT, repair_user
                    )
                    total_tokens += rep_tokens
                    parsed2 = json.loads(_strip_fences(repaired_raw))
                    validated2 = schema.model_validate(parsed2)
                    elapsed = int((time.perf_counter() - t0) * 1000)
                    return validated2, LLMCallMetadata(
                        model_used=model,
                        attempts=attempts,
                        latency_ms=elapsed,
                        total_tokens=total_tokens,
                        degraded=False,
                    )
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "LLM attempt %d failed (%s/%s): %s",
                    attempts,
                    provider,
                    model,
                    last_error[:200],
                )
                # Fast-skip remaining attempts on same provider if auth failed (401)
                if "401" in last_error or "invalid_api_key" in last_error.lower() or "authentication" in last_error.lower():
                    # Drop remaining entries for this failing provider
                    if idx == 0 and len(sequence) > 2 and sequence[1][0] == provider:
                        continue
                if idx + 1 < len(sequence):
                    await asyncio.sleep(self.base_backoff_sec * (2**idx))

        elapsed = int((time.perf_counter() - t0) * 1000)
        logger.error("All LLM attempts exhausted (%s); returning degraded output", last_error[:200])
        return fallback_factory(last_error), LLMCallMetadata(
            model_used=primary_model,
            attempts=attempts,
            latency_ms=elapsed,
            total_tokens=total_tokens,
            degraded=True,
            error=last_error,
        )


_default_client: JsonLLMClient | None = None


def get_llm_client() -> JsonLLMClient:
    """Return singleton JsonLLMClient."""
    global _default_client
    if _default_client is None:
        _default_client = JsonLLMClient()
    return _default_client
