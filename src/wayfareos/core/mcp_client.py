"""Isolated multi-server MCP client and thread-safe async bridge."""

import asyncio
import logging
import os
import shutil
import sys
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

from wayfareos.config import configure_ssl
from wayfareos.core.llm import get_llm, invoke_text

logger = logging.getLogger(__name__)

# ======================== Constants & Allowlist ========================

KNOWN_MCP_SERVERS: tuple[str, ...] = ("tavily", "aviationstack", "weather")
WEATHER_SERVER_PATH: Path = (
    Path(__file__).resolve().parent.parent / "mcp_servers" / "weather_server.py"
)

ClientFactory = Callable[[dict[str, Any]], Any]


# ======================== Env & Error Helpers ========================


def get_aviationstack_api_key() -> str:
    """Support both AVIATIONSTACK_API_KEY and AVIATION_STACK_API_KEY."""
    return (
        os.getenv("AVIATIONSTACK_API_KEY", "").strip()
        or os.getenv("AVIATION_STACK_API_KEY", "").strip()
    )


def _require_env(name: str, value: str) -> str:
    """Return a non-empty env value or raise a readable RuntimeError."""
    if not value:
        raise RuntimeError(f"{name} is missing. Add {name}=your_key to your .env file.")
    return value


def _subprocess_env(**updates: str) -> dict[str, str]:
    """Copy current environment and inject MCP server keys."""
    env = os.environ.copy()
    for key, value in updates.items():
        if value:
            env[key] = value
    return env


def _active_secrets() -> tuple[str, ...]:
    """Collect configured secret values solely for log/error redaction."""
    candidates = (
        os.getenv("TAVILY_API_KEY", "").strip(),
        get_aviationstack_api_key(),
        os.getenv("OPENWEATHER_API_KEY", "").strip(),
        os.getenv("GROQ_API_KEY", "").strip(),
    )
    return tuple(val for val in candidates if len(val) >= 4)


def sanitize_mcp_error(exc: BaseException) -> str:
    """Format an MCP error without leaking API keys or full secret URLs."""
    message = str(exc).strip() or type(exc).__name__
    for secret in _active_secrets():
        message = message.replace(secret, "***")
    if "tavilyApiKey=" in message:
        message = message.split("tavilyApiKey=", 1)[0] + "tavilyApiKey=***"
    return f"{type(exc).__name__}: {message[:240]}"


# ======================== Async Sync Bridge ========================


