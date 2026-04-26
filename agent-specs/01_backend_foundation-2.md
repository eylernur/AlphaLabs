# 01 — Backend Foundation
---

## `requirements.txt`

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
gunicorn==23.0.0
sqlalchemy[asyncio]==2.0.36
aiosqlite==0.20.0
asyncpg==0.30.0
pydantic==2.9.0
pydantic-settings==2.5.0
anthropic==0.40.0
sse-starlette==2.1.3
python-multipart==0.0.12
python-dotenv==1.0.1
```

---

## `app/config.py`

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    anthropic_api_key: str
    database_url: str = "sqlite+aiosqlite:///./data/ai_scientist.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False
    synthesis_threshold: int = 3   # synthesize rules after N new corrections per type

settings = Settings()
```

---

## `app/database.py`

```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.config import settings
import os

if settings.database_url.startswith("sqlite"):
    os.makedirs("data", exist_ok=True)

engine_kwargs = {"echo": settings.debug}
if "postgresql" in settings.database_url:
    engine_kwargs.update(pool_size=5, max_overflow=10)

engine = create_async_engine(settings.database_url, **engine_kwargs)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session

async def init_db():
    from app.models import __all_models__  # noqa: F401
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

---

## New model: `app/models/domain_rule.py`

```python
from sqlalchemy import String, Integer, JSON, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from datetime import datetime
import uuid

class DomainRule(Base):
    __tablename__ = "domain_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_type: Mapped[str] = mapped_column(String, unique=True, index=True)
    rules: Mapped[list] = mapped_column(JSON, default=list)
    source_feedback_count: Mapped[int] = mapped_column(Integer, default=0)
    last_synthesized_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

---

## Changed model fields: `app/models/hypothesis.py`

Add to the Hypothesis model (after existing columns):

```python
from sqlalchemy import Float

    # Parser quality assessment
    hypothesis_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_issues: Mapped[list | None] = mapped_column(JSON, nullable=True)
```

---

## Changed schema: `app/schemas/pipeline.py`

```python
from pydantic import BaseModel

class PipelineProgressEvent(BaseModel):
    session_id: str
    hypothesis_id: str | None = None
    status: str
    message: str | None = None
    data: dict | None = None   # progressive: QC result, plan, or parser quality
```

---

## Changed schema: `app/schemas/recommendation.py`

```python
from pydantic import BaseModel, Field

class RecommendationRequest(BaseModel):
    session_id: str
    n_experiments: int = Field(ge=1, le=10)
    budget_limit: float | None = None
```

---

## `app/models/__init__.py`

```python
from app.models.session import PipelineSession
from app.models.hypothesis import Hypothesis
from app.models.qc_result import QCResult
from app.models.experiment_plan import ExperimentPlan
from app.models.score import Score
from app.models.feedback import Feedback
from app.models.domain_rule import DomainRule

__all_models__ = [PipelineSession, Hypothesis, QCResult, ExperimentPlan, Score, Feedback, DomainRule]
```

---

## Global type fix

In every model file (`session.py`, `hypothesis.py`, `qc_result.py`, `experiment_plan.py`, `score.py`, `feedback.py`), replace:

```python
# WRONG
from sqlalchemy import DateTime
created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())

# CORRECT
from datetime import datetime
created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

The SQLAlchemy column type `DateTime` still goes in `mapped_column(DateTime, ...)`, but the Python type annotation must be `datetime`.
