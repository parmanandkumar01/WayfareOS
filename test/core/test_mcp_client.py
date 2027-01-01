"""Offline unit tests for WayfareOS isolated MCP client."""

import asyncio
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core import mcp_client


class _FakeTool:
    """Minimal async MCP tool stub."""

    def __init__(self, name: str, result: Any) -> None:
        self.name = name
        self._result = result
        self.calls: list[dict[str, Any]] = []

    async def ainvoke(self, args: dict[str, Any]) -> Any:
        self.calls.append(args)
        return self._result


class _FakeMCPClient:
    """Minimal MultiServerMCPClient double."""

    def __init__(
        self,
        tools_by_server: dict[str, list[_FakeTool]],
        failing_servers: dict[str, Exception] | None = None,
    ) -> None:
        self._tools_by_server = tools_by_server
        self._failing_servers = failing_servers or {}

    async def get_tools(self, *, server_name: str | None = None) -> list[_FakeTool]:
        assert server_name is not None
        if server_name in self._failing_servers:
            raise self._failing_servers[server_name]
        return self._tools_by_server.get(server_name, [])


class _FakeLLM:
    def __init__(self, text: str) -> None:
        self._text = text

    def invoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(content=self._text)


def test_build_server_config_validates_allowlist_and_env(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match="Unknown MCP server"):
        mcp_client.build_server_config("unknown_server")

    with pytest.raises(RuntimeError, match="TAVILY_API_KEY is missing"):
        mcp_client.build_server_config("tavily")

    clean_env.setenv("AVIATION_STACK_API_KEY", "alias-key")
    monkeypatch.setattr(mcp_client.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="uvx was not found"):
        mcp_client.build_server_config("aviationstack")

    monkeypatch.setattr(mcp_client.shutil, "which", lambda _: "/usr/local/bin/uvx")
    aviation_cfg = mcp_client.build_server_config("aviationstack")
    assert aviation_cfg["transport"] == "stdio"
    assert aviation_cfg["env"]["AVIATIONSTACK_API_KEY"] == "alias-key"
    assert aviation_cfg["env"]["AVIATION_STACK_API_KEY"] == "alias-key"

    clean_env.setenv("OPENWEATHER_API_KEY", "ow-key")
    weather_cfg = mcp_client.build_server_config("weather")
    assert weather_cfg["transport"] == "stdio"
    assert weather_cfg["args"] == [str(mcp_client.WEATHER_SERVER_PATH)]


def test_mcp_tool_wrappers_invoke_isolated_servers(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("TAVILY_API_KEY", "tav-key")
    clean_env.setenv("AVIATIONSTACK_API_KEY", "av-key")
    clean_env.setenv("OPENWEATHER_API_KEY", "ow-key")
    monkeypatch.setattr(mcp_client.shutil, "which", lambda _: "/usr/local/bin/uvx")
    monkeypatch.setattr(mcp_client, "configure_ssl", lambda: "ca.pem")

    tavily_tool = _FakeTool("tavily_search", "MOCK_HOTELS")
    flight_tool = _FakeTool("list_airports", ["DEL", "NRT"])
    current_tool = _FakeTool("get_current_weather", {"city": "Tokyo", "temperature_c": 18})
    forecast_tool = _FakeTool("get_forecast", {"city": "Tokyo", "forecast": []})

    def factory(_: dict[str, Any]) -> _FakeMCPClient:
        return _FakeMCPClient(
            {
                "tavily": [tavily_tool],
                "aviationstack": [flight_tool],
                "weather": [current_tool, forecast_tool],
            }
        )

    assert mcp_client.run_async(mcp_client.tavily_mcp_search("Tokyo", client_factory=factory)) == (
        "MOCK_HOTELS"
    )
    assert mcp_client.run_async(
        mcp_client.aviation_mcp_call("list_airports", {"limit": 2}, client_factory=factory)
    ) == ["DEL", "NRT"]
    assert mcp_client.run_async(mcp_client.weather_mcp_search("Tokyo", client_factory=factory)) == {
        "city": "Tokyo",
        "temperature_c": 18,
    }
    assert mcp_client.run_async(
        mcp_client.forecast_mcp_search("Tokyo", client_factory=factory)
    ) == {"city": "Tokyo", "forecast": []}

    assert tavily_tool.calls == [{"query": "Tokyo"}]
    assert flight_tool.calls == [{"limit": 2}]
    assert current_tool.calls == [{"city": "Tokyo"}]
    assert forecast_tool.calls == [{"city": "Tokyo"}]


def test_check_mcp_servers_isolates_failure_and_redacts_secrets(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("TAVILY_API_KEY", "SECRET_TAVILY_TOKEN")
    clean_env.setenv("AVIATIONSTACK_API_KEY", "av-key")
    clean_env.setenv("OPENWEATHER_API_KEY", "ow-key")
    monkeypatch.setattr(mcp_client.shutil, "which", lambda _: "/usr/local/bin/uvx")
    monkeypatch.setattr(mcp_client, "configure_ssl", lambda: "ca.pem")

    def factory(_: dict[str, Any]) -> _FakeMCPClient:
        return _FakeMCPClient(
            tools_by_server={
                "aviationstack": [_FakeTool("list_airports", [])],
                "weather": [_FakeTool("get_current_weather", {}), _FakeTool("get_forecast", {})],
            },
            failing_servers={
                "tavily": RuntimeError(
                    "Connect failed: https://mcp.tavily.com/mcp/?tavilyApiKey=SECRET_TAVILY_TOKEN"
                )
            },
        )

    report = mcp_client.run_async(mcp_client.check_mcp_servers(client_factory=factory))

    assert report["tavily"]["ok"] is False
    assert "SECRET_TAVILY_TOKEN" not in report["tavily"]["error"]
    assert report["aviationstack"] == {"ok": True, "tools": ["list_airports"], "error": ""}
    assert report["weather"] == {
        "ok": True,
        "tools": ["get_current_weather", "get_forecast"],
        "error": "",
    }


def test_missing_tool_lists_available_tools(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "ow-key")
    monkeypatch.setattr(mcp_client, "configure_ssl", lambda: "ca.pem")

    def factory(_: dict[str, Any]) -> _FakeMCPClient:
        return _FakeMCPClient({"weather": [_FakeTool("get_current_weather", {})]})

    with pytest.raises(RuntimeError, match="Available tools: get_current_weather"):
        mcp_client.run_async(mcp_client.forecast_mcp_search("Delhi", client_factory=factory))


def test_run_async_works_inside_running_event_loop() -> None:
    async def sample() -> str:
        await asyncio.sleep(0)
        return "ok-from-coro"

    async def outer() -> str:
        return mcp_client.run_async(sample())

    assert asyncio.run(outer()) == "ok-from-coro"


def test_extract_destination_strips_and_validates() -> None:
    assert mcp_client.extract_destination("5 days in Kyoto", llm=_FakeLLM("  Kyoto \n")) == "Kyoto"

    with pytest.raises(ValueError, match="cannot be empty"):
        mcp_client.extract_destination("   ", llm=_FakeLLM("Tokyo"))

    with pytest.raises(ValueError, match="could not be extracted"):
        mcp_client.extract_destination("somewhere", llm=_FakeLLM("   "))
