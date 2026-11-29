"""Base protocol interfaces for air quality and weather forecast adapters."""

from typing import Protocol

from app.air_quality.schemas import CanonicalReading, ForecastHour


class AirQualityAdapter(Protocol):
    """Interface for live station air quality data adapters."""

    source_name: str

    async def fetch_station_reading(self, station_id: str) -> CanonicalReading | None:
        """Fetch latest reading for a station and normalize to CanonicalReading."""
        ...


class ForecastAdapter(Protocol):
    """Interface for hourly weather and modeled air quality forecast adapters."""

    source_name: str

    async def fetch_forecast(
        self, lat: float, lon: float, cell_id: str, hours: int = 48
    ) -> list[ForecastHour]:
        """Fetch hourly forecast for a coarse cell."""
        ...
