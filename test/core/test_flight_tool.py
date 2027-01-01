"""Unit tests for AviationStack flight tool and NLP route parsing."""

from typing import Any

import pytest
import requests

from wayfareos.core.tools import flight_tool


class _FakeResponse:
    """Minimal requests.Response stub for offline tests."""

    def __init__(
        self,
        payload: Any,
        status_error: Exception | None = None,
    ) -> None:
        self._payload = payload
        self._status_error = status_error

    def raise_for_status(self) -> None:
        if self._status_error is not None:
            raise self._status_error

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_parse_route_global_keywords() -> None:
    assert flight_tool.parse_route("Give me all country flight info.") == (None, None)


def test_parse_route_direct_iata_codes() -> None:
    assert flight_tool.parse_route("Flights from DEL to NRT next week") == ("DEL", "NRT")


def test_parse_route_prefers_country_aliases_over_colliding_codes(
    clean_env: pytest.MonkeyPatch,
) -> None:
    # "USA" collides with Concord-Padgett Regional Airport in airportsdata;
    # country aliases should still win for natural-language routes.
    assert flight_tool.parse_route("Plan a 5 days trip from USA to UAE") == ("JFK", "DXB")
    assert flight_tool.parse_route("Flights from USA to DEL") == ("JFK", "DEL")


def test_parse_route_single_destination_uses_default_origin(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("DEFAULT_ORIGIN_IATA", "DEL")
    assert flight_tool.parse_route("Plan a 7 days Japan trip") == ("DEL", "NRT")


def test_parse_route_to_from_order() -> None:
    assert flight_tool.parse_route("Flights to Tokyo from Mumbai") == ("BOM", "NRT")


def test_search_flights_missing_api_key(clean_env: pytest.MonkeyPatch) -> None:
    result = flight_tool.search_flights("Flights from DEL to DXB")
    assert "AVIATIONSTACK_API_KEY is missing" in result


def test_search_flights_formats_mocked_response(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("AVIATIONSTACK_API_KEY", "dummy-secret-key")
    captured_params: dict[str, Any] = {}

    sample_payload = {
        "data": [
            {
                "airline": {"name": "Air India"},
                "flight": {"iata": "AI306"},
                "flight_status": "scheduled",
                "departure": {
                    "airport": "Indira Gandhi International",
                    "iata": "DEL",
                    "terminal": "3",
                    "gate": "12",
                    "scheduled": "2027-02-01T21:10:00+00:00",
                    "delay": 15,
                },
                "arrival": {
                    "airport": "Narita International",
                    "iata": "NRT",
                    "terminal": "1",
                    "gate": "45",
                    "scheduled": "2027-02-02T08:00:00+00:00",
                    "delay": None,
                },
            }
        ]
    }

    def fake_get(
        url: str,
        params: dict[str, Any],
        timeout: int,
    ) -> _FakeResponse:
        assert url == flight_tool.AVIATIONSTACK_BASE_URL
        assert timeout == flight_tool.REQUEST_TIMEOUT_SECONDS
        captured_params.update(params)
        return _FakeResponse(sample_payload)

    monkeypatch.setattr(flight_tool.requests, "get", fake_get)

    result = flight_tool.search_flights("Plan a trip from Delhi to Tokyo", limit=5)

    assert captured_params["dep_iata"] == "DEL"
    assert captured_params["arr_iata"] == "NRT"
    assert captured_params["limit"] == 5
    assert "Air India" in result
    assert "AI306" in result
    assert "15 minutes" in result


def test_search_flights_handles_request_error_without_leaking_key(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("AVIATIONSTACK_API_KEY", "SUPER_SECRET_KEY")

    def fake_get(
        url: str,
        params: dict[str, Any],
        timeout: int,
    ) -> _FakeResponse:
        raise requests.exceptions.ConnectionError(
            "Failed URL https://api.aviationstack.com?access_key=SUPER_SECRET_KEY"
        )

    monkeypatch.setattr(flight_tool.requests, "get", fake_get)

    result = flight_tool.search_flights("Flights from DEL to NRT")

    assert "Flight API request failed" in result
    assert "SUPER_SECRET_KEY" not in result


def test_search_flights_handles_api_error_and_empty_data(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("AVIATIONSTACK_API_KEY", "dummy-key")

    monkeypatch.setattr(
        flight_tool.requests,
        "get",
        lambda url, params, timeout: _FakeResponse(
            {"error": {"code": "invalid_access_key", "message": "Bad key"}}
        ),
    )
    error_result = flight_tool.search_flights("DEL to DXB")
    assert "invalid_access_key" in error_result

    monkeypatch.setattr(
        flight_tool.requests,
        "get",
        lambda url, params, timeout: _FakeResponse({"data": []}),
    )
    empty_result = flight_tool.search_flights("DEL to DXB")
    assert "No live flight data found" in empty_result
    assert "not ticket prices" in empty_result
