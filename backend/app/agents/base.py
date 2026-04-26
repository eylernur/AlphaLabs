import ast
import asyncio
import json

from openai import AsyncOpenAI

from app.config import settings

client = AsyncOpenAI(
    api_key=settings.gemini_api_key,
    base_url=settings.llm_base_url,
)


class AsyncBaseAgent:
    model: str = "gemini-2.5-flash"
    max_tokens: int = 4096
    max_retries: int = 2
    # JSON mode is on by default — every agent in this app returns JSON.
    json_mode: bool = True
    # Disable Gemini 2.5 Flash thinking by default — thinking tokens silently
    # eat into max_tokens on the OpenAI-compatible endpoint and cause
    # mid-response truncation. Override per-agent if reasoning is desired.
    reasoning_effort: str | None = "none"

    async def call(self, system: str, user: str) -> str:
        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if self.json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self.reasoning_effort is not None:
            # Gemini's OpenAI-compat endpoint accepts the standard OpenAI
            # `reasoning_effort` parameter ("none" | "low" | "medium" | "high").
            kwargs["reasoning_effort"] = self.reasoning_effort

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await client.chat.completions.create(**kwargs)
                choice = response.choices[0]
                content = choice.message.content or ""
                finish_reason = getattr(choice, "finish_reason", None)
                if finish_reason == "length":
                    raise ValueError(
                        f"Model response truncated (finish_reason=length). "
                        f"Increase max_tokens (current: {self.max_tokens}). "
                        f"Partial content: {content[:300]}"
                    )
                if not content.strip():
                    raise ValueError(
                        f"Model returned empty content (finish_reason={finish_reason})."
                    )
                return content
            except Exception as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise
        # Unreachable, but satisfies type checker
        raise last_error  # type: ignore[misc]

    def parse_json(self, raw: str) -> dict | list:
        cleaned = raw.strip()

        # Strip markdown fences (```json ... ``` or ``` ... ```) — defense in depth
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()

        # 1. Standard JSON parse
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        # 2. Extract the outermost JSON object or array (handles leading/trailing prose)
        for start_ch, end_ch in [('{', '}'), ('[', ']')]:
            start = cleaned.find(start_ch)
            end = cleaned.rfind(end_ch)
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end + 1])
                except json.JSONDecodeError:
                    pass

        # 3. Python literal eval — handles single-quoted dicts the model sometimes emits
        try:
            result = ast.literal_eval(cleaned)
            if isinstance(result, (dict, list)):
                return result
        except (ValueError, SyntaxError):
            pass

        raise ValueError(f"Could not parse model output as JSON:\n{raw[:1000]}")
