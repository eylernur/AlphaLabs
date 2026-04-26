from app.agents.base import AsyncBaseAgent
from app.prompts.hypothesis_parser import SYSTEM, USER_TEMPLATE


class HypothesisParserAgent(AsyncBaseAgent):
    max_tokens = 1024

    async def run(self, hypothesis_text: str) -> dict:
        raw = await self.call(system=SYSTEM, user=USER_TEMPLATE.format(hypothesis=hypothesis_text))
        result = self.parse_json(raw)
        result.setdefault("hypothesis_quality", 0.5)
        result.setdefault("quality_issues", [])
        return result
