from pydantic import BaseModel


class PipelineStartRequest(BaseModel):
    hypotheses: list[str]


class PipelineProgressEvent(BaseModel):
    session_id: str
    hypothesis_id: str | None = None
    status: str
    message: str | None = None
    data: dict | None = None   # progressive: QC result, plan, or parser quality
