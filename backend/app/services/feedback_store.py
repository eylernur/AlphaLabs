from datetime import datetime

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.synthesis import SynthesisAgent
from app.config import settings
from app.models.domain_rule import DomainRule
from app.models.experiment_plan import ExperimentPlan
from app.models.feedback import Feedback
from app.models.hypothesis import Hypothesis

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
    db: AsyncSession,
    experiment_type: str,
    limit: int = 3,
    hypothesis_text: str | None = None,
) -> list[dict]:
    """
    Retrieve the most relevant prior scientist corrections.

    We still filter primarily by experiment type, but rank the candidates by a
    lightweight semantic score against the new hypothesis. This avoids blindly
    applying broad "cell_biology" feedback to unrelated protocols.
    """
    query = (
        select(Feedback, Hypothesis)
        .join(ExperimentPlan, Feedback.plan_id == ExperimentPlan.id)
        .join(Hypothesis, ExperimentPlan.hypothesis_id == Hypothesis.id)
        .where(Feedback.experiment_type == experiment_type)
        .order_by(desc(Feedback.rating), desc(Feedback.created_at))
        .limit(max(limit * 5, 10))
    )

    rows = (await db.execute(query)).all()

    scored = []
    for fb, h in rows:
        candidate_text = " ".join([
            h.raw_text or "",
            fb.section or "",
            fb.original_content or "",
            fb.correction or "",
            str((fb.annotations or {}).get("summary") or ""),
            str((fb.annotations or {}).get("category") or ""),
        ])
        similarity = _text_similarity(hypothesis_text or "", candidate_text)
        scored.append((
            similarity,
            fb.rating,
            fb.created_at,
            _feedback_to_dict(fb, h, similarity),
        ))

    scored.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return [item[3] for item in scored[:limit]]


def build_learning_trace(
    experiment_type: str,
    domain_rules: list[str],
    relevant_feedback: list[dict],
) -> dict:
    """Small, UI-friendly summary proving what learning was applied."""
    examples = []
    for fb in relevant_feedback[:3]:
        examples.append({
            "section": fb["section"],
            "category": fb.get("category"),
            "summary": fb.get("summary") or fb.get("correction"),
            "similarity": round(fb.get("similarity", 0.0), 2),
            "source_hypothesis": (fb.get("source_hypothesis") or "")[:140],
        })

    return {
        "experiment_type": experiment_type,
        "domain_rules_count": len(domain_rules),
        "domain_rules": domain_rules,
        "relevant_feedback_count": len(relevant_feedback),
        "relevant_feedback": examples,
        "learning_applied": bool(domain_rules or relevant_feedback),
    }


def _feedback_to_dict(fb: Feedback, h: Hypothesis, similarity: float) -> dict:
    annotations = fb.annotations or {}
    return {
        "section": fb.section,
        "original_content": fb.original_content,
        "correction": fb.correction,
        "rating": fb.rating,
        "annotations": annotations,
        "category": annotations.get("category"),
        "changed_fields": annotations.get("changed_fields", []),
        "summary": annotations.get("summary"),
        "similarity": similarity,
        "source_hypothesis": h.raw_text,
        "source_experiment_type": h.experiment_type,
    }


def _tokens(text: str) -> set[str]:
    stopwords = {
        "the", "and", "for", "with", "that", "this", "from", "will", "into",
        "than", "then", "have", "has", "are", "was", "were", "been", "using",
        "use", "used", "experiment", "protocol", "hypothesis", "control",
    }
    cleaned = "".join(ch.lower() if ch.isalnum() else " " for ch in text)
    return {t for t in cleaned.split() if len(t) > 2 and t not in stopwords}


def _text_similarity(left: str, right: str) -> float:
    left_tokens = _tokens(left)
    right_tokens = _tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    return overlap / max(len(left_tokens), 1)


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
            "category": (fb.annotations or {}).get("category"),
            "changed_fields": (fb.annotations or {}).get("changed_fields", []),
            "summary": (fb.annotations or {}).get("summary"),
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
