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

PLAN_SECTIONS = ("protocol", "materials", "budget", "timeline", "validation")

SECTION_QUERY_HINTS = {
    "protocol": "protocol steps durations concentrations incubation temperatures controls procedure",
    "materials": "materials reagents suppliers catalog numbers quantities equipment consumables",
    "budget": "budget cost estimate line item price assumptions funding",
    "timeline": "timeline duration phase milestones dependencies scheduling days weeks",
    "validation": "validation success criteria controls statistics failure modes reproducibility",
}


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


async def get_section_memories(
    db: AsyncSession,
    experiment_type: str,
    hypothesis_text: str,
    parsed: dict | None = None,
    limit_per_section: int = 2,
) -> dict[str, list[dict]]:
    """
    Retrieve feedback memories separately for each plan section.

    This is the lightweight RAG layer: every correction is treated as a memory
    object with metadata, before/after fields, and a source hypothesis. We rank
    candidate memories by similarity to a section-specific query.
    """
    query = (
        select(Feedback, Hypothesis)
        .join(ExperimentPlan, Feedback.plan_id == ExperimentPlan.id)
        .join(Hypothesis, ExperimentPlan.hypothesis_id == Hypothesis.id)
        .where(Feedback.experiment_type == experiment_type)
        .order_by(desc(Feedback.rating), desc(Feedback.created_at))
        .limit(75)
    )
    rows = (await db.execute(query)).all()

    parsed_bits = " ".join(
        str(parsed.get(key, ""))
        for key in ["intervention", "outcome", "mechanism", "control", "domain"]
        if parsed
    )

    memories_by_section: dict[str, list[dict]] = {}
    for section in PLAN_SECTIONS:
        section_query = " ".join([
            hypothesis_text,
            parsed_bits,
            section,
            SECTION_QUERY_HINTS[section],
        ])

        scored = []
        for fb, h in rows:
            memory_text = _memory_text(fb, h)
            section_boost = 0.25 if fb.section == section else 0.0
            category_boost = 0.1 if _category_matches_section(
                (fb.annotations or {}).get("category"), section
            ) else 0.0
            similarity = _text_similarity(section_query, memory_text) + section_boost + category_boost
            if similarity <= 0:
                continue
            scored.append((
                similarity,
                fb.rating,
                fb.created_at,
                _feedback_to_dict(fb, h, similarity),
            ))

        scored.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
        memories_by_section[section] = [item[3] for item in scored[:limit_per_section]]

    return memories_by_section


def build_learning_trace(
    experiment_type: str,
    domain_rules: list[str],
    relevant_feedback: list[dict] | dict[str, list[dict]],
    critic_fixes: list[dict] | None = None,
    critic_status: str | None = None,
    critic_error: str | None = None,
) -> dict:
    """Small, UI-friendly summary proving what learning was applied."""
    if isinstance(relevant_feedback, dict):
        flattened = [
            fb
            for section_rows in relevant_feedback.values()
            for fb in section_rows
        ]
    else:
        flattened = relevant_feedback

    # Only surface feedback that is genuinely relevant to this run.
    # Low-similarity matches (old unrelated runs) would make the card misleading.
    SIMILARITY_THRESHOLD = 0.15

    examples = []
    seen = set()
    for fb in flattened:
        if fb.get("similarity", 0.0) < SIMILARITY_THRESHOLD:
            continue
        key = (fb.get("section"), fb.get("summary"), fb.get("correction"))
        if key in seen:
            continue
        seen.add(key)
        examples.append({
            "section": fb["section"],
            "category": fb.get("category"),
            "summary": fb.get("summary") or fb.get("correction"),
            "similarity": round(fb.get("similarity", 0.0), 2),
            "source_hypothesis": (fb.get("source_hypothesis") or "")[:140],
        })
        if len(examples) >= 5:
            break

    by_section = {}
    if isinstance(relevant_feedback, dict):
        for section, rows in relevant_feedback.items():
            relevant_rows = [fb for fb in rows if fb.get("similarity", 0.0) >= SIMILARITY_THRESHOLD]
            if relevant_rows:
                by_section[section] = [
                    {
                        "category": fb.get("category"),
                        "summary": fb.get("summary") or fb.get("correction"),
                        "similarity": round(fb.get("similarity", 0.0), 2),
                    }
                    for fb in relevant_rows[:2]
                ]

    return {
        "experiment_type": experiment_type,
        "domain_rules_count": len(domain_rules),
        "domain_rules": domain_rules,
        "relevant_feedback_count": len(examples),
        "relevant_feedback": examples,
        "section_memories": by_section,
        "critic_fixes": critic_fixes or [],
        "critic_fixes_count": len(critic_fixes or []),
        "critic_status": critic_status,
        "critic_error": critic_error,
        "learning_applied": bool(domain_rules or examples or critic_fixes),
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


def _memory_text(fb: Feedback, h: Hypothesis) -> str:
    annotations = fb.annotations or {}
    changed_fields = annotations.get("changed_fields") or []
    changes_text = " ".join(
        f"{c.get('field')} {c.get('old_value')} {c.get('new_value')}"
        for c in changed_fields
    )
    return " ".join([
        h.raw_text or "",
        h.experiment_type or "",
        fb.section or "",
        fb.original_content or "",
        fb.correction or "",
        str(annotations.get("category") or ""),
        str(annotations.get("summary") or ""),
        changes_text,
    ])


def _category_matches_section(category: str | None, section: str) -> bool:
    if not category:
        return False
    category = category.lower()
    return (
        section in category
        or (section == "protocol" and category in {"protocol_duration", "concentration", "control_condition"})
        or (section == "materials" and category == "reagent_choice")
        or (section == "budget" and category == "budget_estimate")
        or (section == "timeline" and category == "timeline_assumption")
        or (section == "validation" and category in {"validation_criteria", "statistical_method", "control_condition"})
    )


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
