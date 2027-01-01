"""Unit tests for the custom OpenWeather FastMCP server."""

from typing import Any

import pytest
import requests

from wayfareos.mcp_servers import weather_server


class _FakeResponse:
    """Minimal requests.Response stub for offline weather tests."""

    def __init__(
        self,
        payload: Any,
        status_code: int = 200,
        status_error: Exception | None = None,
    ) -> None:
        self._payload = payload
        self.status_code = status_code
        self._status_error = status_error

    def raise_for_status(self) -> None:
        if self._status_error is not None:
            raise self._status_error

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_get_current_weather_returns_normalized_metric_dict(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "dummy-weather-key")
    ssl_called: list[bool] = []
    captured: dict[str, Any] = {}

    monkeypatch.setattr(weather_server, "configure_ssl", lambda: ssl_called.append(True) or "ca")

    def fake_get(
        url: str,
        params: dict[str, Any],
        timeout: int,
    ) -> _FakeResponse:
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return _FakeResponse(
            {
                "name": "Tokyo",
                "main": {"temp": 18.5, "feels_like": 17.9, "humidity": 55},
                "weather": [{"description": "clear sky"}],
                "wind": {"speed": 3.4},
            }
        )

    monkeypatch.setattr(weather_server.requests, "get", fake_get)

    result = weather_server.get_current_weather(" Tokyo ")

    assert ssl_called == [True]
    assert captured["url"] == weather_server.OPENWEATHER_CURRENT_URL
    assert captured["timeout"] == weather_server.REQUEST_TIMEOUT_SECONDS
    assert captured["params"]["units"] == "metric"
    assert captured["params"]["q"] == "Tokyo"
    assert result == {
        "city": "Tokyo",
        "temperature_c": 18.5,
        "feels_like_c": 17.9,
        "humidity": 55,
        "condition": "clear sky",
        "wind_speed": 3.4,
    }


def test_get_forecast_returns_first_five_entries_with_consistent_keys(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "dummy-weather-key")
    items = [
        {
            "dt_txt": f"2027-02-01 0{i}:00:00",
            "main": {"temp": 10.0 + i},
            "weather": [{"description": f"cond-{i}"}],
        }
        for i in range(8)
    ]

    monkeypatch.setattr(weather_server, "configure_ssl", lambda: "ca")
    monkeypatch.setattr(
        weather_server.requests,
        "get",
        lambda url, params, timeout: _FakeResponse({"city": {"name": "Dubai"}, "list": items}),
    )

    result = weather_server.get_forecast("Dubai")

    assert result["city"] == "Dubai"
    assert len(result["forecast"]) == 5
    assert result["forecast"][0] == {
        "datetime": "2027-02-01 00:00:00",
        "temperature_c": 10.0,
        "condition": "cond-0",
    }


def test_weather_tools_validate_city_and_api_key(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError, match="city cannot be empty"):
        weather_server.get_current_weather("   ")

    with pytest.raises(ValueError, match="city cannot be empty"):
        weather_server.get_forecast("")

    with pytest.raises(RuntimeError, match="OPENWEATHER_API_KEY is missing"):
        weather_server.get_current_weather("Delhi")


def test_request_errors_never_leak_api_key(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "SUPER_SECRET_WEATHER_KEY")
    monkeypatch.setattr(weather_server, "configure_ssl", lambda: "ca")

    def fake_get(
        url: str,
        params: dict[str, Any],
        timeout: int,
    ) -> _FakeResponse:
        raise requests.exceptions.ConnectionError(
            "Failed https://api.openweathermap.org?appid=SUPER_SECRET_WEATHER_KEY"
        )

    monkeypatch.setattr(weather_server.requests, "get", fake_get)

    with pytest.raises(RuntimeError, match="OpenWeather request failed") as exc_info:
        weather_server.get_current_weather("London")

    assert "SUPER_SECRET_WEATHER_KEY" not in str(exc_info.value)


def test_http_status_and_invalid_json_errors(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "dummy-key")
    monkeypatch.setattr(weather_server, "configure_ssl", lambda: "ca")

    failed_response = _FakeResponse({}, status_code=404)
    http_err = requests.exceptions.HTTPError("404", response=failed_response)  # type: ignore[arg-type]
    monkeypatch.setattr(
        weather_server.requests,
        "get",
        lambda url, params, timeout: _FakeResponse({}, status_code=404, status_error=http_err),
    )

    with pytest.raises(RuntimeError, match="HTTP 404"):
        weather_server.get_current_weather("NoSuchCity")

    monkeypatch.setattr(
        weather_server.requests,
        "get",
        lambda url, params, timeout: _FakeResponse(ValueError("bad json")),
    )
    with pytest.raises(RuntimeError, match="invalid JSON"):
        weather_server.get_forecast("Delhi")
