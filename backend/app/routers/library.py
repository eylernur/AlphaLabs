from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.hypothesis import Hypothesis, HypothesisStatus

router = APIRouter(prefix="/library", tags=["library"])


def _serialize_hypothesis(h: Hypothesis) -> dict:
    entry: dict = {
        "hypothesis_id": h.id,
        "raw_text": h.raw_text,
        "experiment_type": h.experiment_type,
        "created_at": h.created_at.isoformat(),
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
    return entry


@router.get("")
async def list_library(db: AsyncSession = Depends(get_db)):
    """Return all completed experiment plans across all sessions, newest first."""
    hypotheses = (await db.execute(
        select(Hypothesis)
        .where(Hypothesis.status == HypothesisStatus.complete)
        .options(
            selectinload(Hypothesis.qc_result),
            selectinload(Hypothesis.experiment_plan),
            selectinload(Hypothesis.score),
        )
        .order_by(Hypothesis.created_at.desc())
    )).scalars().all()

    return {"items": [_serialize_hypothesis(h) for h in hypotheses]}
