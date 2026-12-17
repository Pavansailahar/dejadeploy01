"""Demo replay (SSE) and reset endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.db import get_session
from app.security import require_admin_token, require_demo_enabled
from app.services.replay import reset_demo_state, stream_replay_history

router = APIRouter(
    prefix="/demo",
    tags=["demo"],
    dependencies=[Depends(require_admin_token), Depends(require_demo_enabled)],
)


@router.get("/replay")
async def replay_history(session: Session = Depends(get_session)) -> StreamingResponse:
    """Stream the demo history dataset into Hindsight via Server-Sent Events."""
    return StreamingResponse(
        stream_replay_history(session=session),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/reset")
async def reset_demo(session: Session = Depends(get_session)) -> dict:
    """Delete and recreate Hindsight banks and clear SQLite tables."""
    return await reset_demo_state(session=session)
