import json

from app.agents.base import AsyncBaseAgent
from app.prompts.scorer import SYSTEM, USER_TEMPLATE


class ScorerAgent(AsyncBaseAgent):
    max_tokens = 8192

    async def run(self, plans_with_context: list[dict]) -> list[dict]:
        plans_summary = []
        for p in plans_with_context:
            plan = p["plan"]
            budget = plan.get("budget", {})
            plans_summary.append({
                "hypothesis_id": p["hypothesis_id"],
                "hypothesis": p["hypothesis_text"],
                "novelty_signal": p["qc_result"].get("novelty_signal"),
                "evidence_score_qc": p["qc_result"].get("evidence_score"),
                "cited_gaps": p["qc_result"].get("cited_gaps"),
                "references": [r.get("title") for r in p["qc_result"].get("references", [])],
                "budget_total": budget.get("total_estimate"),
                "budget_assumptions": budget.get("assumptions", []),
                "protocol_steps": [
                    {"title": s.get("title"), "duration": s.get("duration"),
                     "critical_notes": s.get("critical_notes")}
                    for s in plan.get("protocol", [])
                ],
                "key_materials": [
                    f"{m.get('name')} ({m.get('supplier')})"
                    for m in plan.get("materials", [])[:10]
                ],
                "timeline_total_days": sum(
                    ph.get("duration_days", 0) for ph in plan.get("timeline", [])
                ),
                "validation": plan.get("validation", {}),
            })

        raw = await self.call(
            system=SYSTEM,
            user=USER_TEMPLATE.format(
                n=len(plans_summary),
                plans_json=json.dumps(plans_summary, indent=2),
            ),
        )
        return self.parse_json(raw)
