from datetime import datetime

from pydantic import BaseModel


class ExperimentPlanRead(BaseModel):
    id: str
    hypothesis_id: str
    protocol: dict
    materials: list
    budget: dict
    timeline: dict
    validation: dict
    created_at: datetime

    model_config = {"from_attributes": True}
