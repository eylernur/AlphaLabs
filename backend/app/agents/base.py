import ast
import asyncio
import json
import logging
import os

from app.config import settings

logger = logging.getLogger(__name__)

# Expose API keys as env vars so LiteLLM can pick them up automatically.
# LiteLLM reads GEMINI_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY etc. from env.
if settings.gemini_api_key:
    os.environ.setdefault("GEMINI_API_KEY", settings.gemini_api_key)
if settings.anthropic_api_key:
    os.environ.setdefault("ANTHROPIC_API_KEY", settings.anthropic_api_key)


def _is_gemini(model: str) -> bool:
    return model.startswith("gemini/") or "gemini" in model.lower()


def _is_anthropic(model: str) -> bool:
    return model.startswith("anthropic/") or "claude" in model.lower()


class AsyncBaseAgent:
    model: str = settings.llm_model
    max_tokens: int = 4096
    max_retries: int = 2
    # JSON mode: instruct the model to return a JSON object.
    json_mode: bool = True
    # reasoning_effort: Gemini 2.5 thinking budget ("none"/"low"/"medium"/"high").
    # Ignored for non-Gemini models.
    reasoning_effort: str | None = "none"
    # temperature: 0 = fully deterministic, 1.0 = creative. Default is moderate.
    # Set to 0 in agents that must produce consistent/reproducible outputs (planner).
    temperature: float = 0.4

    async def call(self, system: str, user: str) -> str:
        from litellm import acompletion

        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }

        if self.json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        # reasoning_effort is Gemini-specific — don't send it to Claude/OpenAI.
        if self.reasoning_effort is not None and _is_gemini(self.model):
            kwargs["reasoning_effort"] = self.reasoning_effort

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await acompletion(**kwargs)
                choice = response.choices[0]
                content = choice.message.content or ""
                finish_reason = getattr(choice, "finish_reason", None)
                if finish_reason == "length":
                    raise ValueError(
                        f"Model response truncated (finish_reason=length). "
                        f"Increase max_tokens (current: {self.max_tokens}). "
                        f"Partial: {content[:300]}"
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
        raise last_error  # type: ignore[misc]

    def parse_json(self, raw: str) -> dict | list:
        cleaned = raw.strip()

        # Strip markdown fences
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

        # 2. Extract outermost JSON object or array
        for start_ch, end_ch in [('{', '}'), ('[', ']')]:
            start = cleaned.find(start_ch)
            end = cleaned.rfind(end_ch)
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end + 1])
                except json.JSONDecodeError:
                    pass

        # 3. Python literal eval for single-quoted dicts
        try:
            result = ast.literal_eval(cleaned)
            if isinstance(result, (dict, list)):
                return result
        except (ValueError, SyntaxError):
            pass

        raise ValueError(f"Could not parse model output as JSON:\n{raw[:1000]}")
