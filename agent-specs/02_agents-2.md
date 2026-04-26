# 02 — Agent Layer

## Model Assignments

| Agent | Model | Reason |
|---|---|---|
| Parser | Gemini 2.5 Flash | Structured extraction — fast, free |
| Literature QC | Gemini 2.5 Flash | Reasoning over Tavily search results |
| Planner | Gemini 2.5 Flash | Core synthesis + Tavily for grounding |
| Scorer | Gemini 2.5 Flash | Comparative reasoning, full plan context |
| Recommender | Gemini 2.5 Flash | Constraint filtering, brief rationale |
| Rule Synthesis | Gemini 2.5 Flash | Distillation — structured in, short out |

All agents use the same model on the free tier. If you get access to a paid tier later, promote Planner and Scorer to a stronger model.

---

## `app/agents/base.py` — Gemini via OpenAI-compatible endpoint

```python
from openai import AsyncOpenAI
import json, asyncio
from app.config import settings

client = AsyncOpenAI(
    api_key=settings.gemini_api_key,
    base_url=settings.llm_base_url,
)

class AsyncBaseAgent:
    model: str = "gemini-2.5-flash"
    max_tokens: int = 4096
    max_retries: int = 2

    async def call(self, system: str, user: str) -> str:
        for attempt in range(self.max_retries + 1):
            try:
                response = await client.chat.completions.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
                return response.choices[0].message.content
            except Exception as e:
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise

    def parse_json(self, raw: str) -> dict | list:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = "\n".join(cleaned.split("\n")[1:-1])
        return json.loads(cleaned)
```

---

## `app/agents/tavily_search.py` — shared Tavily helper

Used by QC and Planner agents for grounded search.

```python
import httpx
from app.config import settings


async def tavily_search(query: str, max_results: int = 5) -> list[dict]:
    """
    Returns list of {title, url, content} dicts.
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post("https://api.tavily.com/search", json={
            "api_key": settings.tavily_api_key,
            "query": query,
            "max_results": max_results,
            "include_answer": False,
        })
        resp.raise_for_status()
        return resp.json().get("results", [])


async def search_and_summarize(queries: list[str], max_per_query: int = 3) -> str:
    """
    Run multiple Tavily searches and format results as context for the LLM.
    """
    all_results = []
    for q in queries:
        try:
            results = await tavily_search(q, max_results=max_per_query)
            all_results.extend(results)
        except Exception:
            continue  # skip failed searches, don't crash the pipeline

    if not all_results:
        return "No search results found."

    # Deduplicate by URL
    seen = set()
    unique = []
    for r in all_results:
        if r.get("url") not in seen:
            seen.add(r.get("url"))
            unique.append(r)

    return "\n\n".join(
        f"**{r.get('title', 'Untitled')}**\nURL: {r.get('url', '')}\n{r.get('content', '')[:300]}"
        for r in unique[:12]
    )
```

---

## Hypothesis Parser — unchanged from v2

Same prompt (quality validation) and agent code. See v2 spec.

---

## Literature QC — updated prompts with ALL protocol repositories

### `app/prompts/literature_qc.py`

```python
SYSTEM = """You are a scientific literature expert performing a rapid novelty check on a hypothesis.

You will receive web search results from the following sources. Analyze them to determine if this experiment or a close variant has been done before.

PROTOCOL REPOSITORIES TO PRIORITIZE:
- protocols.io — largest structured protocol repository
- Bio-protocol — peer-reviewed, linked to published papers
- Nature Protocols — premium, high-detail protocols
- JOVE (Journal of Visualized Experiments) — video protocols with written transcripts
- OpenWetWare — community-maintained protocols

ALSO CHECK:
- PubMed / arXiv for published results
- Semantic Scholar for citation context

CLASSIFICATION:
- "not_found": no closely related protocol or published result exists
- "similar_exists": related work exists but this hypothesis has a distinct angle, organism, measurement, or threshold
- "exact_match": this exact experiment (same intervention + outcome + measurement method) has been published or protocolized

Return ONLY valid JSON:
{
  "novelty_signal": "not_found | similar_exists | exact_match",
  "references": [
    {"title": "...", "url": "...", "relevance": "one sentence explaining relation to hypothesis"}
  ],
  "evidence_score": 0.0,
  "cited_gaps": "What specific aspect of this hypothesis has NOT been tested"
}

Rules:
- references: max 3, most relevant first. Only include references with real URLs from the search results.
- evidence_score: 0.0 = nothing found, 0.5 = some related work, 1.0 = field thoroughly explored
- cited_gaps: be specific — "no published protocol tests [X] at [Y concentration] in [Z organism]"
- If a protocols.io or Bio-protocol entry matches, flag it explicitly — this is strong evidence."""

USER_TEMPLATE = """Hypothesis: {hypothesis}

Parsed components:
- Intervention: {intervention}
- Outcome: {outcome}
- Measurement: {measurable_threshold}
- Domain: {domain}

WEB SEARCH RESULTS:
{search_results}"""
```

