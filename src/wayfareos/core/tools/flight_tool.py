"""AviationStack live flight search with NLP route-to-IATA parsing."""

import logging
import os
import re
from collections.abc import Mapping
from typing import Any

import airportsdata
import pycountry
import requests

from wayfareos.config import configure_ssl, get_default_origin_iata

logger = logging.getLogger(__name__)

# ======================== Constants & Airport Mappings ========================

AVIATIONSTACK_BASE_URL: str = "https://api.aviationstack.com/v1/flights"
REQUEST_TIMEOUT_SECONDS: int = 20

STOP_WORDS: frozenset[str] = frozenset(
    {
        "flight",
        "flights",
        "ticket",
        "tickets",
        "trip",
        "travel",
        "plan",
        "complete",
        "days",
        "day",
        "including",
        "hotel",
        "hotels",
        "sightseeing",
        "under",
        "budget",
        "info",
        "information",
    }
)

GLOBAL_KEYWORDS: tuple[str, ...] = (
    "all country",
    "all countries",
    "global flight",
    "global flights",
    "all flight",
    "all flights",
    "worldwide flight",
    "worldwide flights",
)

COUNTRY_ALIASES: dict[str, str] = {
    "usa": "US",
    "u.s.a": "US",
    "u.s.": "US",
    "america": "US",
    "united states": "US",
    "uk": "GB",
    "u.k.": "GB",
    "britain": "GB",
    "england": "GB",
    "uae": "AE",
    "dubai": "AE",
    "south korea": "KR",
    "korea": "KR",
    "russia": "RU",
    "vietnam": "VN",
    "bangladesh": "BD",
    "india": "IN",
    "japan": "JP",
    "china": "CN",
    "singapore": "SG",
    "malaysia": "MY",
    "thailand": "TH",
    "indonesia": "ID",
    "nepal": "NP",
    "qatar": "QA",
    "saudi arabia": "SA",
    "turkey": "TR",
    "canada": "CA",
    "australia": "AU",
    "germany": "DE",
    "france": "FR",
    "italy": "IT",
    "spain": "ES",
}

COUNTRY_MAIN_AIRPORT: dict[str, str] = {
    "BD": "DAC",
    "IN": "DEL",
    "JP": "NRT",
    "US": "JFK",
    "GB": "LHR",
    "AE": "DXB",
    "SG": "SIN",
    "MY": "KUL",
    "TH": "BKK",
    "ID": "CGK",
    "CN": "PEK",
    "KR": "ICN",
    "NP": "KTM",
    "QA": "DOH",
    "SA": "JED",
    "TR": "IST",
    "CA": "YYZ",
    "AU": "SYD",
    "DE": "FRA",
    "FR": "CDG",
    "IT": "FCO",
    "ES": "MAD",
}

CITY_MAIN_AIRPORT: dict[str, str] = {
    "dhaka": "DAC",
    "delhi": "DEL",
    "new delhi": "DEL",
    "mumbai": "BOM",
    "kolkata": "CCU",
    "chennai": "MAA",
    "bangalore": "BLR",
    "bengaluru": "BLR",
    "tokyo": "NRT",
    "osaka": "KIX",
    "kyoto": "KIX",
    "new york": "JFK",
    "london": "LHR",
    "dubai": "DXB",
    "singapore": "SIN",
    "kuala lumpur": "KUL",
    "bangkok": "BKK",
    "doha": "DOH",
    "istanbul": "IST",
    "toronto": "YYZ",
    "sydney": "SYD",
    "paris": "CDG",
    "rome": "FCO",
    "madrid": "MAD",
    "frankfurt": "FRA",
}


# ======================== Lazy Airport Database ========================

_airports_cache: Mapping[str, Mapping[str, Any]] | None = None


def get_airports() -> Mapping[str, Mapping[str, Any]]:
    """Load IATA airport metadata lazily on first use."""
    global _airports_cache

    if _airports_cache is None:
        _airports_cache = airportsdata.load("IATA")

    return _airports_cache


# ======================== Text & Location Helpers ========================


