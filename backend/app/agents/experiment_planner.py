import json
import logging

from app.agents.base import AsyncBaseAgent
from app.agents.tavily_search import search_and_summarize
from app.prompts.experiment_planner import (
    DOMAIN_RULES_BLOCK,
    RECENT_FEEDBACK_BLOCK,
    SYSTEM_BASE,
    USER_TEMPLATE,
)

logger = logging.getLogger(__name__)


# Splitting the plan into two LLM calls eliminates output-token truncation as a
# failure mode — each call returns a small, well-bounded JSON fragment.
# Total wall-time impact is minimal because the calls are sequential anyway and
# each is roughly half the size of the old monolithic call.

_SYSTEM_CORE = SYSTEM_BASE + """

For THIS call, return ONLY:
{
  "protocol": [...],
  "materials": [...]
}
Do not include budget, timeline, or validation in this response."""


_SYSTEM_TAIL = """You are a senior laboratory scientist and budget analyst. You will receive an experiment hypothesis and the protocol+materials section of its plan. Generate ONLY the budget, timeline, and validation sections.

PRICING REFERENCE — use these real-world anchor prices:
- Standard commercial antibody (primary): $300–$400
- Secondary antibody / HRP conjugate: $150–$250
- ELISA kit (96-well): $500–$700
- RT-qPCR kit (100 rxn): $200–$350
- Cell viability assay kit: $150–$300
- Protein purification column (single-use): $80–$150
- Western blot consumables per experiment: $50–$100 (film/membrane/blocking)
- Lab disposables (tips, tubes, plates) per experiment: $50–$150
- Researcher time (postdoc): $40/h fully-loaded
- Reagent-grade chemicals (per bottle): $50–$200
- Equipment use fees: $20–$100/h for shared instruments

SCOPE RULE: Plan for a single-lab, proof-of-concept study with n≥3 biological replicates. Do NOT plan a clinical trial or multi-site study unless the hypothesis explicitly requires it.

Return ONLY:
{
  "budget": {"total_estimate": "$X,XXX", "currency": "USD", "assumptions": ["..."], "line_items": [{"item": "...", "cost": "$X,XXX", "quantity": "..."}]},
  "timeline": [{"phase": 1, "name": "...", "duration_days": 5, "dependencies": [], "milestones": ["..."]}],
  "validation": {"success_criteria": ["..."], "failure_modes": ["..."], "statistical_approach": "...", "controls": ["positive", "negative", "vehicle if applicable"]}
}"""


