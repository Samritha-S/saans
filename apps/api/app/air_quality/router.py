"""FastAPI routes for current AQI, 48-hour forecast, and offline geocoding."""

from datetime import datetime
from functools import lru_cache
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ValidationError

from app.air_quality.adapters.open_meteo import OpenMeteoAdapter
from app.air_quality.adapters.openaq import OpenAQAdapter
from app.air_quality.adapters.waqi import WaqiAdapter
from app.air_quality.geocoding import lookup_location, make_cell_id, parse_cell_id
from app.air_quality.ingestion import AirQualityService, AirReadingResult
from app.air_quality.schemas import ForecastHour
from app.core.config import get_settings
from app.core.http_client import get_shared_http_client

router = APIRouter(prefix="/v1/air", tags=["air-quality"])

STAGNATION_WIND_KMH = 5.0
STAGNATION_BLH_M = 300.0


class StationMetadata(BaseModel):
    """Station metadata in current AQI response."""

    id: str | None
    name: str | None
    city: str | None
    distance_km: float | None
    representativeness: str


class CurrentAirResponse(BaseModel):
    """Response for GET /v1/air/current."""

    cell_id: str
    aqi: int | None
    category: str | None
    dominant_pollutant: str | None
    pollutants: dict[str, float | None]
    source: str
    station: StationMetadata
    observed_at: datetime
    age_seconds: int
    stale: bool
    confidence: str
    is_modeled_fallback: bool
    provisional: bool = False
    averaging_note: str | None = None
    warning: str | None = None


class WindowSummary(BaseModel):
    """2-hour rolling forecast window."""

    start: datetime
    end: datetime
    avg_pm25: float


class ForecastResponse(BaseModel):
    """Response for GET /v1/air/forecast."""

    cell_id: str
    source: str
    is_forecast: bool = True
    hours: list[ForecastHour]
    best_window: WindowSummary | None
    worst_window: WindowSummary | None
    stagnation: bool
    stagnation_note: str | None = None


class GeocodeResponse(BaseModel):
    """Response for GET /v1/air/geocode."""

    city: str
    state: str
    pincode: str | None
    lat: float
    lon: float
    cell_id: str
    source: str


@lru_cache
def get_air_quality_service() -> AirQualityService:
    """Return singleton AirQualityService using the shared httpx.AsyncClient."""
    settings = get_settings()
    client = get_shared_http_client()
    return AirQualityService(
        primary_adapter=OpenAQAdapter(
            api_key=getattr(settings, "openaq_api_key", ""),
            client=client,
        ),
        secondary_adapter=WaqiAdapter(
            token=getattr(settings, "waqi_api_token", ""),
            client=client,
        ),
        forecast_adapter=OpenMeteoAdapter(client=client),
    )


def _resolve_coordinates(
    lat: float | None,
    lon: float | None,
    cell: str | None,
    city: str | None,
    pincode: str | None,
) -> tuple[float, float, str]:
    """Resolve query parameters into (lat, lon, cell_id) or raise HTTPException."""
    if lat is not None and lon is not None:
        return lat, lon, make_cell_id(lat, lon)
    if cell is not None:
        parsed = parse_cell_id(cell)
        if parsed is None:
            raise HTTPException(status_code=400, detail="Invalid cell format. Expected 'lat_lon'.")
        return parsed[0], parsed[1], cell
    query = pincode or city
    if query:
        geo = lookup_location(query)
        if geo is None:
            raise HTTPException(status_code=404, detail=f"Location not found: {query}")
        return geo.lat, geo.lon, geo.cell_id
    raise HTTPException(
        status_code=400,
        detail="Provide lat/lon, cell, city, or pincode.",
    )


def _pair_avg_pm25(pair: tuple[ForecastHour, ForecastHour]) -> float:
    """Return average PM2.5 for a consecutive 2-hour forecast pair."""
    assert pair[0].pm25_forecast is not None
    assert pair[1].pm25_forecast is not None
    return round((pair[0].pm25_forecast + pair[1].pm25_forecast) / 2.0, 2)