### `app/agents/literature_qc.py`

```python
from app.agents.base import AsyncBaseAgent
from app.agents.tavily_search import search_and_summarize
from app.prompts.literature_qc import SYSTEM, USER_TEMPLATE


class LiteratureQCAgent(AsyncBaseAgent):
    max_tokens = 2048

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
```

---

## Experiment Planner — updated with ALL challenge supplier references

### `app/prompts/experiment_planner.py`

```python
SYSTEM_BASE = """You are a senior laboratory scientist with 20 years of experience. You write experiment plans that real labs execute.

You will receive web search results containing real protocols and supplier information. USE THEM to ground your plan.

PROTOCOL GROUNDING — base your protocol on published methods from:
- protocols.io (structured, citable protocols)
- Bio-protocol (peer-reviewed)
- Nature Protocols (premium detail)
- JOVE (video protocols with transcripts)
- OpenWetWare (community protocols)
Cite the source protocol in Step 1's critical_notes field.

MATERIALS SOURCING — use real catalog numbers from these suppliers:
- Thermo Fisher Scientific — thermofisher.com (general reagents, cell culture, molecular biology)
- Sigma-Aldrich / MilliporeSigma — sigmaaldrich.com (chemicals, reagents, lab supplies)
- Promega — promega.com (molecular biology kits, luciferase assays)
- Qiagen — qiagen.com (nucleic acid purification, sample prep)
- IDT (Integrated DNA Technologies) — idtdna.com (primers, oligos, qPCR probes)
- VWR / Avantor — vwr.com (general lab supplies, consumables)

CELL LINES AND BIOLOGICAL MATERIALS:
- ATCC — atcc.org (authenticated cell lines with handling protocols)
- Addgene — addgene.org (plasmids, cloning vectors, transfection protocols)

SCIENTIFIC STANDARDS:
- If the experiment involves qPCR, follow MIQE Guidelines (Minimum Information for Publication of Quantitative Real-Time PCR Experiments — PMID: 19246619)
- If using cell lines, reference ATCC handling protocols for the specific line

CATALOG NUMBER RULES:
- Use real catalog numbers from search results when available
- If you cannot verify a number, write "VERIFY — [supplier] [product name]"
- Match suppliers to their specialties (e.g. IDT for primers, Qiagen for extraction kits, ATCC for cell lines)

Return ONLY valid JSON:
{
  "protocol": [{"step": 1, "title": "...", "description": "detailed instructions with volumes, concentrations, temperatures", "duration": "2 hours", "critical_notes": "cite source protocol here for step 1; what can go wrong for other steps"}],
  "materials": [{"name": "...", "catalog_number": "real or VERIFY — supplier product", "supplier": "Thermo Fisher | Sigma-Aldrich | Promega | Qiagen | IDT | VWR | ATCC | Addgene | other", "quantity": "...", "unit_cost": "$XX", "total_cost": "$XX"}],
  "budget": {"total_estimate": "$X,XXX", "currency": "USD", "assumptions": ["..."], "line_items": [{"item": "...", "cost": "$X,XXX"}]},
  "timeline": [{"phase": 1, "name": "...", "duration_days": 5, "dependencies": [], "milestones": ["..."]}],
  "validation": {"success_criteria": ["..."], "failure_modes": ["..."], "statistical_approach": "...", "controls": ["positive", "negative", "vehicle if applicable"]}
}"""

DOMAIN_RULES_BLOCK = """
---
DOMAIN RULES FOR {experiment_type} EXPERIMENTS (learned from expert reviews — follow these):
{rules}
---"""

RECENT_FEEDBACK_BLOCK = """
---
RECENT SCIENTIST CORRECTIONS (apply these lessons):
{feedback_examples}
---"""

USER_TEMPLATE = """Generate a complete experiment plan.

HYPOTHESIS: {hypothesis}

LITERATURE QC: Novelty={novelty_signal}, Evidence={evidence_score}/1.0
References: {references_summary}
Novel aspect: {cited_gaps}

COMPONENTS: Intervention={intervention} | Outcome={outcome} | Mechanism={mechanism} | Control={control} | Threshold={measurable_threshold} | Domain={domain}

WEB SEARCH RESULTS (use these for real protocols and catalog numbers):
{search_results}

Plan must be detailed enough to order materials Monday and start by Friday."""
```

