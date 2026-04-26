# 03 — Orchestrator + SSE

---

## `app/orchestrator/sse_manager.py`

```python
import asyncio
import json
from collections import defaultdict

class SSEManager:
    def __init__(self):
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._buffers: dict[str, list[str]] = defaultdict(list)  # replay buffer per session

    def subscribe(self, session_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        # Replay buffered events to this new subscriber
        for event in self._buffers.get(session_id, []):
            q.put_nowait(event)
        self._subscribers[session_id].append(q)
        return q

    def unsubscribe(self, session_id: str, q: asyncio.Queue):
        if session_id in self._subscribers:
            try:
                self._subscribers[session_id].remove(q)
            except ValueError:
                pass

    async def broadcast(self, session_id: str, event: dict):
        payload = json.dumps(event)
        self._buffers[session_id].append(payload)
        for q in list(self._subscribers.get(session_id, [])):
            await q.put(payload)

    async def close_session(self, session_id: str):
        await self.broadcast(session_id, {"type": "session_complete"})
        # Keep buffer for 60s for late subscribers, then clean up
        await asyncio.sleep(60)
        self._buffers.pop(session_id, None)
        self._subscribers.pop(session_id, None)

sse_manager = SSEManager()
```

---

## `app/orchestrator/pipeline.py`

```python
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.hypothesis import Hypothesis, HypothesisStatus
from app.models.qc_result import QCResult, NoveltySignal
from app.models.experiment_plan import ExperimentPlan
from app.models.score import Score
from app.models.session import PipelineSession, SessionStatus
from app.agents.hypothesis_parser import HypothesisParserAgent
from app.agents.literature_qc import LiteratureQCAgent
from app.agents.experiment_planner import ExperimentPlannerAgent
from app.agents.scorer import ScorerAgent
from app.services.feedback_store import get_domain_rules, get_recent_feedback
from app.orchestrator.sse_manager import sse_manager

_parser = HypothesisParserAgent()
_qc = LiteratureQCAgent()
_planner = ExperimentPlannerAgent()
_scorer = ScorerAgent()


async def _emit(session_id: str, hypothesis_id: str | None, status: str,
                message: str = "", data: dict | None = None):
    await sse_manager.broadcast(session_id, {
        "type": "progress",
        "session_id": session_id,
        "hypothesis_id": hypothesis_id,
        "status": status,
        "message": message,
        "data": data,
    })


async def _set_status(db: AsyncSession, hypothesis_id: str,
                       status: HypothesisStatus, error: str | None = None):
    h = (await db.execute(select(Hypothesis).where(Hypothesis.id == hypothesis_id))).scalar_one()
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

            h = (await db.execute(select(Hypothesis).where(Hypothesis.id == hypothesis_id))).scalar_one()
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

            qc_row = QCResult(
                hypothesis_id=hypothesis_id,
                novelty_signal=NoveltySignal(qc_result["novelty_signal"]),
                references=qc_result.get("references", []),
                evidence_score=float(qc_result.get("evidence_score", 0.0)),
                cited_gaps=qc_result.get("cited_gaps"),
            )
            db.add(qc_row)
            await db.commit()

            await _set_status(db, hypothesis_id, HypothesisStatus.qc_done)
            # Emit full QC result — frontend renders novelty badge + refs while planner runs
            await _emit(session_id, hypothesis_id, "qc_done",
                        message=qc_result.get("novelty_signal"), data=qc_result)

            # --- Experiment Planning ---
            await _set_status(db, hypothesis_id, HypothesisStatus.planning)
            await _emit(session_id, hypothesis_id, "planning")

            exp_type = parsed.get("experiment_type", "other")
            domain_rules = await get_domain_rules(db, exp_type)
            recent_fb = await get_recent_feedback(db, exp_type)

            plan_result = await _planner.run(raw_text, parsed, qc_result, domain_rules, recent_fb)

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
            await _emit(session_id, hypothesis_id, "plan_done", data=plan_result)

            return {
                "hypothesis_id": hypothesis_id,
                "hypothesis_text": raw_text,
                "parsed": parsed,
                "qc_result": qc_result,
                "plan": plan_result,
                "plan_id": plan_row.id,
            }

        except Exception as e:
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
            s = (await db.execute(select(PipelineSession).where(PipelineSession.id == session_id))).scalar_one()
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
            h = (await db.execute(select(Hypothesis).where(Hypothesis.id == sd["hypothesis_id"]))).scalar_one_or_none()
            if h:
                h.status = HypothesisStatus.complete

        s = (await db.execute(select(PipelineSession).where(PipelineSession.id == session_id))).scalar_one()
        s.status = SessionStatus.complete
        await db.commit()

    await _emit(session_id, None, "complete", f"{len(successful)} plans scored and ranked")
    asyncio.create_task(sse_manager.close_session(session_id))
```

---

## Do Not

- Do not skip the SSE buffer replay in `subscribe()` — without it, events emitted before the client connects are lost.
- Do not `await` `sse_manager.close_session()` in the pipeline — use `create_task` so the pipeline returns immediately while cleanup happens in background.
- Do not emit plan data without the full plan object — the frontend relies on `event.data` to render progressively.
- Do not share a single `AsyncSession` across the gather — each `_process_one` opens its own session.
