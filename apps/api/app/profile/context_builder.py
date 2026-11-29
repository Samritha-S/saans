from typing import Any

from app.air_quality.router import CurrentAirResponse, ForecastResponse
from app.profile.schemas import ProfileOut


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
    primary_loc = profile.locations[0] if profile and profile.locations else None
    city = (
        primary_loc.city
        if primary_loc and primary_loc.city
        else air.station.city or "Unknown"
    )

    has_child = bool(
        profile and any(m.age_band in ("0-5", "6-12") for m in profile.members)
    )
    has_elderly = bool(profile and any(m.age_band == "60+" for m in profile.members))

    best_window_str = (
        f"{forecast.best_window.start.strftime('%H:%M')}-{forecast.best_window.end.strftime('%H:%M')}"
        if forecast and forecast.best_window
        else None
    )
    worst_window_str = (
        f"{forecast.worst_window.start.strftime('%H:%M')}-{forecast.worst_window.end.strftime('%H:%M')}"
        if forecast and forecast.worst_window
        else None
    )

    lifestyle = profile.lifestyle if profile else None
    commute = (
        lifestyle.commute_modes[0]
        if lifestyle and lifestyle.commute_modes
        else "unknown"
    )

    return {
        "language": profile.language if profile else "en",
        "location": {
            "city": city,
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
            "best_window": best_window_str,
            "worst_window": worst_window_str,
            "stagnation": forecast.stagnation if forecast else False,
        },
        "household": {
            "sensitivity_level": profile.sensitivity_level if profile else "general",
            "has_child": has_child,
            "has_elderly": has_elderly,
        },
        "lifestyle": {
            "commute": commute,
            "cooking": lifestyle.cooking_fuel if lifestyle else "unknown",
            "purifier": lifestyle.has_purifier if lifestyle else False,
            "budget": lifestyle.budget_band if lifestyle else "low",
        },
        "constraints": ["no_medical_advice", "numbers_via_tools_only"],
    }
