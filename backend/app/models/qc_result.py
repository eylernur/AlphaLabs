import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NoveltySignal(str, Enum):
    not_found = "not_found"
    similar_exists = "similar_exists"
    exact_match = "exact_match"


class QCResult(Base):
    __tablename__ = "qc_results"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    hypothesis_id: Mapped[str] = mapped_column(
        String, ForeignKey("hypotheses.id"), unique=True, index=True
    )
    novelty_signal: Mapped[str] = mapped_column(String)
    references: Mapped[list] = mapped_column(JSON, default=list)
    evidence_score: Mapped[float] = mapped_column(Float)
    cited_gaps: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
