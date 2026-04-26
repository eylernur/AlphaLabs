from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.recommender import RecommenderAgent
from app.database import get_db
from app.models.hypothesis import Hypothesis
from app.models.session import PipelineSession
from app.schemas.recommendation import RecommendationOut, RecommendationRequest

router = APIRouter(tags=["recommendations"])

_recommender = RecommenderAgent()


@router.post("/recommendations", response_model=RecommendationOut)
async def get_recommendation(
    payload: RecommendationRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Applies PI constraints (N experiments, budget limit) to the scored plans
    and returns the recommended subset with rationale.
    Requires session status to be 'complete'.
    """
    session = (await db.execute(
        select(PipelineSession).where(PipelineSession.id == payload.session_id)
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status != "complete":
        raise HTTPException(409, "Session is not complete yet")

    hypotheses = (await db.execute(
        select(Hypothesis)
        .where(Hypothesis.session_id == payload.session_id)
        .options(
            selectinload(Hypothesis.score),
            selectinload(Hypothesis.experiment_plan),
        )
    )).scalars().all()

    scored_plans = []
    for h in hypotheses:
        if not h.score:
            continue
        budget_total = (
            h.experiment_plan.budget.get("total_estimate", "$0")
            if h.experiment_plan else "$0"
        )
        scored_plans.append({
            "hypothesis_id": h.id,
            "hypothesis_text": h.raw_text,
            "overall_rank": h.score.overall_rank,
            "novelty_score": h.score.novelty_score,
            "evidence_score": h.score.evidence_score,
            "cost_score": h.score.cost_score,
            "risk_score": h.score.risk_score,
            "recommendation_summary": h.score.recommendation_summary,
            "budget_total": budget_total,
            "experiment_type": h.experiment_type,
        })

    if not scored_plans:
        raise HTTPException(409, "No scored plans available for this session")

    return await _recommender.run(
        scored_plans=scored_plans,
        n_experiments=payload.n_experiments,
        budget_limit=payload.budget_limit,
    )
