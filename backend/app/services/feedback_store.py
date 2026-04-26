from datetime import datetime

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.synthesis import SynthesisAgent
from app.config import settings
from app.models.domain_rule import DomainRule
from app.models.feedback import Feedback

_synthesis = SynthesisAgent()


async def store_feedback(db: AsyncSession, data: dict) -> Feedback:
    fb = Feedback(**data)
    db.add(fb)
    await db.commit()
    await db.refresh(fb)
    return fb


async def get_domain_rules(db: AsyncSession, experiment_type: str) -> list[str]:
    """Get synthesized rules for this experiment type. Returns empty list if none yet."""
    result = await db.execute(
        select(DomainRule).where(DomainRule.experiment_type == experiment_type)
    )
    row = result.scalar_one_or_none()
    return row.rules if row else []


async def get_recent_feedback(
    db: AsyncSession, experiment_type: str, limit: int = 3,
) -> list[dict]:
    """
    Get highest-rated corrections submitted AFTER the last synthesis run.
    These are injected as few-shot examples in the planner prompt until the
    next synthesis run absorbs them into domain rules.
    """
    rule_result = await db.execute(
        select(DomainRule).where(DomainRule.experiment_type == experiment_type)
    )
    rule_row = rule_result.scalar_one_or_none()
    since = rule_row.last_synthesized_at if rule_row else None

    query = (
        select(Feedback)
        .where(Feedback.experiment_type == experiment_type)
        .order_by(desc(Feedback.rating), desc(Feedback.created_at))
        .limit(limit)
    )
    if since:
        query = query.where(Feedback.created_at > since)

    rows = (await db.execute(query)).scalars().all()
    return [
        {
            "section": fb.section,
            "original_content": fb.original_content,
            "correction": fb.correction,
            "rating": fb.rating,
        }
        for fb in rows
    ]


async def count_unsynthesized(db: AsyncSession, experiment_type: str) -> int:
    """Count corrections accumulated since the last synthesis run."""
    rule_result = await db.execute(
        select(DomainRule).where(DomainRule.experiment_type == experiment_type)
    )
    rule_row = rule_result.scalar_one_or_none()
    since = rule_row.last_synthesized_at if rule_row else None

    query = select(func.count()).select_from(Feedback).where(
        Feedback.experiment_type == experiment_type
    )
    if since:
        query = query.where(Feedback.created_at > since)

    return (await db.execute(query)).scalar() or 0


async def maybe_synthesize(db: AsyncSession, experiment_type: str):
    """
    Trigger rule synthesis if enough new corrections have accumulated.
    Called as a fire-and-forget background task from the feedback router.
    """
    count = await count_unsynthesized(db, experiment_type)
    if count < settings.synthesis_threshold:
        return

    # Fetch ALL corrections for this type — rules are cumulative across all runs
    all_fb = (await db.execute(
        select(Feedback)
        .where(Feedback.experiment_type == experiment_type)
        .order_by(desc(Feedback.rating))
    )).scalars().all()

    corrections = [
        {
            "section": fb.section,
            "original_content": (fb.original_content or "")[:300],
            "correction": (fb.correction or "")[:300],
            "rating": fb.rating,
        }
        for fb in all_fb
    ]

    rules = await _synthesis.run(experiment_type, corrections)

    # Upsert: update existing rule row or create a new one
    existing = (await db.execute(
        select(DomainRule).where(DomainRule.experiment_type == experiment_type)
    )).scalar_one_or_none()

    if existing:
        existing.rules = rules
        existing.source_feedback_count = len(all_fb)
        existing.last_synthesized_at = datetime.utcnow()
    else:
        db.add(DomainRule(
            experiment_type=experiment_type,
            rules=rules,
            source_feedback_count=len(all_fb),
        ))
    await db.commit()
