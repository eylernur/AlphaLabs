import json

from app.agents.base import AsyncBaseAgent
from app.prompts.synthesis import SYSTEM, USER_TEMPLATE


class SynthesisAgent(AsyncBaseAgent):
    max_tokens = 2048

    async def run(self, experiment_type: str, corrections: list[dict]) -> list[str]:
        raw = await self.call(
            system=SYSTEM,
            user=USER_TEMPLATE.format(
                experiment_type=experiment_type,
                n=len(corrections),
                corrections_json=json.dumps(corrections, indent=2),
            ),
        )
        result = self.parse_json(raw)
        return result["rules"]