def run_async[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine safely from sync code without nest_asyncio."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    # Active loop already running in this thread: execute in an isolated worker thread.
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


# ======================== Per-Server Config Builder ========================


def build_server_config(server_name: str) -> dict[str, Any]:
    """Build connection configuration for one allowlisted MCP server."""
    if server_name not in KNOWN_MCP_SERVERS:
        raise ValueError(
            f"Unknown MCP server '{server_name}'. Allowed: {', '.join(KNOWN_MCP_SERVERS)}."
        )

    if server_name == "tavily":
        tavily_key = _require_env(
            "TAVILY_API_KEY",
            os.getenv("TAVILY_API_KEY", "").strip(),
        )
        # Never log this URL because the API key is passed as a query parameter.
        return {
            "transport": "streamable_http",
            "url": f"https://mcp.tavily.com/mcp/?tavilyApiKey={tavily_key}",
        }

    if server_name == "aviationstack":
        aviation_key = _require_env(
            "AVIATIONSTACK_API_KEY",
            get_aviationstack_api_key(),
        )
        uvx_path = shutil.which("uvx")
        if not uvx_path:
            raise RuntimeError(
                "uvx was not found. Install uv and confirm `uvx --version` works in your shell."
            )
        return {
            "transport": "stdio",
            "command": uvx_path,
            "args": ["aviationstack-mcp"],
            "env": _subprocess_env(
                AVIATION_STACK_API_KEY=aviation_key,
                AVIATIONSTACK_API_KEY=aviation_key,
            ),
        }

    openweather_key = _require_env(
        "OPENWEATHER_API_KEY",
        os.getenv("OPENWEATHER_API_KEY", "").strip(),
    )
    if not WEATHER_SERVER_PATH.is_file():
        raise FileNotFoundError(f"Weather MCP server not found: {WEATHER_SERVER_PATH}")

    return {
        "transport": "stdio",
        "command": sys.executable,
        "args": [str(WEATHER_SERVER_PATH)],
        "env": _subprocess_env(OPENWEATHER_API_KEY=openweather_key),
    }


def _default_client_factory(connections: dict[str, Any]) -> MultiServerMCPClient:
    """Instantiate MultiServerMCPClient lazily for a single server connection."""
    return MultiServerMCPClient(connections)


async def _load_server_tools(
    server_name: str,
    *,
    client_factory: ClientFactory | None = None,
) -> list[Any]:
    """Load tools for exactly one MCP server so failures stay isolated."""
    config = build_server_config(server_name)
    configure_ssl()
    factory = client_factory or _default_client_factory
    client = factory({server_name: config})
    return list(await client.get_tools(server_name=server_name))


async def _get_server_tool(
    server_name: str,
    tool_name: str,
    *,
    client_factory: ClientFactory | None = None,
) -> Any:
    """Load one named tool from one isolated MCP server."""
    tools = await _load_server_tools(
        server_name,
        client_factory=client_factory,
    )
    tool = next((item for item in tools if item.name == tool_name), None)
    if tool is None:
        available = ", ".join(sorted(item.name for item in tools)) or "none"
        raise RuntimeError(
            f"MCP tool '{tool_name}' was not found on server '{server_name}'. "
            f"Available tools: {available}"
        )
    return tool


# ======================== Diagnostics ========================


async def check_mcp_servers(
    *,
    client_factory: ClientFactory | None = None,
) -> dict[str, dict[str, Any]]:
    """Probe each MCP server independently and return sanitized health info."""
    report: dict[str, dict[str, Any]] = {}
    for server_name in KNOWN_MCP_SERVERS:
        try:
            tools = await _load_server_tools(
                server_name,
                client_factory=client_factory,
            )
            report[server_name] = {
                "ok": True,
                "tools": sorted(item.name for item in tools),
                "error": "",
            }
        except Exception as exc:
            sanitized = sanitize_mcp_error(exc)
            logger.exception(
                "MCP health check failed for server '%s': %s",
                server_name,
                sanitized,
            )
            report[server_name] = {
                "ok": False,
                "tools": [],
                "error": sanitized,
            }
    return report


# ======================== Public MCP Tool Wrappers ========================


async def tavily_mcp_search(
    query: str,
    *,
    client_factory: ClientFactory | None = None,
) -> Any:
    """Run Tavily web/hotel search via remote streamable HTTP MCP."""
    search_tool = await _get_server_tool(
        "tavily",
        "tavily_search",
        client_factory=client_factory,
    )
    return await search_tool.ainvoke({"query": query})


async def aviation_mcp_call(
    tool_name: str,
    tool_args: dict[str, Any] | None = None,
    *,
    client_factory: ClientFactory | None = None,
) -> Any:
    """Call an AviationStack MCP tool via local uvx stdio server."""
    aviation_tool = await _get_server_tool(
        "aviationstack",
        tool_name,
        client_factory=client_factory,
    )
    return await aviation_tool.ainvoke(tool_args or {})


async def weather_mcp_search(
    city: str,
    *,
    client_factory: ClientFactory | None = None,
) -> Any:
    """Fetch current weather for a city via local weather FastMCP server."""
    weather_tool = await _get_server_tool(
        "weather",
        "get_current_weather",
        client_factory=client_factory,
    )
    return await weather_tool.ainvoke({"city": city})


async def forecast_mcp_search(
    city: str,
    *,
    client_factory: ClientFactory | None = None,
) -> Any:
    """Fetch short-term forecast for a city via local weather FastMCP server."""
    forecast_tool = await _get_server_tool(
        "weather",
        "get_forecast",
        client_factory=client_factory,
    )
    return await forecast_tool.ainvoke({"city": city})


# ======================== Destination Extractor ========================


def extract_destination(
    query: str,
    llm: Any | None = None,
) -> str:
    """Extract only the destination city or country from a travel query."""
    cleaned_query = query.strip()
    if not cleaned_query:
        raise ValueError("Travel query cannot be empty.")

    active_llm = llm if llm is not None else get_llm()
    destination = invoke_text(
        active_llm,
        "Extract only the destination city or country name. Return nothing else.",
        f"Travel request:\n{cleaned_query}",
    ).strip()

    if not destination:
        raise ValueError("The destination could not be extracted.")

    return destination
