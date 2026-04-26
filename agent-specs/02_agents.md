# 02 — Agent Layer (v3)

## Changes from v2
- QC prompt now names ALL challenge-listed protocol repositories: protocols.io, Bio-protocol, Nature Protocols, JOVE, OpenWetWare
- Planner prompt now references ALL challenge-listed suppliers: Thermo Fisher, Sigma-Aldrich, Promega, Qiagen, IDT, ATCC, Addgene
- Planner applies MIQE Guidelines when the experiment involves qPCR
- Tavily search helpers include site-targeted queries for these sources
- All code is fully self-contained — no references to previous versions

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

## Hypothesis Parser

### `app/prompts/hypothesis_parser.py`

```python
SYSTEM = """You are a scientific hypothesis parser and validator.

Job 1 — Extract structure:
{
  "intervention": "The specific thing being changed or applied",
  "outcome": "The measurable result",
  "mechanism": "The proposed reason intervention causes outcome",
  "control": "The comparison condition",
  "measurable_threshold": "Quantitative success criterion (e.g. >30%, <0.5 mg/L)",
  "experiment_type": "One of: biosensor, cell_biology, gut_health, climate, pharmacology, genomics, other",
  "domain": "Scientific field"
}

Job 2 — Validate quality (0.0–1.0):
- 1.0: All components present and specific
- 0.7–0.9: Minor gaps (mechanism implied but not stated)
- 0.4–0.6: Major gaps (no threshold, vague outcome)
- 0.0–0.3: Not a hypothesis — a goal or question without testable structure

Return ONLY valid JSON with all structure fields plus:
  "hypothesis_quality": 0.0,
  "quality_issues": ["issue 1"]

Use null for any field that cannot be determined. Empty list for quality_issues if quality >= 0.8."""

USER_TEMPLATE = "Parse and validate this scientific hypothesis:\n\n{hypothesis}"
```

### `app/agents/hypothesis_parser.py`

```python
from app.agents.base import AsyncBaseAgent
from app.prompts.hypothesis_parser import SYSTEM, USER_TEMPLATE

class HypothesisParserAgent(AsyncBaseAgent):
    max_tokens = 512

    async def run(self, hypothesis_text: str) -> dict:
        raw = await self.call(system=SYSTEM, user=USER_TEMPLATE.format(hypothesis=hypothesis_text))
        result = self.parse_json(raw)
        result.setdefault("hypothesis_quality", 0.5)
        result.setdefault("quality_issues", [])
        return result
```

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

## Scorer

### `app/prompts/scorer.py`

```python
SYSTEM = """You are a research strategy advisor helping a Principal Investigator decide which experiments to fund. You evaluate experiment plans across four axes and assign ranks.

You receive ALL plans at once to enable relative, comparative scoring. Ranks must be unique (no ties).

Return ONLY a valid JSON array — no preamble, no markdown fences. One object per plan:

[
  {
    "hypothesis_id": "uuid string",
    "novelty_score": 0,
    "novelty_rationale": "...",
    "evidence_score": 0,
    "evidence_rationale": "...",
    "cost_score": 0,
    "cost_rationale": "...",
    "risk_score": 0,
    "risk_rationale": "...",
    "overall_rank": 1,
    "recommendation_summary": "2-3 sentence executive summary for the PI"
  }
]

Scoring axes (all 0–10):
- novelty_score: How novel is this experiment? 10 = breaks entirely new ground with cited gaps. 0 = exact replication.
- evidence_score: How strong is the supporting literature and methodology? 10 = well-evidenced mechanistic rationale, sound controls, follows field standards (e.g. MIQE for qPCR). 0 = speculative, no controls.
- cost_score: How cost-efficient is this plan? 10 = high value per dollar, achievable on a small grant. 0 = prohibitively expensive relative to potential insight.
- risk_score: How low-risk is this experiment? 10 = technically straightforward, established methods, known suppliers. 0 = high failure probability, unproven methodology.

overall_rank: 1 = highest combined scientific value. Weigh novelty and evidence most heavily; cost and risk as tiebreakers."""

USER_TEMPLATE = """Evaluate and rank these {n} experiment plans for a Principal Investigator making funding decisions.

{plans_json}"""
```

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



