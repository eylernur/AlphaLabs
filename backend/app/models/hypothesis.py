import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class HypothesisStatus(str, Enum):
    queued = "queued"
    parsing = "parsing"
    parsed = "parsed"
    qc_running = "qc_running"
    qc_done = "qc_done"
    planning = "planning"
    plan_done = "plan_done"
    scoring = "scoring"
    complete = "complete"
    failed = "failed"


class Hypothesis(Base):
    __tablename__ = "hypotheses"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("pipeline_sessions.id"), index=True)
    raw_text: Mapped[str] = mapped_column(String)
    experiment_type: Mapped[str | None] = mapped_column(String, nullable=True)
    parsed_structure: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String, default=HypothesisStatus.queued)
    error_message: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Parser quality assessment
    hypothesis_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_issues: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Relationships — always loaded explicitly via selectinload
    qc_result: Mapped["QCResult"] = relationship(  # noqa: F821
        "QCResult", lazy="raise", uselist=False, foreign_keys="[QCResult.hypothesis_id]"
    )
    experiment_plan: Mapped["ExperimentPlan"] = relationship(  # noqa: F821
        "ExperimentPlan", lazy="raise", uselist=False,
        foreign_keys="[ExperimentPlan.hypothesis_id]"
    )
    score: Mapped["Score"] = relationship(  # noqa: F821
        "Score", lazy="raise", uselist=False, foreign_keys="[Score.hypothesis_id]"
    )
