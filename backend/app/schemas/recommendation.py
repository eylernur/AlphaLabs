from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    session_id: str
    n_experiments: int = Field(ge=1, le=10)
    budget_limit: float | None = None


class RecommendationResult(BaseModel):
    hypothesis_id: str
    rank: int
    overall_score: float
    reasoning: str
    raw_text: str
    experiment_type: str | None = None
