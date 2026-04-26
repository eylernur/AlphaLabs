import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    hypothesis_id: Mapped[str] = mapped_column(
        String, ForeignKey("hypotheses.id"), unique=True, index=True
    )
    session_id: Mapped[str] = mapped_column(String, ForeignKey("pipeline_sessions.id"), index=True)
    overall_score: Mapped[float] = mapped_column(Float)
    feasibility: Mapped[float] = mapped_column(Float)
    novelty: Mapped[float] = mapped_column(Float)
    impact: Mapped[float] = mapped_column(Float)
    reasoning: Mapped[str] = mapped_column(String)
    score_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
