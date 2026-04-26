from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    session_id: str
    n_experiments: int = Field(ge=1, le=10)
    budget_limit: float | None = None


class RecommendationOut(BaseModel):
    selected_ids: list[str]
    rationale: str
    total_estimated_cost: str
    portfolio_balance: str
