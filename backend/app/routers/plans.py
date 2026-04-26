import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.agents.base import AsyncBaseAgent
from app.database import get_db
from app.models.experiment_plan import ExperimentPlan

router = APIRouter(prefix="/plans", tags=["plans"])

SECTION_KEYS = {"protocol", "materials", "budget", "timeline", "validation"}


class ApplyCorrectionRequest(BaseModel):
    section: str
    correction: str


class CorrectionAgent(AsyncBaseAgent):
    max_tokens: int = 4096
    json_mode: bool = True
    reasoning_effort: str | None = "low"  # needs minimal reasoning to locate + modify fields


_agent = CorrectionAgent()

_SYSTEM = """You are a scientific protocol editor. You receive a section of a structured experiment plan as JSON and a scientist's plain-text correction. Apply the correction precisely to the JSON and return the updated section as valid JSON.

Rules:
- Return ONLY the updated JSON (same structure/type as the input — array stays array, object stays object).
- Apply the correction literally. If the scientist says "4 hours", change that duration to "4 hours".
- Do not change anything the correction does not mention.
- Do not add commentary.
"""


async def _apply_correction(section: str, current_data, correction: str):
    user = f"""Section: {section}

Current data:
{json.dumps(current_data, indent=2)}

Scientist correction:
{correction}

Return the updated {section} JSON."""

    raw = await _agent.call(_SYSTEM, user)
    return _agent.parse_json(raw)


@router.post("/{plan_id}/apply-correction")
async def apply_correction(
    plan_id: str,
    body: ApplyCorrectionRequest,
    db: AsyncSession = Depends(get_db),
):
    if body.section not in SECTION_KEYS:
        raise HTTPException(status_code=400, detail=f"Unknown section '{body.section}'")

    plan = await db.get(ExperimentPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    current_data = getattr(plan, body.section)
    updated_data = await _apply_correction(body.section, current_data, body.correction)

    # Persist — flag_modified is required for SQLAlchemy to detect JSON column mutations
    setattr(plan, body.section, updated_data)
    flag_modified(plan, body.section)
    await db.commit()

    return {"section": body.section, "updated_data": updated_data}
