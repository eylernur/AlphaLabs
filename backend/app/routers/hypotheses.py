import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.hypothesis import Hypothesis
from app.models.session import PipelineSession, SessionMode, SessionStatus
from app.schemas.hypothesis import HypothesisBatchCreate

router = APIRouter(tags=["hypotheses"])


@router.post("/sessions", status_code=201)
async def create_session(
    payload: HypothesisBatchCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a pipeline session and persist all submitted hypotheses.
    Returns session_id. Does NOT trigger the pipeline — call POST /pipeline/run next.
    """
    texts = [t.strip() for t in payload.hypotheses if t.strip()]
    if not texts:
        raise HTTPException(400, "At least one non-empty hypothesis is required")
    if len(texts) > 10:
        raise HTTPException(400, "Maximum 10 hypotheses per session")

    mode = SessionMode.single if len(texts) == 1 else SessionMode.batch
    session = PipelineSession(id=str(uuid.uuid4()), mode=mode, status=SessionStatus.running)
    db.add(session)

    hypotheses = [
        Hypothesis(id=str(uuid.uuid4()), session_id=session.id, raw_text=text)
        for text in texts
    ]
    db.add_all(hypotheses)
    await db.commit()

    return {
        "session_id": session.id,
        "mode": mode,
        "hypothesis_count": len(hypotheses),
        "hypothesis_ids": [h.id for h in hypotheses],
    }


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """Returns session metadata and per-hypothesis statuses. Poll this if not using SSE."""
    result = await db.execute(
        select(PipelineSession)
        .where(PipelineSession.id == session_id)
        .options(selectinload(PipelineSession.hypotheses))
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")

    return {
        "session_id": session.id,
        "mode": session.mode,
        "status": session.status,
        "created_at": session.created_at.isoformat(),
        "hypotheses": [
            {
                "id": h.id,
                "raw_text": h.raw_text,
                "status": h.status,
                "experiment_type": h.experiment_type,
                "error_message": h.error_message,
                "hypothesis_quality": h.hypothesis_quality,
                "quality_issues": h.quality_issues,
            }
            for h in session.hypotheses
        ],
    }
