from datetime import datetime

from pydantic import BaseModel


class HypothesisCreate(BaseModel):
    raw_text: str


class HypothesisRead(BaseModel):
    id: str
    session_id: str
    raw_text: str
    experiment_type: str | None = None
    parsed_data: dict | None = None
    status: str
    hypothesis_quality: float | None = None
    quality_issues: list | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class HypothesisParsed(BaseModel):
    hypothesis_quality: float | None = None
    quality_issues: list | None = None
    experiment_type: str | None = None
    parsed_data: dict | None = None
