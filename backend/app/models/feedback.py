import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    hypothesis_id: Mapped[str] = mapped_column(String, ForeignKey("hypotheses.id"), index=True)
    experiment_plan_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("experiment_plans.id"), nullable=True, index=True
    )
    section: Mapped[str] = mapped_column(String)
    original_content: Mapped[str | None] = mapped_column(String, nullable=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(String, nullable=True)
    correction: Mapped[str | None] = mapped_column(String, nullable=True)
    experiment_type: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    annotations: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
