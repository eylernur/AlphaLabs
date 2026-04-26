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
            except Exception:
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise

    def parse_json(self, raw: str) -> dict | list:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = "\n".join(cleaned.split("\n")[1:-1])
        return json.loads(cleaned)
