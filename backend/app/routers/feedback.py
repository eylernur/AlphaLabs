import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.experiment_plan import ExperimentPlan
from app.schemas.feedback import FeedbackCreate, FeedbackOut
from app.services.feedback_store import maybe_synthesize, store_feedback

router = APIRouter(tags=["feedback"])

_VALID_SECTIONS = {"protocol", "materials", "budget", "timeline", "validation"}


@router.post("/feedback", response_model=FeedbackOut, status_code=201)
async def submit_feedback(
    payload: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
):
    plan = (await db.execute(
        select(ExperimentPlan).where(ExperimentPlan.id == payload.plan_id)
    )).scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "Experiment plan not found")

    if payload.section not in _VALID_SECTIONS:
        raise HTTPException(400, f"section must be one of: {', '.join(sorted(_VALID_SECTIONS))}")

    fb = await store_feedback(db, {
        "plan_id": payload.plan_id,
        "experiment_type": payload.experiment_type,
        "section": payload.section,
        "original_content": payload.original_content,
        "correction": payload.correction,
        "rating": payload.rating,
        "comment": payload.comment,
        "annotations": payload.annotations,
    })

    # Fire-and-forget: check if synthesis threshold is met, synthesize if so
    if payload.experiment_type:
        async def _synthesis_task():
            from app.database import AsyncSessionLocal
            async with AsyncSessionLocal() as synth_db:
                await maybe_synthesize(synth_db, payload.experiment_type)

        asyncio.create_task(_synthesis_task())

    return fb
