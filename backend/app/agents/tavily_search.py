import httpx

from app.config import settings


async def tavily_search(query: str, max_results: int = 5) -> list[dict]:
    """Returns list of {title, url, content} dicts."""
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
    seen: set[str] = set()
    unique = []
    for r in all_results:
        if r.get("url") not in seen:
            seen.add(r.get("url"))
            unique.append(r)

    return "\n\n".join(
        f"**{r.get('title', 'Untitled')}**\nURL: {r.get('url', '')}\n{r.get('content', '')[:300]}"
        for r in unique[:12]
    )
