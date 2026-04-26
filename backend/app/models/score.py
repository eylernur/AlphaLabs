import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    hypothesis_id: Mapped[str] = mapped_column(
        String, ForeignKey("hypotheses.id"), unique=True, index=True
    )
    novelty_score: Mapped[float] = mapped_column(Float)
    novelty_rationale: Mapped[str] = mapped_column(String)
    evidence_score: Mapped[float] = mapped_column(Float)
    evidence_rationale: Mapped[str] = mapped_column(String)
    cost_score: Mapped[float] = mapped_column(Float)
    cost_rationale: Mapped[str] = mapped_column(String)
    risk_score: Mapped[float] = mapped_column(Float)
    risk_rationale: Mapped[str] = mapped_column(String)
    overall_rank: Mapped[int] = mapped_column(Integer)
    recommendation_summary: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