class ExperimentPlannerAgent(AsyncBaseAgent):
    max_tokens = 16384
    # Temperature 0 = fully deterministic budget/protocol generation.
    # The same hypothesis must produce the same cost estimate every time.
    temperature = 0

    async def run(
        self,
        hypothesis_text: str,
        parsed: dict,
        qc_result: dict,
        domain_rules: list[str],
        recent_feedback: list[dict] | dict[str, list[dict]],
    ) -> dict:
        learning_block = ""
        if domain_rules:
            learning_block += DOMAIN_RULES_BLOCK.format(
                experiment_type=parsed.get("experiment_type", "unknown"),
                rules="\n".join(f"- {r}" for r in domain_rules),
            )
        if recent_feedback:
            examples = self._format_feedback_examples(recent_feedback)
            if examples.strip():
                learning_block += RECENT_FEEDBACK_BLOCK.format(feedback_examples=examples)

        intervention = parsed.get("intervention", "")
        outcome = parsed.get("outcome", "")
        domain = parsed.get("domain", "")

        queries = [
            f"{intervention} {outcome} protocol site:protocols.io",
            f"{intervention} protocol {domain}",
            f"{intervention} catalog number Sigma-Aldrich OR Thermo Fisher",
        ]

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
            intervention=intervention,
            outcome=outcome,
            mechanism=parsed.get("mechanism", ""),
            control=parsed.get("control", ""),
            measurable_threshold=parsed.get("measurable_threshold", ""),
            domain=domain,
            search_results=search_results,
        )

        # --- Call 1: protocol + materials ---
        core_system = _SYSTEM_CORE + learning_block
        core = await self._call_with_retry(core_system, user, expect_keys=("protocol", "materials"))

        # --- Call 2: budget + timeline + validation ---
        tail_user = (
            f"HYPOTHESIS: {hypothesis_text}\n\n"
            f"PROTOCOL:\n{json.dumps(core.get('protocol', []), indent=2)[:6000]}\n\n"
            f"MATERIALS:\n{json.dumps(core.get('materials', []), indent=2)[:4000]}\n\n"
            "Generate the matching budget, timeline (in phases), and validation sections."
        )
        try:
            tail = await self._call_with_retry(
                _SYSTEM_TAIL,
                tail_user,
                expect_keys=("budget", "timeline", "validation"),
            )
        except Exception as e:
            # Tail is recoverable: ship the plan with empty defaults rather than fail.
            logger.warning("Planner tail call failed (%s) — using empty defaults.", e)
            tail = {"budget": {}, "timeline": [], "validation": {}}

        return {
            "protocol": core.get("protocol", []),
            "materials": core.get("materials", []),
            "budget": tail.get("budget", {}),
            "timeline": tail.get("timeline", []),
            "validation": tail.get("validation", {}),
        }

    async def _call_with_retry(self, system: str, user: str, expect_keys: tuple[str, ...]) -> dict:
        """Call the LLM, validate keys, retry once with a 'be concise' nudge if truncated."""
        raw = await self.call(system=system, user=user)
        try:
            result = self.parse_json(raw)
            assert all(k in result for k in expect_keys), f"missing keys, got: {list(result.keys())}"
            return result
        except (ValueError, AssertionError) as e:
            logger.warning("Planner call truncated/malformed (%s) — retrying with concise prompt", e)
            concise_user = (
                user
                + "\n\n⚠️ Your previous response was cut off mid-JSON. "
                "Retry: keep every description under 60 words, every catalog entry one line, "
                "no markdown, no commentary outside the JSON."
            )
            raw = await self.call(system=system, user=concise_user)
            result = self.parse_json(raw)
            assert all(k in result for k in expect_keys), f"missing keys after retry, got: {list(result.keys())}"
            return result

    @staticmethod
    def _format_feedback_examples(feedback: list[dict] | dict[str, list[dict]]) -> str:
        if isinstance(feedback, dict):
            by_section = {section: rows for section, rows in feedback.items() if rows}
        else:
            by_section: dict[str, list[dict]] = {}
            for fb in feedback[:5]:
                by_section.setdefault(fb.get("section", "general"), []).append(fb)

        blocks = []
        for section, rows in by_section.items():
            lines = [
                f"SECTION: {section.upper()}",
                "Use these memories only when writing this section unless the lesson explicitly affects another section.",
            ]
            for fb in rows:
                annotations = fb.get("annotations") or {}
                category = fb.get("category") or annotations.get("category") or "uncategorized"
                summary = fb.get("summary") or annotations.get("summary") or fb.get("correction", "")
                changes = fb.get("changed_fields") or annotations.get("changed_fields") or []
                change_lines = []
                for change in changes[:3]:
                    change_lines.append(
                        f"- {change.get('field')}: {change.get('old_value')!r} -> "
                        f"{change.get('new_value')!r}"
                    )
                lines.append(
                    f"[{category}] similarity={fb.get('similarity', 0):.2f} "
                    f"rating={fb.get('rating')}/5\n"
                    f"Prior hypothesis: {(fb.get('source_hypothesis') or '')[:220]}\n"
                    f"Lesson: {summary}\n"
                    f"Field changes:\n" + ("\n".join(change_lines) if change_lines else "- none captured")
                )
            blocks.append("\n\n".join(lines))

        return "\n\n---\n\n".join(blocks)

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
