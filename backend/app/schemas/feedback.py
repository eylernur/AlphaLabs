from datetime import datetime

from pydantic import BaseModel, Field


class FeedbackCreate(BaseModel):
    plan_id: str
    section: str
    original_content: str | None = None
    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    correction: str | None = None
    experiment_type: str | None = None
    annotations: dict | None = None


class FeedbackOut(BaseModel):
    id: str
    plan_id: str
    section: str
    original_content: str | None = None
    rating: int
    comment: str | None = None
    correction: str | None = None
    experiment_type: str | None = None
    annotations: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


# Keep FeedbackRead as an alias for backward compatibility
FeedbackRead = FeedbackOut
