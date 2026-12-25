"""Finds real passages for both sides to cite. No key needed."""

import asyncio
from urllib.parse import quote

import httpx

from backend.config import settings
from backend.debate.parsing import tokens
from backend.research.ranking import passages, select

HEADERS = {"User-Agent": "DebateArena/2.0 (https://github.com/pranavv-7124/DebateArena-AI)"}


async def _search(client: httpx.AsyncClient, query: str) -> list[str]:
    reply = await client.get(
        settings.wikipedia_api,
        params={"action": "query", "list": "search", "srsearch": query, "srlimit": 2, "format": "json"},
    )
    reply.raise_for_status()
    return [hit["title"] for hit in reply.json().get("query", {}).get("search", [])]


async def _article(client: httpx.AsyncClient, title: str) -> dict | None:
    reply = await client.get(
        settings.wikipedia_api,
        params={
            "action": "query", "prop": "extracts", "explaintext": 1,
            "redirects": 1, "titles": title, "format": "json",
        },
    )
    reply.raise_for_status()
    for page in reply.json().get("query", {}).get("pages", {}).values():
        if page.get("extract"):
            return {"title": page["title"], "extract": page["extract"]}
    return None


def on_subject(titles: list[str], queries: list[str]) -> list[str]:
    """Drops articles whose title has nothing to do with what was asked. Wikipedia always returns something."""
    wanted = set(tokens(" ".join(queries)))
    return [t for t in titles if wanted & set(tokens(t))] or titles


async def gather_evidence(queries: list[str], limit: int = 6) -> list[dict]:
    """Returns numbered passages: {id, title, url, text}. Empty if nothing was reachable."""
    queries = [q.strip() for q in dict.fromkeys(queries) if q.strip()][:7]
    async with httpx.AsyncClient(headers=HEADERS, timeout=12) as client:
        found = await asyncio.gather(*(_search(client, q) for q in queries), return_exceptions=True)
        titles = list(dict.fromkeys(t for hits in found if isinstance(hits, list) for t in hits))
        titles = on_subject(titles, queries)[:10]
        articles = await asyncio.gather(*(_article(client, t) for t in titles), return_exceptions=True)

    pool = []
    for article in articles:
        if not isinstance(article, dict):
            continue
        url = "https://en.wikipedia.org/wiki/" + quote(article["title"].replace(" ", "_"))
        pool += [{"title": article["title"], "url": url, "text": text} for text in passages(article["extract"], size=60)]
    chosen = select(queries, pool, limit, per_page=2, subject=queries[0] if queries else "")
    return [{"id": f"E{n}", **item} for n, item in enumerate(chosen, 1)]
