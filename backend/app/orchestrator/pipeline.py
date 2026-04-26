import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.experiment_planner import ExperimentPlannerAgent
from app.agents.hypothesis_parser import HypothesisParserAgent
from app.agents.literature_qc import LiteratureQCAgent
from app.agents.memory_critic import MemoryCriticAgent
from app.agents.scorer import ScorerAgent
from app.database import AsyncSessionLocal
from app.models.experiment_plan import ExperimentPlan
from app.models.hypothesis import Hypothesis, HypothesisStatus
from app.models.qc_result import NoveltySignal, QCResult
from app.models.score import Score
from app.models.session import PipelineSession, SessionStatus
from app.orchestrator.sse_manager import sse_manager
from app.services.feedback_store import build_learning_trace, get_domain_rules, get_section_memories

logger = logging.getLogger(__name__)

_parser = HypothesisParserAgent()
_qc = LiteratureQCAgent()
_planner = ExperimentPlannerAgent()
_memory_critic = MemoryCriticAgent()
_scorer = ScorerAgent()


def _max_memory_similarity(section_memories: dict[str, list[dict]]) -> float:
    scores = [
        float(memory.get("similarity", 0.0) or 0.0)
        for memories in section_memories.values()
        for memory in memories
    ]
    return max(scores) if scores else 0.0


def _should_run_memory_critic(
    domain_rules: list[str],
    section_memories: dict[str, list[dict]],
) -> bool:
    """Keep critic out of the hot path unless there is real learning context."""
    return bool(domain_rules) or _max_memory_similarity(section_memories) >= 0.35


async def _emit(
    session_id: str,
    hypothesis_id: str | None,
    status: str,
    message: str = "",
    data: dict | None = None,
):
    await sse_manager.broadcast(session_id, {
        "type": "progress",
        "session_id": session_id,
        "hypothesis_id": hypothesis_id,
        "status": status,
        "message": message,
        "data": data,
    })


async def _set_status(
    db: AsyncSession,
    hypothesis_id: str,
    status: HypothesisStatus,
    error: str | None = None,
):
    h = (await db.execute(
        select(Hypothesis).where(Hypothesis.id == hypothesis_id)
    )).scalar_one()
    h.status = status
    if error:
        h.error_message = error
    await db.commit()


async def _process_one(session_id: str, hypothesis_id: str, raw_text: str) -> dict | None:
    """Parse → QC → Plan for one hypothesis. Returns scorer-ready dict or None on failure."""
    async with AsyncSessionLocal() as db:
        try:
            # --- Parse ---
            await _set_status(db, hypothesis_id, HypothesisStatus.parsing)
            await _emit(session_id, hypothesis_id, "parsing")

            parsed = await _parser.run(raw_text)

            h = (await db.execute(
                select(Hypothesis).where(Hypothesis.id == hypothesis_id)
            )).scalar_one()
            h.parsed_structure = parsed
            h.experiment_type = parsed.get("experiment_type", "other")
            h.hypothesis_quality = parsed.get("hypothesis_quality")
            h.quality_issues = parsed.get("quality_issues")
            await db.commit()

            # Emit parsed data so frontend can show quality warnings immediately
            await _emit(session_id, hypothesis_id, "parsed", data={
                "hypothesis_quality": parsed.get("hypothesis_quality"),
                "quality_issues": parsed.get("quality_issues", []),
                "experiment_type": parsed.get("experiment_type"),
            })

            # --- Literature QC ---
            await _set_status(db, hypothesis_id, HypothesisStatus.qc_running)
            await _emit(session_id, hypothesis_id, "qc_running")

            qc_result = await _qc.run(raw_text, parsed)

            raw_signal = qc_result.get("novelty_signal", "incremental")
            try:
                novelty_signal = NoveltySignal(raw_signal.lower() if isinstance(raw_signal, str) else raw_signal)
            except (ValueError, AttributeError):
                logger.warning("Unknown novelty_signal %r — defaulting to incremental", raw_signal)
                novelty_signal = NoveltySignal.incremental

            qc_row = QCResult(
                hypothesis_id=hypothesis_id,
                novelty_signal=novelty_signal,
                references=qc_result.get("references", []),
                evidence_score=float(qc_result.get("evidence_score", 0.0)),
                cited_gaps=qc_result.get("cited_gaps"),
            )
            db.add(qc_row)
            await db.commit()

            await _set_status(db, hypothesis_id, HypothesisStatus.qc_done)
            # Emit full QC result — frontend renders novelty badge + refs while planner runs
            await _emit(
                session_id, hypothesis_id, "qc_done",
                message=qc_result.get("novelty_signal"),
                data=qc_result,
            )

            # --- Experiment Planning ---
            await _set_status(db, hypothesis_id, HypothesisStatus.planning)
            await _emit(session_id, hypothesis_id, "planning")

            exp_type = parsed.get("experiment_type", "other")
            domain_rules = await get_domain_rules(db, exp_type)
            try:
                section_memories = await get_section_memories(db, exp_type, raw_text, parsed)
            except Exception as mem_err:
                logger.warning("get_section_memories failed (non-fatal): %s", mem_err)
                section_memories = {}

            plan_result = await _planner.run(
                raw_text,
                parsed,
                qc_result,
                domain_rules,
                section_memories,
            )
            critic_fixes = []
            critic_status = "skipped_no_relevant_memory"
            critic_error = None
            if _should_run_memory_critic(domain_rules, section_memories):
                try:
                    critic_result = await _memory_critic.run(
                        plan_result,
                        section_memories,
                        domain_rules,
                    )
                    plan_result = critic_result["plan"]
                    critic_fixes = critic_result.get("applied_fixes", [])
                    critic_status = "applied" if critic_fixes else "checked_no_fixes"
                except Exception as e:
                    # The critic is an improvement layer, not a required pipeline stage.
                    # Fall back to the planner output so batch runs don't lose hypotheses.
                    critic_status = "failed_fallback_used"
                    critic_error = str(e)[:300]

            learning_trace = build_learning_trace(
                exp_type,
                domain_rules,
                section_memories,
                critic_fixes=critic_fixes,
                critic_status=critic_status,
                critic_error=critic_error,
            )

            plan_row = ExperimentPlan(
                hypothesis_id=hypothesis_id,
                protocol=plan_result.get("protocol", []),
                materials=plan_result.get("materials", []),
                budget=plan_result.get("budget", {}),
                timeline=plan_result.get("timeline", []),
                validation=plan_result.get("validation", {}),
            )
            db.add(plan_row)
            await db.commit()
            await db.refresh(plan_row)

            await _set_status(db, hypothesis_id, HypothesisStatus.plan_done)
            # Emit full plan — frontend renders it progressively
            await _emit(
                session_id,
                hypothesis_id,
                "plan_done",
                data={**plan_result, "learning_trace": learning_trace},
            )

            return {
                "hypothesis_id": hypothesis_id,
                "hypothesis_text": raw_text,
                "parsed": parsed,
                "qc_result": qc_result,
                "plan": plan_result,
                "plan_id": plan_row.id,
            }

        except Exception as e:
            logger.exception("Pipeline failed for hypothesis %s: %s", hypothesis_id, e)
            await _set_status(db, hypothesis_id, HypothesisStatus.failed, str(e))
            await _emit(session_id, hypothesis_id, "failed", str(e))
            return None