### `app/agents/experiment_planner.py`

```python
from app.agents.base import AsyncBaseAgent
from app.agents.tavily_search import search_and_summarize
from app.prompts.experiment_planner import (
    SYSTEM_BASE, DOMAIN_RULES_BLOCK, RECENT_FEEDBACK_BLOCK, USER_TEMPLATE,
)


class ExperimentPlannerAgent(AsyncBaseAgent):
    max_tokens = 8192

    async def run(
        self,
        hypothesis_text: str,
        parsed: dict,
        qc_result: dict,
        domain_rules: list[str],
        recent_feedback: list[dict],
    ) -> dict:
        system = SYSTEM_BASE

        if domain_rules:
            system += DOMAIN_RULES_BLOCK.format(
                experiment_type=parsed.get("experiment_type", "unknown"),
                rules="\n".join(f"- {r}" for r in domain_rules),
            )

        if recent_feedback:
            examples = "\n\n".join(
                f"[{fb['section']}] Rating {fb['rating']}/5:\n"
                f"AI wrote: {fb['original_content'][:200]}...\n"
                f"Corrected: {fb['correction'][:200]}..."
                for fb in recent_feedback[:3]
            )
            system += RECENT_FEEDBACK_BLOCK.format(feedback_examples=examples)

        # Build targeted search queries for grounding
        intervention = parsed.get("intervention", "")
        outcome = parsed.get("outcome", "")
        domain = parsed.get("domain", "")

        queries = [
            # Protocol search
            f"{intervention} {outcome} protocol site:protocols.io",
            f"{intervention} protocol {domain}",
            # Supplier / catalog number search
            f"{intervention} catalog number Sigma-Aldrich OR Thermo Fisher",
        ]

        # Add domain-specific searches
        exp_type = parsed.get("experiment_type", "")
        if exp_type == "cell_biology":
            cell_line = self._extract_cell_line(hypothesis_text)
            if cell_line:
                queries.append(f"{cell_line} ATCC protocol handling")
        if "qPCR" in hypothesis_text or "qpcr" in hypothesis_text.lower():
            queries.append("MIQE guidelines qPCR experimental design")
        if "primer" in hypothesis_text.lower() or "oligo" in hypothesis_text.lower():
            queries.append(f"{intervention} primer design IDT")
        if "cloning" in hypothesis_text.lower() or "transfection" in hypothesis_text.lower():
            queries.append(f"{intervention} protocol site:addgene.org")
        if "purification" in hypothesis_text.lower() or "extraction" in hypothesis_text.lower():
            queries.append(f"{intervention} kit Qiagen protocol")

        search_results = await search_and_summarize(queries, max_per_query=3)

        refs = qc_result.get("references", [])
        user = USER_TEMPLATE.format(
            hypothesis=hypothesis_text,
            novelty_signal=qc_result.get("novelty_signal", "unknown"),
            evidence_score=qc_result.get("evidence_score", 0),
            references_summary="; ".join(r.get("title", "") for r in refs[:3]) or "None",
            cited_gaps=qc_result.get("cited_gaps", "Not specified"),
            intervention=parsed.get("intervention", ""),
            outcome=parsed.get("outcome", ""),
            mechanism=parsed.get("mechanism", ""),
            control=parsed.get("control", ""),
            measurable_threshold=parsed.get("measurable_threshold", ""),
            domain=domain,
            search_results=search_results,
        )

        raw = await self.call(system=system, user=user)
        result = self.parse_json(raw)
        assert "protocol" in result and "materials" in result
        return result

    @staticmethod
    def _extract_cell_line(text: str) -> str | None:
        """Quick extraction of common cell line names from hypothesis text."""
        known_lines = [
            "HeLa", "HEK293", "HEK-293", "CHO", "Jurkat", "MCF-7", "A549",
            "U2OS", "NIH-3T3", "3T3", "SH-SY5Y", "PC-12", "Vero", "BHK-21",
            "C57BL/6", "BALB/c", "RAW264.7", "THP-1", "K562", "Caco-2",
        ]
        for line in known_lines:
            if line.lower() in text.lower():
                return line
        return None
```

