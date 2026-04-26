import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DomainRule(Base):
    __tablename__ = "domain_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_type: Mapped[str] = mapped_column(String, unique=True, index=True)
    rules: Mapped[list] = mapped_column(JSON, default=list)
    source_feedback_count: Mapped[int] = mapped_column(Integer, default=0)
    last_synthesized_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
