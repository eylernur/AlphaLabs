import json

from app.agents.base import AsyncBaseAgent

SYSTEM = """You are a scientific memory critic.

You receive:
1. a generated experiment plan as JSON,
2. relevant scientist feedback memories retrieved from prior similar experiments,
3. synthesized domain rules.

Your job is to check whether the plan repeats mistakes from those memories.

If a memory says a prior value was wrong and gives a replacement, update the matching plan section so the old mistake is not repeated. Examples:
- If memory says duration changed from "2 hours" to "4 hours", replace matching "2 hours" with "4 hours".
- If memory says a reagent or control was missing, add it in the relevant section.
- If memory is not applicable to this plan, leave the plan unchanged.

Rules:
- Preserve the exact plan JSON schema.
- Make minimal edits only.
- Do not invent broad changes.
- Return ONLY valid JSON in this shape:
{
  "plan": {
    "protocol": [],
    "materials": [],
    "budget": {},
    "timeline": [],
    "validation": {}
  },
  "applied_fixes": [
    {
      "section": "protocol",
      "memory_summary": "what prior correction was applied",
      "change": "what changed in this plan"
    }
  ]
}
"""


class MemoryCriticAgent(AsyncBaseAgent):
    max_tokens = 32768
    json_mode = True
    reasoning_effort: str | None = "low"

    async def run(
        self,
        plan: dict,
        section_memories: dict[str, list[dict]],
        domain_rules: list[str],
    ) -> dict:
        if not domain_rules and not any(section_memories.values()):
            return {"plan": plan, "applied_fixes": []}

        user = f"""Generated plan:
{json.dumps(plan, indent=2)}

Synthesized domain rules:
{json.dumps(domain_rules, indent=2)}

Retrieved section-specific scientist memories:
{json.dumps(section_memories, indent=2)}

Check the plan against the memories/rules. Patch repeated mistakes before the scientist sees the plan."""

        raw = await self.call(system=SYSTEM, user=user)
        result = self.parse_json(raw)
        if not isinstance(result, dict) or "plan" not in result:
            return {"plan": plan, "applied_fixes": []}

        fixed_plan = result.get("plan") or plan
        applied_fixes = result.get("applied_fixes") or []
        return {"plan": fixed_plan, "applied_fixes": applied_fixes}
