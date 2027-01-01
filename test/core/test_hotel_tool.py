"""Unit tests for the lazy Tavily hotel search tool."""

from typing import Any

import pytest

from wayfareos.core.tools import hotel_tool


@pytest.fixture(autouse=True)
def _reset_client() -> None:
    """Keep cached Tavily client isolated across tests."""
    hotel_tool.reset_tavily_client()


class _FakeTavilyClient:
    """Minimal TavilyClient double for offline tests."""

    def __init__(
        self,
        response: Any = None,
        error: Exception | None = None,
    ) -> None:
        self._response = response
        self._error = error
        self.calls: list[tuple[str, int]] = []

    def search(
        self,
        query: str,
        max_results: int = 5,
    ) -> Any:
        self.calls.append((query, max_results))
        if self._error is not None:
            raise self._error
        return self._response


def test_truncate_snippet_keeps_short_text() -> None:
    assert hotel_tool.truncate_snippet("  Cozy hotel near station.  ") == (
        "Cozy hotel near station."
    )


def test_truncate_snippet_trims_on_word_boundary() -> None:
    text = ("hotel stay " * 40).strip()
    truncated = hotel_tool.truncate_snippet(text, max_chars=50)

    assert truncated.endswith("...")
    assert len(truncated) <= 53
    assert not truncated.endswith(" ...")


def test_truncate_snippet_handles_single_long_token() -> None:
    text = "a" * 80
    assert hotel_tool.truncate_snippet(text, max_chars=20) == ("a" * 20) + "..."


def test_search_hotels_empty_query_returns_message() -> None:
    assert "cannot be empty" in hotel_tool.search_hotels("   ")


def test_search_hotels_missing_api_key(clean_env: pytest.MonkeyPatch) -> None:
    result = hotel_tool.search_hotels("Best hotels in Tokyo")
    assert "TAVILY_API_KEY is missing" in result


def test_search_hotels_formats_mocked_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long_content = "Great Tokyo hotel near Shinjuku Station. " * 15
    fake_client = _FakeTavilyClient(
        response={
            "results": [
                {
                    "title": "Hotel Gracery Shinjuku",
                    "url": "https://example.com/gracery",
                    "content": long_content,
                },
                {
                    "title": "Park Hotel Tokyo",
                    "url": "https://example.com/park",
                    "content": "Quiet stay near Shiodome.",
                },
            ]
        }
    )
    monkeypatch.setattr(hotel_tool, "get_tavily_client", lambda: fake_client)

    result = hotel_tool.search_hotels("Best hotels in Tokyo", max_results=2)

    assert fake_client.calls == [("Best hotels in Tokyo", 2)]
    assert "1. **Hotel Gracery Shinjuku**" in result
    assert "https://example.com/gracery" in result
    assert "2. **Park Hotel Tokyo**" in result
    assert "..." in result


def test_search_hotels_clamps_max_results_and_handles_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = _FakeTavilyClient(response={"results": []})
    monkeypatch.setattr(hotel_tool, "get_tavily_client", lambda: fake_client)

    result = hotel_tool.search_hotels("Best hotels in Goa", max_results=50)

    assert fake_client.calls == [("Best hotels in Goa", hotel_tool.MAX_ALLOWED_RESULTS)]
    assert "No hotel suggestions found" in result


def test_search_hotels_handles_client_error_without_leaking_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = _FakeTavilyClient(
        error=RuntimeError("Tavily request failed with key=SUPER_SECRET_TAVILY")
    )
    monkeypatch.setattr(hotel_tool, "get_tavily_client", lambda: fake_client)

    result = hotel_tool.search_hotels("Best hotels in Dubai")

    assert "Hotel search failed" in result
    assert "SUPER_SECRET_TAVILY" not in result


def test_get_tavily_client_reuses_and_refreshes_on_key_change(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[str] = []

    class _StubSDK:
        def __init__(self, api_key: str) -> None:
            created.append(api_key)

    monkeypatch.setattr(hotel_tool, "TavilyClient", _StubSDK)
    monkeypatch.setattr(hotel_tool, "configure_ssl", lambda: "dummy-ca.pem")

    assert hotel_tool.get_tavily_client() is None

    clean_env.setenv("TAVILY_API_KEY", "key-one")
    first = hotel_tool.get_tavily_client()
    second = hotel_tool.get_tavily_client()
    assert first is second
    assert created == ["key-one"]

    clean_env.setenv("TAVILY_API_KEY", "key-two")
    third = hotel_tool.get_tavily_client()
    assert third is not first
    assert created == ["key-one", "key-two"]
