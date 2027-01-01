"""Hotel specialist nodes for WayfareOS V1 (SDK) and V2+ (MCP + fallback)."""

import logging
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.mcp_client import run_async, sanitize_mcp_error, tavily_mcp_search
from wayfareos.core.state import StateNodeFn, TravelState
from wayfareos.core.tools.hotel_tool import search_hotels

logger = logging.getLogger(__name__)

HotelSearchFn = Callable[[str], str]
HotelMcpFn = Callable[[str], Any]


def _normalize_hotel_payload(payload: Any) -> str:
    """Convert raw Tavily MCP payload into clean readable text."""
    if isinstance(payload, str):
        return payload.strip()

    if isinstance(payload, dict):
        results = payload.get("results")
        if isinstance(results, list) and results:
            lines: list[str] = []
            for idx, item in enumerate(results[:5], start=1):
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "Unknown").strip()
                url = str(item.get("url") or "").strip()
                snippet = str(item.get("content") or "").strip()[:300]
                lines.append(f"{idx}. **{title}**\n   {url}\n   {snippet}")
            if lines:
                return "\n\n".join(lines)

    if isinstance(payload, list):
        return "\n".join(str(item) for item in payload[:10])

    return str(payload)


def make_hotel_agent(
    search_fn: HotelSearchFn | None = None,
) -> StateNodeFn:
    """Build the V1 hotel agent node (no LLM call, so llm_calls is unchanged)."""
    resolver = search_fn or search_hotels

    def hotel_agent(state: TravelState) -> dict[str, Any]:
        hotel_query = f"Best hotels for {state['user_query']}"
        hotel_data = resolver(hotel_query)
        return {
            "hotel_results": hotel_data,
            "messages": [AIMessage(content="Hotel information fetched.")],
        }

    return hotel_agent


def make_mcp_hotel_agent(
    mcp_search_fn: HotelMcpFn | None = None,
    fallback_search_fn: HotelSearchFn | None = None,
) -> StateNodeFn:
    """Build the V2+ hotel agent using remote Tavily MCP with safe SDK fallback."""
    mcp_resolver: HotelMcpFn = mcp_search_fn or (lambda query: run_async(tavily_mcp_search(query)))
    fallback_resolver = fallback_search_fn or search_hotels

    def mcp_hotel_agent(state: TravelState) -> dict[str, Any]:
        hotel_query = f"Best hotels for {state['user_query']}"

        try:
            raw_payload = mcp_resolver(hotel_query)
            hotel_data = _normalize_hotel_payload(raw_payload)
        except Exception as exc:
            sanitized = sanitize_mcp_error(exc)
            logger.exception("Tavily MCP failed (%s); trying SDK fallback.", sanitized)
            try:
                fallback_data = fallback_resolver(hotel_query)
                hotel_data = (
                    f"{fallback_data}\n\n"
                    "_Note: Hotel MCP was temporarily unavailable, "
                    "so direct Tavily SDK was used._"
                )
            except Exception as fallback_exc:
                fallback_err = sanitize_mcp_error(fallback_exc)
                logger.exception("Hotel SDK fallback also failed (%s).", fallback_err)
                hotel_data = (
                    "Live hotel search is temporarily unavailable. "
                    "Provide general accommodation and neighborhood guidance and mark it "
                    "clearly as non-live advice."
                )

        return {
            "hotel_results": hotel_data,
            "messages": [AIMessage(content="Hotel information processed.")],
        }

    return mcp_hotel_agent