def clean_text(text: str) -> str:
    """Normalize text and remove common travel filler words."""
    normalized = text.lower().strip()
    normalized = re.sub(r"[^a-z0-9\s]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    words = [word for word in normalized.split() if word not in STOP_WORDS]
    return " ".join(words).strip()


def country_name_to_code(text: str) -> str | None:
    """Map a country name or alias inside text to an ISO alpha-2 code."""
    cleaned = clean_text(text)
    if not cleaned:
        return None

    if cleaned in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[cleaned]

    try:
        country = pycountry.countries.lookup(cleaned)
        alpha_2 = getattr(country, "alpha_2", None)
        if isinstance(alpha_2, str):
            return alpha_2
    except LookupError:
        pass

    for country in pycountry.countries:
        country_name = str(getattr(country, "name", "")).lower()
        alpha_2 = getattr(country, "alpha_2", None)
        if country_name and country_name in cleaned and isinstance(alpha_2, str):
            return alpha_2

    for alias, code in COUNTRY_ALIASES.items():
        if alias in cleaned:
            return code

    return None


def _airport_country_matches(
    airport: Mapping[str, Any],
    country_code: str,
) -> bool:
    """Return True when an airport record belongs to country_code."""
    airport_country = str(airport.get("country", "")).upper().strip()
    if airport_country == country_code:
        return True

    country = pycountry.countries.get(alpha_2=country_code)
    country_name = str(getattr(country, "name", "")).lower()
    return bool(country_name and airport_country.lower() == country_name)


def get_best_airport_for_country(country_code: str) -> str | None:
    """Return preferred main IATA airport for an ISO alpha-2 country code."""
    airports = get_airports()
    preferred = COUNTRY_MAIN_AIRPORT.get(country_code)
    if preferred and preferred in airports:
        return preferred

    candidates: list[tuple[int, str]] = []
    for iata, airport in airports.items():
        if not iata or not _airport_country_matches(airport, country_code):
            continue

        name = str(airport.get("name", "")).lower()
        city = str(airport.get("city", "")).lower()
        score = 0
        if "international" in name:
            score += 50
        if "intl" in name:
            score += 40
        if "capital" in name:
            score += 20
        if city:
            score += 5
        candidates.append((score, iata))

    if not candidates:
        return None

    candidates.sort(reverse=True)
    return candidates[0][1]


def resolve_location_to_iata(location: str) -> str | None:
    """Convert a country, city, airport name, or IATA code into an IATA code."""
    if not location:
        return None

    airports = get_airports()
    raw = location.strip()
    upper_raw = raw.upper()
    cleaned = clean_text(raw)

    # Prefer country aliases over colliding 3-letter regional airport codes (e.g. "USA").
    if cleaned in COUNTRY_ALIASES:
        alias_airport = get_best_airport_for_country(COUNTRY_ALIASES[cleaned])
        if alias_airport:
            return alias_airport

    if re.fullmatch(r"[A-Za-z]{3}", raw) and upper_raw in airports:
        return upper_raw

    if not cleaned:
        return None

    if cleaned in CITY_MAIN_AIRPORT:
        return CITY_MAIN_AIRPORT[cleaned]

    country_code = country_name_to_code(cleaned)
    if country_code:
        country_airport = get_best_airport_for_country(country_code)
        if country_airport:
            return country_airport

    city_matches: list[tuple[int, str]] = []
    for iata, airport in airports.items():
        city = str(airport.get("city", "")).lower().strip()
        name = str(airport.get("name", "")).lower().strip()
        score = 0

        if city == cleaned:
            score += 100
        elif cleaned in city:
            score += 70

        if cleaned in name:
            score += 50
        if "international" in name:
            score += 10

        if score > 0:
            city_matches.append((score, iata))

    if city_matches:
        city_matches.sort(reverse=True)
        return city_matches[0][1]

    return None


def find_location_mentions(query: str) -> list[str]:
    """Find ordered unique city/country mentions inside a user query."""
    q_lower = query.lower()
    mentions: list[str] = []

    for alias in COUNTRY_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", q_lower):
            mentions.append(alias)

    for country in pycountry.countries:
        name = str(getattr(country, "name", "")).lower()
        if len(name) >= 4 and re.search(rf"\b{re.escape(name)}\b", q_lower):
            mentions.append(name)

    for city in CITY_MAIN_AIRPORT:
        if re.search(rf"\b{re.escape(city)}\b", q_lower):
            mentions.append(city)

    return list(dict.fromkeys(mentions))


def parse_route(
    query: str,
    default_origin: str | None = None,
) -> tuple[str | None, str | None]:
    """Parse (dep_iata, arr_iata) from a natural-language flight query."""
    q = query.strip()
    q_lower = q.lower()
    origin_fallback = default_origin or get_default_origin_iata()

    if any(keyword in q_lower for keyword in GLOBAL_KEYWORDS):
        return None, None

    # Only accept 3-letter tokens that exist in the IATA airport database
    # and do not collide with country aliases (e.g. "USA" -> Concord Regional Airport).
    airports = get_airports()
    alias_codes = {alias.upper() for alias in COUNTRY_ALIASES if len(alias) == 3}
    valid_codes = [
        code
        for code in re.findall(r"\b[A-Z]{3}\b", q)
        if code in airports and code not in alias_codes
    ]
    if len(valid_codes) >= 2:
        return valid_codes[0], valid_codes[1]

    from_to_match = re.search(
        r"\bfrom\s+(.+?)\s+\bto\s+(.+?)(?:\s+(?:on|for|under|including|with|in|at)\b|[.!?]|$)",
        q_lower,
    )
    if from_to_match:
        return (
            resolve_location_to_iata(from_to_match.group(1)),
            resolve_location_to_iata(from_to_match.group(2)),
        )

    to_from_match = re.search(
        r"\bto\s+(.+?)\s+\bfrom\s+(.+?)(?:\s+(?:on|for|under|including|with|in|at)\b|[.!?]|$)",
        q_lower,
    )
    if to_from_match:
        return (
            resolve_location_to_iata(to_from_match.group(2)),
            resolve_location_to_iata(to_from_match.group(1)),
        )

    from_only_match = re.search(r"\bfrom\s+(.+?)(?:[.!?]|$)", q_lower)
    if from_only_match:
        return resolve_location_to_iata(from_only_match.group(1)), None

    to_only_match = re.search(r"\bto\s+(.+?)(?:[.!?]|$)", q_lower)
    if to_only_match:
        return None, resolve_location_to_iata(to_only_match.group(1))

    mentions = find_location_mentions(q)
    if len(mentions) >= 2:
        return (
            resolve_location_to_iata(mentions[0]),
            resolve_location_to_iata(mentions[1]),
        )

    if len(mentions) == 1:
        return origin_fallback, resolve_location_to_iata(mentions[0])

    return None, None


# ======================== Formatting & Live API Search ========================


def _format_delay(delay: Any) -> str:
    """Format AviationStack delay minutes cleanly."""
    return f"{delay} minutes" if delay is not None else "N/A"


def format_flight(flight: Mapping[str, Any]) -> str:
    """Format a single AviationStack flight payload into readable text."""
    airline = (flight.get("airline") or {}).get("name") or "Unknown airline"
    flight_number = (flight.get("flight") or {}).get("iata") or "Unknown flight number"
    status = flight.get("flight_status") or "Unknown"

    dep = flight.get("departure") or {}
    arr = flight.get("arrival") or {}

    return (
        f"Airline: {airline}\n"
        f"Flight: {flight_number}\n"
        f"Status: {status}\n\n"
        "Departure:\n"
        f"- Airport: {dep.get('airport') or 'Unknown departure airport'}\n"
        f"- IATA: {dep.get('iata') or 'Unknown'}\n"
        f"- Terminal: {dep.get('terminal') or 'N/A'}\n"
        f"- Gate: {dep.get('gate') or 'N/A'}\n"
        f"- Scheduled: {dep.get('scheduled') or 'Unknown'}\n"
        f"- Delay: {_format_delay(dep.get('delay'))}\n\n"
        "Arrival:\n"
        f"- Airport: {arr.get('airport') or 'Unknown arrival airport'}\n"
        f"- IATA: {arr.get('iata') or 'Unknown'}\n"
        f"- Terminal: {arr.get('terminal') or 'N/A'}\n"
        f"- Gate: {arr.get('gate') or 'N/A'}\n"
        f"- Scheduled: {arr.get('scheduled') or 'Unknown'}\n"
        f"- Delay: {_format_delay(arr.get('delay'))}"
    )


def _route_label(
    dep_iata: str | None,
    arr_iata: str | None,
) -> str:
    """Return a concise human-readable label for a parsed route."""
    if dep_iata and arr_iata:
        return f"from {dep_iata} to {arr_iata}"
    if dep_iata:
        return f"from {dep_iata}"
    if arr_iata:
        return f"to {arr_iata}"
    return "globally"


def search_flights(
    query: str,
    limit: int = 10,
) -> str:
    """Search live flights from AviationStack using a natural-language query."""
    api_key = os.getenv("AVIATIONSTACK_API_KEY", "").strip()
    if not api_key:
        return (
            "Flight API unavailable: AVIATIONSTACK_API_KEY is missing. "
            "Please add it to your .env file."
        )

    dep_iata, arr_iata = parse_route(query)
    safe_limit = max(1, min(limit, 100))

    params: dict[str, str | int] = {
        "access_key": api_key,
        "limit": safe_limit,
    }
    if dep_iata:
        params["dep_iata"] = dep_iata
    if arr_iata:
        params["arr_iata"] = arr_iata

    configure_ssl()

    try:
        response = requests.get(
            AVIATIONSTACK_BASE_URL,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as exc:
        # Log only exception type to avoid leaking access_key in request URLs.
        logger.warning(
            "AviationStack request failed with %s",
            type(exc).__name__,
        )
        return (
            "Flight API request failed. Please check your network connection "
            "and AviationStack plan limits, then try again."
        )
    except ValueError:
        logger.warning("AviationStack returned invalid JSON.")
        return "Flight API returned invalid JSON. Please try again later."

    if not isinstance(data, dict):
        return "Flight API returned an unexpected response format."

    if "error" in data and isinstance(data["error"], dict):
        error = data["error"]
        code = error.get("code", "unknown")
        message = error.get("message", "Unknown API error")
        return f"Flight API error:\nCode: {code}\nMessage: {message}"

    flights = data.get("data") or []
    route_text = _route_label(dep_iata, arr_iata)

    if not flights:
        return (
            f"No live flight data found {route_text}.\n\n"
            "Note: AviationStack provides live/status flight data, not ticket prices."
        )

    header = "Global live flights" if not (dep_iata or arr_iata) else f"Live flights {route_text}"
    formatted = [format_flight(flight) for flight in flights[:safe_limit]]
    return f"{header}\n\n" + "\n\n---\n\n".join(formatted)
