"""Shared pytest fixtures: isolated SQLite DB and in-memory fake Hindsight client."""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

from app.db import get_session
from app.main import app


class FakeHindsight:
    """In-memory mock of hindsight_client.Hindsight preserving real call semantics."""

    def __init__(self) -> None:
        self.banks: dict[str, dict[str, Any]] = {}
        self.memories: dict[str, list[dict[str, Any]]] = {}
        self.mental_models: dict[str, dict[str, dict[str, Any]]] = {}
        self.retain_calls: list[dict[str, Any]] = []
        self.batch_calls: list[dict[str, Any]] = []

    async def aget_version(self) -> SimpleNamespace:
        return SimpleNamespace(api_version="mock-1.0")

    async def acreate_bank(self, bank_id: str, **kwargs: Any) -> SimpleNamespace:
        self.banks[bank_id] = kwargs
        self.memories.setdefault(bank_id, [])
        return SimpleNamespace(bank_id=bank_id)

    async def adelete_bank(self, bank_id: str) -> None:
        self.banks.pop(bank_id, None)
        self.memories.pop(bank_id, None)
        self.mental_models.pop(bank_id, None)

    async def aretain(
        self,
        bank_id: str,
        content: str,
        timestamp: str | None = None,
        context: str | None = None,
        document_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        tags: list[str] | None = None,
        **_: Any,
    ) -> SimpleNamespace:
        self.memories.setdefault(bank_id, [])
        # Idempotent by document_id
        if document_id:
            self.memories[bank_id] = [
                m for m in self.memories[bank_id] if m.get("document_id") != document_id
            ]
        mem_type = "experience" if context in ("reviewer_feedback", "agent_experience") else "world"
        rec = {
            "id": f"mem-{len(self.memories[bank_id]) + 1}",
            "text": content,
            "type": mem_type,
            "context": context,
            "document_id": document_id,
            "occurred_start": timestamp,
            "metadata": metadata or {},
            "tags": tags or [],
        }
        self.memories[bank_id].append(rec)
        self.retain_calls.append({"bank_id": bank_id, "document_id": document_id, "context": context})
        return SimpleNamespace(success=True)

    async def aretain_batch(
        self,
        bank_id: str,
        items: list[dict[str, Any]],
        **_: Any,
    ) -> SimpleNamespace:
        self.batch_calls.append({"bank_id": bank_id, "count": len(items)})
        for it in items:
            await self.aretain(
                bank_id=bank_id,
                content=it["content"],
                timestamp=it.get("timestamp"),
                context=it.get("context"),
                document_id=it.get("document_id"),
                metadata=it.get("metadata"),
                tags=it.get("tags"),
            )
        return SimpleNamespace(success=True)

    async def arecall(
        self,
        bank_id: str,
        query: str,
        types: list[str] | None = None,
        **_: Any,
    ) -> SimpleNamespace:
        q_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9_.-]{3,}", query)}
        stop = {"past", "what", "when", "were", "with", "caused", "about", "around", "this", "that", "from"}
        q_tokens -= stop
        pool = self.memories.get(bank_id, [])
        scored: list[tuple[int, dict[str, Any]]] = []
        for m in pool:
            if types and m["type"] not in types:
                continue
            text_l = m["text"].lower()
            overlap = sum(1 for tok in q_tokens if tok in text_l)
            if overlap > 0:
                scored.append((overlap, m))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        results = [
            SimpleNamespace(
                id=m["id"],
                text=m["text"],
                type=m["type"],
                context=m["context"],
                document_id=m["document_id"],
                metadata=m["metadata"],
                chunk_id=None,
            )
            for _, m in scored[:6]
        ]
        return SimpleNamespace(results=results, chunks={})

    async def areflect(self, bank_id: str, query: str, **_: Any) -> SimpleNamespace:
        rec = await self.arecall(bank_id=bank_id, query=query)
        if not rec.results:
            return SimpleNamespace(text="No prior memories in this bank.")
        snippets = "; ".join(r.text[:140] for r in rec.results[:3])
        return SimpleNamespace(text=f"Based on memory in {bank_id}: {snippets}")

    async def alist_memories(
        self,
        bank_id: str,
        type: str | None = None,
        search_query: str | None = None,
        limit: int = 100,
        offset: int = 0,
        **_: Any,
    ) -> SimpleNamespace:
        items = self.memories.get(bank_id, [])
        if type:
            items = [m for m in items if m["type"] == type]
        if search_query:
            sq = search_query.lower()
            items = [m for m in items if sq in m["text"].lower()]
        sliced = items[offset : offset + limit]
        return SimpleNamespace(
            items=[SimpleNamespace(**m) for m in sliced],
            total=len(items),
            limit=limit,
            offset=offset,
        )

    async def acreate_mental_model(
        self, bank_id: str, name: str, source_query: str, id: str | None = None, **_: Any
    ) -> SimpleNamespace:
        mm_id = id or name.lower().replace(" ", "-")
        self.mental_models.setdefault(bank_id, {})[mm_id] = {
            "id": mm_id,
            "name": name,
            "source_query": source_query,
            "content": f"Synthesized mental model for {bank_id}: {name}",
            "last_refreshed_at": "2026-11-30T12:00:00Z",
            "is_stale": False,
        }
        return SimpleNamespace(**self.mental_models[bank_id][mm_id])

    async def arefresh_mental_model(self, bank_id: str, mental_model_id: str, **_: Any) -> SimpleNamespace:
        mm = self.mental_models.get(bank_id, {}).get(mental_model_id)
        if mm:
            mm["is_stale"] = False
        return SimpleNamespace(**(mm or {"id": mental_model_id}))

    async def alist_mental_models(self, bank_id: str, **_: Any) -> SimpleNamespace:
        items = [SimpleNamespace(**mm) for mm in self.mental_models.get(bank_id, {}).values()]
        return SimpleNamespace(items=items, total=len(items), limit=50, offset=0)


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    import app.models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture()
def fake_hindsight() -> FakeHindsight:
    return FakeHindsight()


@pytest.fixture()
def api_client(db_session: Session, fake_hindsight: FakeHindsight, monkeypatch: pytest.MonkeyPatch):
    def _override_session():
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    # Audit middleware writes via app.db.engine; point it at the test engine.
    monkeypatch.setattr("app.db.engine", db_session.get_bind())
    monkeypatch.setattr("app.memory.client._client", fake_hindsight)
    monkeypatch.setattr("app.memory.client.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.memory.banks.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.memory.writers.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.memory.readers.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.memory.mental_models.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.agents.risk_reviewer.get_client", lambda: fake_hindsight)
    monkeypatch.setattr("app.services.replay.get_client", lambda: fake_hindsight)

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
