from app.agents.base import AsyncBaseAgent
from app.agents.tavily_search import search_and_summarize
from app.prompts.experiment_planner import (
    DOMAIN_RULES_BLOCK,
    RECENT_FEEDBACK_BLOCK,
    SYSTEM_BASE,
    USER_TEMPLATE,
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
            examples = self._format_feedback_examples(recent_feedback)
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
            intervention=intervention,
            outcome=outcome,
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
    def _format_feedback_examples(feedback: list[dict]) -> str:
        by_section: dict[str, list[dict]] = {}
        for fb in feedback[:5]:
            by_section.setdefault(fb.get("section", "general"), []).append(fb)

        blocks = []
        for section, rows in by_section.items():
            lines = [f"SECTION: {section.upper()}"]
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
