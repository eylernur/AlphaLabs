import json

from app.agents.base import AsyncBaseAgent
from app.prompts.recommender import SYSTEM, USER_TEMPLATE


class RecommenderAgent(AsyncBaseAgent):
    max_tokens = 1024

    async def run(
        self,
        scored_plans: list[dict],
        n_experiments: int,
        budget_limit: float | None,
    ) -> dict:
        budget_display = f"${budget_limit:,.0f} USD" if budget_limit else "No limit"
        raw = await self.call(
            system=SYSTEM,
            user=USER_TEMPLATE.format(
                n_experiments=n_experiments,
                budget_display=budget_display,
                plans_json=json.dumps(scored_plans, indent=2),
            ),
        )
        result = self.parse_json(raw)
        assert "selected_ids" in result
        return result