async def run_pipeline(session_id: str):
    """Entry point — called as background task from the router."""
    async with AsyncSessionLocal() as db:
        hypotheses = (await db.execute(
            select(Hypothesis).where(Hypothesis.session_id == session_id)
        )).scalars().all()

    if not hypotheses:
        await sse_manager.close_session(session_id)
        return

    await _emit(session_id, None, "started", f"Processing {len(hypotheses)} hypothesis(es)")

    # Fan-out: all hypotheses in parallel
    results = await asyncio.gather(*[
        _process_one(session_id, h.id, h.raw_text) for h in hypotheses
    ])

    successful = [r for r in results if r is not None]

    if not successful:
        async with AsyncSessionLocal() as db:
            s = (await db.execute(
                select(PipelineSession).where(PipelineSession.id == session_id)
            )).scalar_one()
            s.status = SessionStatus.failed
            await db.commit()
        await _emit(session_id, None, "failed", "All hypotheses failed")
        await sse_manager.close_session(session_id)
        return

    # Funnel: score all plans together
    await _emit(session_id, None, "scoring", f"Scoring {len(successful)} plans")

    try:
        scores = await _scorer.run(successful)
    except Exception as e:
        await _emit(session_id, None, "failed", f"Scoring failed: {e}")
        await sse_manager.close_session(session_id)
        return

    # Persist scores + mark complete
    async with AsyncSessionLocal() as db:
        for sd in scores:
            db.add(Score(
                hypothesis_id=sd["hypothesis_id"],
                novelty_score=sd["novelty_score"],
                novelty_rationale=sd["novelty_rationale"],
                evidence_score=sd["evidence_score"],
                evidence_rationale=sd["evidence_rationale"],
                cost_score=sd["cost_score"],
                cost_rationale=sd["cost_rationale"],
                risk_score=sd["risk_score"],
                risk_rationale=sd["risk_rationale"],
                overall_rank=sd["overall_rank"],
                recommendation_summary=sd["recommendation_summary"],
            ))
            h = (await db.execute(
                select(Hypothesis).where(Hypothesis.id == sd["hypothesis_id"])
            )).scalar_one_or_none()
            if h:
                h.status = HypothesisStatus.complete

        s = (await db.execute(
            select(PipelineSession).where(PipelineSession.id == session_id)
        )).scalar_one()
        s.status = SessionStatus.complete
        await db.commit()

    await _emit(session_id, None, "complete", f"{len(successful)} plans scored and ranked")
    asyncio.create_task(sse_manager.close_session(session_id))
