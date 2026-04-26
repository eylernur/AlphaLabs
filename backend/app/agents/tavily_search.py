import asyncio
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = 20.0  # per-request timeout
_GLOBAL_TIMEOUT = 50.0  # ceiling for the whole search phase


class SearchProviderError(RuntimeError):
    """Raised when the search backend is unavailable (e.g. quota exhausted, bad key).

    This is a configuration/billing problem the operator must fix — silently
    swallowing it would let the planner generate ungrounded protocols, which
    is worse than failing loudly.
    """


async def tavily_search(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",
) -> list[dict]:
    """Returns list of {title, url, content} dicts."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post("https://api.tavily.com/search", json={
            "api_key": settings.tavily_api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_answer": False,
        })
        # 401/403 = bad/expired key; 432 = quota exhausted; 429 = rate limit.
        # These are the operator's problem, not the LLM's. Surface them.
        if resp.status_code in (401, 403, 429, 432):
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise SearchProviderError(f"Tavily {resp.status_code}: {detail}")
        resp.raise_for_status()
        return resp.json().get("results", [])


async def search_and_summarize(
    queries: list[str],
    max_per_query: int = 5,
    search_depth: str = "basic",
) -> str:
    """
    Run all queries in parallel and return formatted context for the LLM.

    Per-query failures (e.g. one specific query 500's) are tolerated.
    Provider-level failures (auth/quota) are NOT tolerated — they raise loudly
    so the operator notices instead of getting silent ungrounded plans.
    """
    provider_errors: list[str] = []

    async def _safe_search(q: str) -> list[dict]:
        try:
            return await tavily_search(q, max_results=max_per_query, search_depth=search_depth)
        except SearchProviderError as e:
            # Provider-level: track separately; don't swallow.
            provider_errors.append(str(e))
            return []
        except Exception as e:
            logger.warning("Tavily search %r failed: %s", q[:60], e)
            return []

    try:
        results_per_query: list[list[dict]] = await asyncio.wait_for(
            asyncio.gather(*[_safe_search(q) for q in queries]),
            timeout=_GLOBAL_TIMEOUT,
        )
    except asyncio.TimeoutError:
        results_per_query = []

    # If EVERY query hit the same provider error, the search backend is broken.
    # Raise so the pipeline surfaces it to the user instead of producing an
    # ungrounded protocol that looks fine but cites nothing.
    if provider_errors and len(provider_errors) == len(queries):
        raise SearchProviderError(provider_errors[0])

    all_results = [r for batch in results_per_query for r in batch]

    if not all_results:
        return "No search results found."

    seen: set[str] = set()
    unique = []
    for r in all_results:
        url = r.get("url", "")
        if url not in seen:
            seen.add(url)
            unique.append(r)

    return "\n\n".join(
        f"**{r.get('title', 'Untitled')}**\n"
        f"URL: {r.get('url', '')}\n"
        f"{r.get('content', '')[:600]}"
        for r in unique[:20]
    )
