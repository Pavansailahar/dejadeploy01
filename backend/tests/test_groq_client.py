"""Tests for Groq/OpenRouter JSON completion retry, repair, fallback, and degraded handling."""

import json
from types import SimpleNamespace
import pytest
from pydantic import BaseModel

from app.llm.groq_client import JsonLLMClient


class _SampleSchema(BaseModel):
    risk_score: int
    summary: str


class _FakeCompletions:
    def __init__(self, script: list[object]) -> None:
        self._script = list(script)
        self.calls: list[str] = []

    async def create(self, *, model: str, **kwargs):
        self.calls.append(model)
        action = self._script.pop(0)
        if isinstance(action, Exception):
            raise action
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=action))],
            usage=SimpleNamespace(total_tokens=42),
        )


@pytest.mark.asyncio
async def test_json_repair_path_succeeds() -> None:
    fake = _FakeCompletions(
        [
            "not valid json {{{",  # triggers repair prompt on same model
            json.dumps({"risk_score": 77, "summary": "Repaired cleanly"}),
        ]
    )
    groq_mock = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    client = JsonLLMClient(groq_client=groq_mock, base_backoff_sec=0.0)
    res, meta = await client.complete_json(
        system="sys",
        user="usr",
        schema=_SampleSchema,
        fallback_factory=lambda err: _SampleSchema(risk_score=1, summary=err),
    )
    assert res.risk_score == 77
    assert res.summary == "Repaired cleanly"
    assert meta.degraded is False


@pytest.mark.asyncio
async def test_fallback_model_and_degraded_path() -> None:
    # 2 failures on primary -> switches to fallback model and succeeds
    fake = _FakeCompletions(
        [
            RuntimeError("HTTP 503 primary down"),
            RuntimeError("HTTP 429 rate limited"),
            json.dumps({"risk_score": 65, "summary": "Fallback model succeeded"}),
        ]
    )
    groq_mock = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    client = JsonLLMClient(groq_client=groq_mock, base_backoff_sec=0.0)
    res, meta = await client.complete_json(
        system="sys",
        user="usr",
        schema=_SampleSchema,
        fallback_factory=lambda err: _SampleSchema(risk_score=0, summary=err),
    )
    assert res.risk_score == 65
    assert meta.degraded is False
    assert len(fake.calls) == 3

    # Total exhaustion -> graceful degraded output
    fake_all_fail = _FakeCompletions([RuntimeError("down")] * 6)
    groq_fail = SimpleNamespace(chat=SimpleNamespace(completions=fake_all_fail))
    client_fail = JsonLLMClient(groq_client=groq_fail, openrouter_client=None, base_backoff_sec=0.0)
    res2, meta2 = await client_fail.complete_json(
        system="sys",
        user="usr",
        schema=_SampleSchema,
        fallback_factory=lambda err: _SampleSchema(risk_score=10, summary=f"degraded:{err}"),
    )
    assert meta2.degraded is True
    assert res2.summary.startswith("degraded:")