---

## Recommender

### `app/prompts/recommender.py`

```python
SYSTEM = """You are a research portfolio advisor. Given scored and ranked experiment plans and the PI's constraints, select the optimal subset to recommend.

Return ONLY valid JSON — no preamble, no markdown fences:

{
  "selected_ids": ["hypothesis_id_1", "hypothesis_id_2"],
  "rationale": "2-3 sentences explaining why this combination makes the best portfolio",
  "total_estimated_cost": "$X,XXX",
  "portfolio_balance": "Brief note on scientific coverage: e.g. 2 high-novelty experiments + 1 lower-risk anchor"
}

Selection criteria (in order):
1. Respect the budget limit — sum of selected plans' cost estimates must not exceed budget_limit if provided
2. Prefer higher overall_rank (lower number = better)
3. Prefer scientific diversity — avoid selecting experiments from the same domain if alternatives exist
4. If budget allows more slots than needed for top-ranked experiments, explain the tradeoff"""

USER_TEMPLATE = """PI constraints:
- Experiments to select: {n_experiments}
- Budget limit: {budget_display}

Ranked plans (rank 1 = best):
{plans_json}"""
```

### `app/agents/recommender.py`

```python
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
```

---

## Rule Synthesis Agent

### `app/prompts/synthesis.py`

```python
SYSTEM = """You are a scientific quality assurance expert. Review corrections that scientists made to AI-generated experiment plans and distill them into reusable rules.

Rules must be:
- Specific and actionable (not "be more careful")
- Scoped to the experiment type
- Written as instructions for the AI planner to follow on future plans

Return ONLY valid JSON:
{
  "rules": [
    "Always use 200 mM trehalose for HeLa cell cryopreservation — 100 mM shows poor membrane stabilization",
    "Include vehicle-only control in all gut permeability FITC-dextran assays",
    "Budget 3x biological replicates minimum for cell viability comparisons"
  ]
}

Produce 3–10 rules. Merge similar corrections into one rule. Drop corrections too specific to generalize."""

USER_TEMPLATE = """Synthesize rules from {n} scientist corrections for {experiment_type} experiments:

{corrections_json}"""
```

### `app/agents/synthesis.py`

```python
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
```

---

## `app/services/feedback_store.py`

```python
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from app.models.feedback import Feedback
from app.models.domain_rule import DomainRule
from app.agents.synthesis import SynthesisAgent
from app.config import settings
from datetime import datetime

_synthesis = SynthesisAgent()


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
    db: AsyncSession, experiment_type: str, limit: int = 3,
) -> list[dict]:
    """
    Get highest-rated corrections submitted AFTER the last synthesis run.
    These are injected as few-shot examples in the planner prompt until the
    next synthesis run absorbs them into domain rules.
    """
    rule_result = await db.execute(
        select(DomainRule).where(DomainRule.experiment_type == experiment_type)
    )
    rule_row = rule_result.scalar_one_or_none()
    since = rule_row.last_synthesized_at if rule_row else None

    query = (
        select(Feedback)
        .where(Feedback.experiment_type == experiment_type)
        .order_by(desc(Feedback.rating), desc(Feedback.created_at))
        .limit(limit)
    )
    if since:
        query = query.where(Feedback.created_at > since)

    rows = (await db.execute(query)).scalars().all()
    return [
        {"section": fb.section, "original_content": fb.original_content,
         "correction": fb.correction, "rating": fb.rating}
        for fb in rows
    ]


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
        {"section": fb.section, "original_content": fb.original_content[:300],
         "correction": fb.correction[:300], "rating": fb.rating}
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
```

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