def compute_best_worst_windows(
    hours: list[ForecastHour],
) -> tuple[WindowSummary | None, WindowSummary | None]:
    """Compute best and worst 2-hour rolling mean PM2.5 windows."""
    valid_pairs = [
        (hours[i], hours[i + 1])
        for i in range(len(hours) - 1)
        if hours[i].pm25_forecast is not None and hours[i + 1].pm25_forecast is not None
    ]
    if not valid_pairs:
        return None, None

    best_pair = min(valid_pairs, key=_pair_avg_pm25)
    worst_pair = max(valid_pairs, key=_pair_avg_pm25)
    return (
        WindowSummary(
            start=best_pair[0].forecast_for,
            end=best_pair[1].forecast_for,
            avg_pm25=_pair_avg_pm25(best_pair),
        ),
        WindowSummary(
            start=worst_pair[0].forecast_for,
            end=worst_pair[1].forecast_for,
            avg_pm25=_pair_avg_pm25(worst_pair),
        ),
    )


def detect_stagnation(hours: list[ForecastHour]) -> bool:
    """Detect atmospheric stagnation (wind < 5 km/h and boundary layer height < 300 m)."""
    return any(
        h.wind_speed is not None
        and h.blh is not None
        and h.wind_speed < STAGNATION_WIND_KMH
        and h.blh < STAGNATION_BLH_M
        for h in hours
    )


def _to_current_air_response(cell_id: str, result: AirReadingResult) -> CurrentAirResponse:
    """Serialize AirReadingResult into CurrentAirResponse."""
    r = result.reading
    return CurrentAirResponse(
        cell_id=cell_id,
        aqi=r.aqi,
        category=r.category,
        dominant_pollutant=r.dominant_pollutant,
        pollutants={
            "pm25": r.pm25,
            "pm10": r.pm10,
            "no2": r.no2,
            "so2": r.so2,
            "co": r.co,
            "o3": r.o3,
        },
        source=r.source,
        station=StationMetadata(
            id=result.station.id if result.station else None,
            name=result.station.name if result.station else None,
            city=result.station.city if result.station else None,
            distance_km=result.distance_km,
            representativeness=result.representativeness,
        ),
        observed_at=r.observed_at,
        age_seconds=result.age_seconds,
        stale=result.stale,
        confidence=result.confidence,
        is_modeled_fallback=result.is_modeled_fallback,
        provisional=result.provisional,
        averaging_note=result.averaging_note,
        warning=result.warning,
    )


@router.get("/geocode", response_model=GeocodeResponse)
async def geocode(q: str = Query(..., min_length=2)) -> GeocodeResponse:
    """Resolve a city name or PIN code using the offline lookup table."""
    geo = lookup_location(q)
    if geo is None:
        raise HTTPException(status_code=404, detail=f"Location not found: {q}")
    return GeocodeResponse(
        city=geo.city,
        state=geo.state,
        pincode=geo.pincode,
        lat=geo.lat,
        lon=geo.lon,
        cell_id=geo.cell_id,
        source=geo.source,
    )


@router.get("/current", response_model=CurrentAirResponse)
async def get_current_air(
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    cell: str | None = Query(default=None),
    city: str | None = Query(default=None),
    pincode: str | None = Query(default=None),
) -> CurrentAirResponse:
    """Return current AQI, pollutants, staleness, and station metadata."""
    r_lat, r_lon, cell_id = _resolve_coordinates(lat, lon, cell, city, pincode)
    try:
        result = await service.get_current_air(r_lat, r_lon, cell_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _to_current_air_response(cell_id, result)


@router.get("/forecast", response_model=ForecastResponse)
async def get_forecast(
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    cell: str | None = Query(default=None),
    city: str | None = Query(default=None),
    pincode: str | None = Query(default=None),
    hours: int = Query(default=48, ge=1, le=72),
) -> ForecastResponse:
    """Return hourly forecast with best/worst 2-hour windows and stagnation flag."""
    r_lat, r_lon, cell_id = _resolve_coordinates(lat, lon, cell, city, pincode)
    try:
        forecast_hours = await service.get_forecast(r_lat, r_lon, cell_id, hours=hours)
    except (httpx.HTTPError, RuntimeError, TimeoutError, ValueError, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="Forecast source unavailable.") from exc

    best_win, worst_win = compute_best_worst_windows(forecast_hours)
    stagnation = detect_stagnation(forecast_hours)
    return ForecastResponse(
        cell_id=cell_id,
        source=service.forecast_adapter.source_name,
        is_forecast=True,
        hours=forecast_hours,
        best_window=best_win,
        worst_window=worst_win,
        stagnation=stagnation,
        stagnation_note=(
            "Pollution likely to build up due to low wind and low boundary layer."
            if stagnation
            else None
        ),
    )
