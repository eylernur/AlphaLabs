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

        # All queries fire in parallel — total wait ≈ slowest single query.
        # Covers the five primary protocol repositories + PubMed novelty signals.
        queries = [
            # Five core protocol repositories
            f"{intervention} {outcome} site:protocols.io",
            f"{intervention} {outcome} site:bio-protocol.org",
            f"{intervention} {outcome} site:nature.com/nprot",
            f"{intervention} {outcome} site:jove.com",
            f"{intervention} {outcome} site:openwetware.org",
            # Broader novelty / prior-art sweep
            f"{intervention} {outcome} {domain} published protocol method",
            f"{intervention} {outcome} {domain} PubMed novelty",
            f"{intervention} {domain} existing approach comparison alternative",
        ]

        search_results = await search_and_summarize(queries, max_per_query=5)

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
