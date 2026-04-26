from datetime import datetime

from pydantic import BaseModel


class ScoreRead(BaseModel):
    id: str
    hypothesis_id: str
    novelty_score: float
    novelty_rationale: str
    evidence_score: float
    evidence_rationale: str
    cost_score: float
    cost_rationale: str
    risk_score: float
    risk_rationale: str
    overall_rank: int
    recommendation_summary: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ScoreWithHypothesis(ScoreRead):
    raw_text: str
    experiment_type: str | None = None
