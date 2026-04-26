import json
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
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


def _flatten_json(value, prefix: str = "") -> dict[str, object]:
    """Flatten nested JSON so feedback can store precise before/after changes."""
    if isinstance(value, dict):
        out = {}
        for key, child in value.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            out.update(_flatten_json(child, child_prefix))
        return out
    if isinstance(value, list):
        out = {}
        for idx, child in enumerate(value):
            child_prefix = f"{prefix}[{idx}]" if prefix else f"[{idx}]"
            out.update(_flatten_json(child, child_prefix))
        return out
    return {prefix: value}


def _changed_fields(before, after) -> list[dict]:
    before_flat = _flatten_json(before)
    after_flat = _flatten_json(after)
    keys = sorted(set(before_flat) | set(after_flat))
    changes = []
    for key in keys:
        old_value = before_flat.get(key)
        new_value = after_flat.get(key)
        if old_value != new_value:
            changes.append({
                "field": key,
                "old_value": old_value,
                "new_value": new_value,
            })
    return changes


def _classify_correction(section: str, correction: str, changes: list[dict]) -> str:
    text = f"{section} {correction} {' '.join(c['field'] for c in changes)}".lower()
    if "duration" in text or "hour" in text or "minute" in text or "day" in text:
        return "protocol_duration" if section == "protocol" else "timeline_assumption"
    if "catalog" in text or "supplier" in text or "reagent" in text or "material" in text:
        return "reagent_choice"
    if "concentration" in text or " mm" in text or "µm" in text or "um" in text or "dose" in text:
        return "concentration"
    if "control" in text:
        return "control_condition"
    if "statistical" in text or "power" in text or "sample size" in text or "n=" in text:
        return "statistical_method"
    if "budget" in text or "cost" in text or "$" in text:
        return "budget_estimate"
    if "success" in text or "validation" in text or "failure" in text:
        return "validation_criteria"
    return f"{section}_correction"


def _step_name(field: str, before_data) -> str | None:
    """
    If the changed field path starts with a list index (e.g. "[0].duration"),
    try to find a human-readable step name from the item at that index.
    """
    if not isinstance(before_data, list):
        return None
    m = re.match(r"\[(\d+)\]", field)
    if not m:
        return None
    idx = int(m.group(1))
    if idx >= len(before_data) or not isinstance(before_data[idx], dict):
        return None
    item = before_data[idx]
    return item.get("title") or item.get("name") or item.get("phase") or None


def _humanize_prop(prop: str) -> str:
    """Turn a JSON field name like 'duration_days' into 'duration'."""
    return prop.replace("_", " ").replace("days", "").strip()


def _summarize_change(section: str, correction: str, changes: list[dict], before_data=None) -> str:
    """
    Produce a plain-English, context-independent sentence a scientist can read.

    Example output:
      "In a similar experiment, a scientist corrected the 'Electrode Fabrication'
       step: duration changed from 3 hours to 2 hours."
    """
    if not changes:
        return (
            f"A scientist noted the following about the {section} section: {correction}"
        )

    first = changes[0]
    field = first.get("field", "")
    old_value = first.get("old_value")
    new_value = first.get("new_value")

    if old_value is not None and new_value is not None:
        name = _step_name(field, before_data)
        prop = _humanize_prop(field.split(".")[-1] if "." in field else field)
        if name:
            return (
                f"In a similar experiment, a scientist corrected the '{name}' step: "
                f"{prop} changed from {old_value!r} to {new_value!r}."
            )
        return (
            f"In a similar experiment, a scientist corrected the {section} section: "
            f"{prop} changed from {old_value!r} to {new_value!r}."
        )

    return f"A scientist corrected the {section} section in a similar experiment: {correction}"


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
    changes = _changed_fields(current_data, updated_data)
    annotations = {
        "category": _classify_correction(body.section, body.correction, changes),
        "changed_fields": changes,
        "summary": _summarize_change(body.section, body.correction, changes, before_data=current_data),
    }

    # Persist — flag_modified is required for SQLAlchemy to detect JSON column mutations
    setattr(plan, body.section, updated_data)
    flag_modified(plan, body.section)
    await db.commit()

    return {
        "section": body.section,
        "updated_data": updated_data,
        "annotations": annotations,
        # Return the original content so the feedback POST can store it verbatim
        # without the frontend needing to track section state separately.
        "original_content": json.dumps(current_data, indent=2) if not isinstance(current_data, str) else current_data,
    }
