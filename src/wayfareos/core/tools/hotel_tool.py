"""Lazy Tavily SDK hotel and accommodation search tool."""

import logging
import os
from collections.abc import Mapping
from typing import Any

from tavily import TavilyClient

from wayfareos.config import configure_ssl

logger = logging.getLogger(__name__)

# ======================== Constants ========================

DEFAULT_MAX_RESULTS: int = 5
MAX_ALLOWED_RESULTS: int = 10
MAX_SNIPPET_CHARS: int = 300


# ======================== Lazy Tavily Client ========================

_tavily_client: TavilyClient | None = None
_cached_api_key: str | None = None


def get_tavily_client() -> TavilyClient | None:
    """Return a lazily initialized TavilyClient, or None if key is missing."""
    global _tavily_client, _cached_api_key

    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        return None

    if _tavily_client is None or _cached_api_key != api_key:
        configure_ssl()
        _tavily_client = TavilyClient(api_key=api_key)
        _cached_api_key = api_key

    return _tavily_client


def reset_tavily_client() -> None:
    """Clear the cached Tavily client (useful in tests)."""
    global _tavily_client, _cached_api_key
    _tavily_client = None
    _cached_api_key = None


# ======================== Formatting Helpers ========================


def truncate_snippet(
    text: str,
    max_chars: int = MAX_SNIPPET_CHARS,
) -> str:
    """Trim search snippets on a word boundary to avoid walls of text."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned

    cutoff = cleaned[:max_chars]
    if " " in cutoff:
        return cutoff.rsplit(" ", 1)[0] + "..."
    return cutoff + "..."


def _format_hotel_result(
    index: int,
    item: Mapping[str, Any],
) -> str:
    """Format a single Tavily search hit into concise Markdown."""
    title = str(item.get("title") or "Unknown").strip()
    url = str(item.get("url") or "").strip()
    snippet = truncate_snippet(str(item.get("content") or ""))

    return f"{index}. **{title}**\n   {url}\n   {snippet}"


# ======================== Public Search Function ========================


def search_hotels(
    query: str,
    max_results: int = DEFAULT_MAX_RESULTS,
) -> str:
    """Search hotel and accommodation suggestions via Tavily."""
    cleaned_query = query.strip()
    if not cleaned_query:
        return "Hotel search skipped: query cannot be empty."

    client = get_tavily_client()
    if client is None:
        return (
            "Hotel search unavailable: TAVILY_API_KEY is missing. Please add it to your .env file."
        )

    safe_max_results = max(1, min(max_results, MAX_ALLOWED_RESULTS))

    try:
        response = client.search(
            query=cleaned_query,
            max_results=safe_max_results,
        )
    except Exception as exc:
        logger.exception(
            "Tavily hotel search failed with %s",
            type(exc).__name__,
        )
        return "Hotel search failed. Please check your Tavily API key and try again."

    if not isinstance(response, Mapping):
        return "Hotel search returned an unexpected response format."

    raw_results = response.get("results") or []
    if not isinstance(raw_results, list) or not raw_results:
        return "No hotel suggestions found for your query."

    formatted = [
        _format_hotel_result(index, item)
        for index, item in enumerate(raw_results[:safe_max_results], start=1)
        if isinstance(item, Mapping)
    ]
    if not formatted:
        return "No hotel suggestions found for your query."

    return "\n\n".join(formatted)
