import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Hypothesis(Base):
    __tablename__ = "hypotheses"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("pipeline_sessions.id"), index=True)
    raw_text: Mapped[str] = mapped_column(String)
    experiment_type: Mapped[str | None] = mapped_column(String, nullable=True)
    parsed_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String, default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Parser quality assessment
    hypothesis_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_issues: Mapped[list | None] = mapped_column(JSON, nullable=True)
