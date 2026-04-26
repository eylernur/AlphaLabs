from datetime import datetime

from pydantic import BaseModel


class ScoreRead(BaseModel):
    id: str
    hypothesis_id: str
    session_id: str
    overall_score: float
    feasibility: float
    novelty: float
    impact: float
    reasoning: str
    score_details: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ScoreWithHypothesis(ScoreRead):
    raw_text: str
    experiment_type: str | None = None