---

## Scorer — unchanged from v2

Same enriched context (full validation, protocol titles, material names). See v2 spec.

### `app/agents/scorer.py`

```python
import json
from app.agents.base import AsyncBaseAgent
from app.prompts.scorer import SYSTEM, USER_TEMPLATE

class ScorerAgent(AsyncBaseAgent):
    max_tokens = 4096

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
            user=USER_TEMPLATE.format(n=len(plans_summary), plans_json=json.dumps(plans_summary, indent=2)),
        )
        return self.parse_json(raw)
```

Scorer and Recommender prompts (`app/prompts/scorer.py`, `app/prompts/recommender.py`) are unchanged from v2.

---

## Recommender — unchanged from v2

See v2 spec for full code.

---

## Rule Synthesis Agent — unchanged from v2

See v2 spec for full prompt and code.

---

## `app/services/feedback_store.py` — unchanged from v2

See v2 spec for full code.

---

## `app/config.py` — updated for Gemini + Tavily

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    gemini_api_key: str
    tavily_api_key: str
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = "gemini-2.5-flash"
    database_url: str = "sqlite+aiosqlite:///./data/ai_scientist.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False
    synthesis_threshold: int = 3

settings = Settings()
```

## `.env.example`

```env
GEMINI_API_KEY=your-google-ai-studio-key
TAVILY_API_KEY=tvly-your-tavily-key
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-2.5-flash
DATABASE_URL=sqlite+aiosqlite:///./data/ai_scientist.db
CORS_ORIGINS=["http://localhost:5173"]
DEBUG=false
SYNTHESIS_THRESHOLD=3
```

---

## How Tavily Search Queries Map to Challenge Resources

| Challenge Resource | How We Search It |
|---|---|
| protocols.io | `"{intervention} {outcome} site:protocols.io"` |
| Bio-protocol | `"{intervention} site:bio-protocol.org"` |
| Nature Protocols | Covered by general protocol query (indexed by Tavily) |
| JOVE | Covered by general protocol query |
| OpenWetWare | Covered by general protocol query |
| Thermo Fisher | `"{reagent} catalog number Thermo Fisher"` |
| Sigma-Aldrich | `"{reagent} catalog number Sigma-Aldrich"` |
| Promega | Domain-specific: molecular biology kits |
| Qiagen | Triggered by "purification" or "extraction" keywords |
| IDT | Triggered by "primer" or "oligo" keywords |
| ATCC | Triggered when a known cell line is detected |
| Addgene | Triggered by "cloning" or "transfection" keywords |
| MIQE Guidelines | Triggered when hypothesis mentions qPCR |

---

## Do Not

- Do not hardcode search queries — build them dynamically from parsed hypothesis components.
- Do not skip the `site:` operator in Tavily queries — it dramatically improves relevance for protocols.io and bio-protocol.org results.
- Do not search for ALL suppliers on every hypothesis — use keyword triggers to select relevant ones (e.g. IDT only for primer-related experiments).
- Do not crash the pipeline if a Tavily search fails — the `search_and_summarize` helper catches exceptions per query and continues.
- Do not exceed Tavily's free tier (1,000 searches/month) — each hypothesis uses 3-6 searches. Budget for ~150-300 full runs per month.
- Do not rely on search alone for catalog numbers — the LLM's training data knows many common catalog numbers. Search verifies and supplements.
