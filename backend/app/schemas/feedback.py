from datetime import datetime

from pydantic import BaseModel, Field


class FeedbackCreate(BaseModel):
    hypothesis_id: str
    experiment_plan_id: str | None = None
    section: str
    original_content: str | None = None
    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    correction: str | None = None
    experiment_type: str | None = None
    annotations: dict | None = None


class FeedbackRead(BaseModel):
    id: str
    hypothesis_id: str
    experiment_plan_id: str | None = None
    section: str
    original_content: str | None = None
    rating: int
    comment: str | None = None
    correction: str | None = None
    experiment_type: str | None = None
    annotations: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
