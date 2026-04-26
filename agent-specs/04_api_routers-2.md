# 04 — API Routers

---

## `app/routers/hypotheses.py` — unchanged from v1

See v1 spec. No changes needed.

---

## `app/routers/pipeline.py`

```python
import asyncio, json
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sse_starlette.sse import EventSourceResponse

from app.database import get_db
from app.models.session import PipelineSession
from app.models.hypothesis import Hypothesis
from app.models.qc_result import QCResult
from app.models.experiment_plan import ExperimentPlan
from app.models.score import Score
from app.orchestrator.pipeline import run_pipeline
from app.orchestrator.sse_manager import sse_manager

router = APIRouter(tags=["pipeline"])


class PipelineRunRequest(BaseModel):
    session_id: str


@router.post("/pipeline/run", status_code=202)
async def trigger_pipeline(
    payload: PipelineRunRequest,
    db: AsyncSession = Depends(get_db),
):
    session = (await db.execute(
        select(PipelineSession).where(PipelineSession.id == payload.session_id)
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")

    asyncio.create_task(run_pipeline(payload.session_id))
    return {"session_id": payload.session_id, "status": "running"}


@router.get("/pipeline/{session_id}/stream")
async def stream_pipeline(session_id: str, request: Request):
    """
    SSE endpoint. The SSE manager buffers events, so subscribing after
    pipeline start still replays all prior events — no race condition.
    """
    q = sse_manager.subscribe(session_id)

    async def generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    data = await asyncio.wait_for(q.get(), timeout=25.0)
                    yield {"data": data}
                    parsed = json.loads(data)
                    if parsed.get("type") == "session_complete":
                        break
                except asyncio.TimeoutError:
                    yield {"data": json.dumps({"type": "heartbeat"})}
        finally:
            sse_manager.unsubscribe(session_id, q)

    return EventSourceResponse(generator())


@router.get("/pipeline/{session_id}/results")
async def get_results(session_id: str, db: AsyncSession = Depends(get_db)):
    session = (await db.execute(
        select(PipelineSession).where(PipelineSession.id == session_id)
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status == "running":
        return {"status": "running", "message": "Pipeline still processing"}

    hypotheses = (await db.execute(
        select(Hypothesis)
        .where(Hypothesis.session_id == session_id)
        .options(
            selectinload(Hypothesis.qc_result),
            selectinload(Hypothesis.experiment_plan),
            selectinload(Hypothesis.score),
        )
    )).scalars().all()

    output = []
    for h in hypotheses:
        entry = {
            "hypothesis_id": h.id, "raw_text": h.raw_text, "status": h.status,
            "parsed_structure": h.parsed_structure, "experiment_type": h.experiment_type,
            "hypothesis_quality": h.hypothesis_quality, "quality_issues": h.quality_issues,
        }
        if h.qc_result:
            entry["qc_result"] = {
                "novelty_signal": h.qc_result.novelty_signal,
                "references": h.qc_result.references,
                "evidence_score": h.qc_result.evidence_score,
                "cited_gaps": h.qc_result.cited_gaps,
            }
        if h.experiment_plan:
            entry["plan"] = {
                "plan_id": h.experiment_plan.id,
                "protocol": h.experiment_plan.protocol,
                "materials": h.experiment_plan.materials,
                "budget": h.experiment_plan.budget,
                "timeline": h.experiment_plan.timeline,
                "validation": h.experiment_plan.validation,
            }
        if h.score:
            entry["score"] = {
                "novelty_score": h.score.novelty_score,
                "novelty_rationale": h.score.novelty_rationale,
                "evidence_score": h.score.evidence_score,
                "evidence_rationale": h.score.evidence_rationale,
                "cost_score": h.score.cost_score,
                "cost_rationale": h.score.cost_rationale,
                "risk_score": h.score.risk_score,
                "risk_rationale": h.score.risk_rationale,
                "overall_rank": h.score.overall_rank,
                "recommendation_summary": h.score.recommendation_summary,
            }
        output.append(entry)

    output.sort(key=lambda x: x.get("score", {}).get("overall_rank", 9999))
    return {"session_id": session_id, "session_status": session.status, "results": output}
```

---

## `app/routers/feedback.py` — triggers synthesis

```python
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.experiment_plan import ExperimentPlan
from app.schemas.feedback import FeedbackCreate, FeedbackOut
from app.services.feedback_store import store_feedback, maybe_synthesize

router = APIRouter(tags=["feedback"])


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

    valid_sections = {"protocol", "materials", "budget", "timeline", "validation"}
    if payload.section not in valid_sections:
        raise HTTPException(400, f"section must be one of: {', '.join(valid_sections)}")

    fb = await store_feedback(db, {
        "plan_id": payload.plan_id,
        "experiment_type": payload.experiment_type,
        "section": payload.section,
        "original_content": payload.original_content,
        "correction": payload.correction,
        "rating": payload.rating,
    })

    # Fire-and-forget: check if synthesis threshold is met, synthesize if so
    async def _synthesis_task():
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as synth_db:
            await maybe_synthesize(synth_db, payload.experiment_type)

    asyncio.create_task(_synthesis_task())

    return fb
```

---

## `app/routers/recommendations.py` — unchanged from v1

See v1 spec. No changes needed.
