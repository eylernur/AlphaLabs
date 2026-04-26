import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SessionStatus(str, Enum):
    queued = "queued"
    running = "running"
    complete = "complete"
    failed = "failed"


class SessionMode(str, Enum):
    single = "single"
    batch = "batch"


class PipelineSession(Base):
    __tablename__ = "pipeline_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    status: Mapped[str] = mapped_column(String, default=SessionStatus.queued)
    mode: Mapped[str] = mapped_column(String, default=SessionMode.single)
    n_hypotheses: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    hypotheses: Mapped[list["Hypothesis"]] = relationship(  # noqa: F821
        "Hypothesis", lazy="raise", foreign_keys="[Hypothesis.session_id]"
    )
