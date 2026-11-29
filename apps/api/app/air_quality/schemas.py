"""Pydantic models for normalized air quality readings and hourly forecasts."""

from datetime import datetime

from pydantic import BaseModel, Field


class CanonicalReading(BaseModel):
    """Normalized air quality reading across all data source adapters."""

    station_id: str
    source: str
    observed_at: datetime
    pm25: float | None = Field(default=None, ge=0)
    pm10: float | None = Field(default=None, ge=0)
    no2: float | None = Field(default=None, ge=0)
    so2: float | None = Field(default=None, ge=0)
    co: float | None = Field(default=None, ge=0)  # mg/m3
    o3: float | None = Field(default=None, ge=0)
    aqi: int | None = Field(default=None, ge=0, le=500)
    category: str | None = None
    dominant_pollutant: str | None = None


class ForecastHour(BaseModel):
    """Normalized hourly weather and modeled PM2.5 forecast."""

    cell_id: str
    forecast_for: datetime
    fetched_at: datetime
    temp: float | None = None
    rh: float | None = None
    wind_speed: float | None = None  # km/h
    wind_dir: float | None = None  # degrees
    blh: float | None = None  # boundary layer height in meters
    visibility: float | None = None  # meters
    pm25_forecast: float | None = Field(default=None, ge=0)
    model: str
