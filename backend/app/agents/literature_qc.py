from app.agents.base import AsyncBaseAgent
from app.agents.tavily_search import search_and_summarize
from app.prompts.literature_qc import SYSTEM, USER_TEMPLATE


class LiteratureQCAgent(AsyncBaseAgent):
    max_tokens = 8192

    async def run(self, hypothesis_text: str, parsed: dict) -> dict:
        intervention = parsed.get("intervention", "")
        outcome = parsed.get("outcome", "")
        domain = parsed.get("domain", "")
        threshold = parsed.get("measurable_threshold", "")

        # Build targeted search queries for challenge-listed sources
        queries = [
            f"{intervention} {outcome} protocol",
            f"{intervention} {outcome} site:protocols.io",
            f"{intervention} {outcome} site:bio-protocol.org",
            f"{intervention} {outcome} {domain} PubMed",
        ]

        search_results = await search_and_summarize(queries, max_per_query=3)

        user = USER_TEMPLATE.format(
            hypothesis=hypothesis_text,
            intervention=intervention,
            outcome=outcome,
            measurable_threshold=threshold,
            domain=domain,
            search_results=search_results,
        )

        raw = await self.call(system=SYSTEM, user=user)
        return self.parse_json(raw)
