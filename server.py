"""Background MCP gateway exposing all trip-planner tools on one URL.

Voyager remains the terminal application. This server runs quietly in the
background and exposes the tools at http://localhost:3000/mcp.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

from authlib.deprecate import AuthlibDeprecationWarning

warnings.simplefilter("ignore", AuthlibDeprecationWarning)

import httpx
from fastmcp import FastMCP


BASE_DIR = Path(__file__).parent
DESTINATIONS = json.loads(
    (BASE_DIR / "destinations.json").read_text(encoding="utf-8")
)

mcp = FastMCP(
    name="AI Trip Planner Tools",
    instructions="Tool gateway for the terminal-based Voyager trip-planning agent.",
)


def _find_destination(name: str) -> dict[str, Any] | None:
    wanted = name.strip().casefold()
    return next(
        (place for place in DESTINATIONS if place["name"].casefold() == wanted),
        None,
    )


def search_destinations(
    interest: str = "any", max_daily_budget_inr: int = 10000
) -> list[dict[str, Any]]:
    """Search the local destination database by interest and maximum daily budget."""
    interest_key = interest.strip().casefold()
    matches = []
    for place in DESTINATIONS:
        has_interest = interest_key in {"", "any"} or any(
            interest_key in tag.casefold() for tag in place["interests"]
        )
        if has_interest and place["daily_budget_inr"] <= max_daily_budget_inr:
            matches.append(place)
    return matches


def get_weather(destination: str) -> dict[str, Any]:
    """Get current live weather for an Indian destination using Open-Meteo."""
    with httpx.Client(timeout=15) as client:
        geo_response = client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={
                "name": destination,
                "count": 1,
                "language": "en",
                "format": "json",
                "countryCode": "IN",
            },
        )
        geo_response.raise_for_status()
        locations = geo_response.json().get("results", [])
        if not locations:
            return {"error": f"No location found for {destination}."}

        location = locations[0]
        weather_response = client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
        )
        weather_response.raise_for_status()
        current = weather_response.json()["current"]
        return {
            "destination": location["name"],
            "country": location.get("country"),
            "temperature_c": current["temperature_2m"],
            "feels_like_c": current["apparent_temperature"],
            "precipitation_mm": current["precipitation"],
            "wind_speed_kmh": current["wind_speed_10m"],
            "observed_at": current["time"],
            "source": "Open-Meteo",
        }


def find_attractions(destination: str, limit: int = 5) -> dict[str, Any]:
    """Search Wikipedia for notable attractions and travel-related places."""
    limit = max(1, min(limit, 10))
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"tourist attractions in {destination}",
        "gsrlimit": limit,
        "prop": "extracts|info",
        "exintro": 1,
        "explaintext": 1,
        "exsentences": 2,
        "inprop": "url",
        "format": "json",
        "origin": "*",
    }
    headers = {"User-Agent": "StudentTripPlannerMCP/1.0"}
    with httpx.Client(timeout=15, headers=headers) as client:
        response = client.get("https://en.wikipedia.org/w/api.php", params=params)
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {}).values()

    return {
        "destination": destination,
        "attractions": [
            {
                "name": page["title"],
                "summary": page.get("extract", "No summary available."),
                "url": page.get("fullurl"),
            }
            for page in pages
        ],
        "source": "Wikipedia",
    }


def estimate_trip_budget(
    destination: str,
    days: int,
    travellers: int = 1,
    transport_budget_inr: int = 0,
) -> dict[str, Any]:
    """Estimate accommodation, food, travel, activities, and total cost in INR."""
    if days < 1 or travellers < 1:
        return {"error": "Days and travellers must both be at least 1."}

    place = _find_destination(destination)
    daily_per_person = place["daily_budget_inr"] if place else 3500
    accommodation = round(daily_per_person * 0.40 * days * travellers)
    food = round(daily_per_person * 0.25 * days * travellers)
    local_transport = round(daily_per_person * 0.15 * days * travellers)
    activities = round(daily_per_person * 0.20 * days * travellers)
    subtotal = accommodation + food + local_transport + activities + transport_budget_inr
    contingency = round(subtotal * 0.10)
    return {
        "destination": destination,
        "days": days,
        "travellers": travellers,
        "currency": "INR",
        "accommodation": accommodation,
        "food": food,
        "local_transport": local_transport,
        "activities": activities,
        "intercity_transport": transport_budget_inr,
        "contingency_10_percent": contingency,
        "estimated_total": subtotal + contingency,
        "note": "This is a demonstration estimate, not a live booking quote.",
    }


# The same plain Python functions are used by both the LangChain agent and MCP.
mcp.tool(search_destinations)
mcp.tool(get_weather)
mcp.tool(find_attractions)
mcp.tool(estimate_trip_budget)


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=3000, show_banner=False)
