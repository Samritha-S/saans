"""Privacy-minimized context builder for external LLM prompt payloads."""

from typing import Any

from app.air_quality.router import CurrentAirResponse, ForecastResponse, WindowSummary
from app.profile.schemas import ProfileOut


def _format_window(window: WindowSummary | None) -> str | None:
    """Format a 2-hour WindowSummary as 'HH:MM-HH:MM' or None."""
    if window is None:
        return None
    return f"{window.start.strftime('%H:%M')}-{window.end.strftime('%H:%M')}"


def _resolve_city_name(profile: ProfileOut | None, air: CurrentAirResponse) -> str:
    """Resolve primary city name from profile locations or station metadata."""
    primary_loc = profile.locations[0] if profile and profile.locations else None
    if primary_loc and primary_loc.city:
        return primary_loc.city
    return air.station.city or "Unknown"


def _build_household_context(profile: ProfileOut | None) -> dict[str, Any]:
    """Build aggregated household sensitivity and age-band flags (no individual PII)."""
    has_child = bool(profile and any(m.age_band in ("0-5", "6-12") for m in profile.members))
    has_elderly = bool(profile and any(m.age_band == "60+" for m in profile.members))
    return {
        "sensitivity_level": profile.sensitivity_level if profile else "general",
        "has_child": has_child,
        "has_elderly": has_elderly,
    }


def _build_lifestyle_context(profile: ProfileOut | None) -> dict[str, Any]:
    """Build lifestyle summary dictionary from profile."""
    lifestyle = profile.lifestyle if profile else None
    commute = lifestyle.commute_modes[0] if lifestyle and lifestyle.commute_modes else "unknown"
    return {
        "commute": commute,
        "cooking": lifestyle.cooking_fuel if lifestyle else "unknown",
        "purifier": lifestyle.has_purifier if lifestyle else False,
        "budget": lifestyle.budget_band if lifestyle else "low",
    }


def build_llm_context(
    *,
    profile: ProfileOut | None,
    air: CurrentAirResponse,
    forecast: ForecastResponse | None = None,
) -> dict[str, Any]:
    """Build the privacy-minimized context object for external LLM calls (Design §3.5).

    Strictly excludes names, contact details, exact coordinates, user IDs,
    individual member medical flags, and free-text health history.
    """
    return {
        "language": profile.language if profile else "en",
        "location": {
            "city": _resolve_city_name(profile, air),
            "cell": air.cell_id,
            "station_distance_km": air.station.distance_km,
        },
        "air": {
            "aqi": air.aqi,
            "category": air.category,
            "dominant": air.dominant_pollutant,
            "observed_at": air.observed_at.isoformat(),
            "stale": air.stale,
        },
        "forecast_summary": {
            "best_window": _format_window(forecast.best_window if forecast else None),
            "worst_window": _format_window(forecast.worst_window if forecast else None),
            "stagnation": forecast.stagnation if forecast else False,
        },
        "household": _build_household_context(profile),
        "lifestyle": _build_lifestyle_context(profile),
        "constraints": ["no_medical_advice", "numbers_via_tools_only"],
    }
