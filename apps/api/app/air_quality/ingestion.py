import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import redis.asyncio as aioredis

from app.air_quality.adapters.base import AirQualityAdapter, ForecastAdapter
from app.air_quality.averaging import compute_rolling_naqi
from app.air_quality.naqi import compute_naqi
from app.air_quality.schemas import CanonicalReading, ForecastHour
from app.air_quality.stations import (
    SEED_STATIONS,
    StationInfo,
    resolve_nearest_station_in_memory,
)
from app.core.logging import get_logger

logger = get_logger(__name__)

STALE_THRESHOLD = timedelta(hours=3)
READING_CACHE_TTL_SECONDS = 15 * 60
FORECAST_CACHE_TTL_SECONDS = 60 * 60


@dataclass(frozen=True)
class AirReadingResult:
    """Air quality reading enriched with staleness, confidence, and station metadata."""

    reading: CanonicalReading
    station: StationInfo | None
    distance_km: float | None
    representativeness: str
    age_seconds: int
    stale: bool
    confidence: str  # "high" | "medium" | "low"
    is_modeled_fallback: bool
    provisional: bool = False
    averaging_note: str | None = None
    warning: str | None = None


async def retry_with_backoff[T](
    fn: Callable[..., Awaitable[T]],
    *args: Any,
    retries: int = 2,
    base_delay: float = 0.25,
    **kwargs: Any,
) -> T:
    """Execute async callable with exponential backoff retries."""
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return await fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries:
                await asyncio.sleep(base_delay * (2**attempt))
    assert last_exc is not None
    raise last_exc


class AirQualityService:
    """Coordinates primary/secondary/modeled/cache fallback and Redis caching."""

    def __init__(
        self,
        primary_adapter: AirQualityAdapter,
        secondary_adapter: AirQualityAdapter,
        forecast_adapter: ForecastAdapter,
        redis_client: aioredis.Redis | None = None,
        stations: list[StationInfo] | None = None,
    ) -> None:
        self.primary = primary_adapter
        self.secondary = secondary_adapter
        self.forecast_adapter = forecast_adapter
        self.redis = redis_client
        self.stations = stations if stations is not None else SEED_STATIONS
        self._memory_reading_cache: dict[str, CanonicalReading] = {}
        self._memory_reading_history: dict[str, list[CanonicalReading]] = {}
        self._memory_forecast_cache: dict[str, list[ForecastHour]] = {}

    async def get_current_air(
        self, lat: float, lon: float, cell_id: str
    ) -> AirReadingResult:
        """Resolve nearest station and return live, fallback, modeled, or cached AQI."""
        resolved = resolve_nearest_station_in_memory(lat, lon, self.stations)
        now = datetime.now(UTC)

        # If station exists and is within 15 km, try live station sources first.
        if resolved.station is not None and resolved.representativeness == "high":
            reading = await self._fetch_station_with_fallback(resolved.station)
            if reading is not None:
                await self._cache_reading(reading)
                history = self._memory_reading_history.get(
                    reading.station_id, [reading]
                )
                rolling = compute_rolling_naqi(history, now=reading.observed_at)
                averaged_reading = reading.model_copy(
                    update={
                        "pm25": rolling.averaged_pollutants.get("pm25"),
                        "pm10": rolling.averaged_pollutants.get("pm10"),
                        "no2": rolling.averaged_pollutants.get("no2"),
                        "so2": rolling.averaged_pollutants.get("so2"),
                        "co": rolling.averaged_pollutants.get("co"),
                        "o3": rolling.averaged_pollutants.get("o3"),
                        "aqi": rolling.naqi.aqi,
                        "category": rolling.naqi.category,
                        "dominant_pollutant": rolling.naqi.dominant_pollutant,
                    }
                )
                age = max(0, int((now - reading.observed_at).total_seconds()))
                stale = timedelta(seconds=age) > STALE_THRESHOLD
                confidence = (
                    "low" if stale else ("medium" if rolling.provisional else "high")
                )
                warning = "Reading is older than 3 hours (stale)." if stale else None
                return AirReadingResult(
                    reading=averaged_reading,
                    station=resolved.station,
                    distance_km=resolved.distance_km,
                    representativeness=resolved.representativeness,
                    age_seconds=age,
                    stale=stale,
                    confidence=confidence,
                    is_modeled_fallback=False,
                    provisional=rolling.provisional,
                    averaging_note=rolling.averaging_note,
                    warning=warning,
                )

        # Fallback to Open-Meteo modeled PM2.5 when station is >15 km away, missing, or down.
        modeled = await self._fetch_modeled_reading(lat, lon, cell_id)
        if modeled is not None:
            warning = (
                "Nearest monitoring station is over 15 km away or unavailable; "
                "using modeled estimate with low representativeness."
            )
            return AirReadingResult(
                reading=modeled,
                station=resolved.station,
                distance_km=resolved.distance_km,
                representativeness="low",
                age_seconds=0,
                stale=False,
                confidence="low",
                is_modeled_fallback=True,
                warning=warning,
            )

        # Final fallback: last cached station reading labeled with age.
        if resolved.station is not None:
            cached = await self._get_cached_reading(resolved.station.id)
            if cached is not None:
                age = max(0, int((now - cached.observed_at).total_seconds()))
                return AirReadingResult(
                    reading=cached,
                    station=resolved.station,
                    distance_km=resolved.distance_km,
                    representativeness=resolved.representativeness,
                    age_seconds=age,
                    stale=True,
                    confidence="low",
                    is_modeled_fallback=False,
                    warning="Live sources unavailable; showing last cached reading.",
                )

        raise RuntimeError("All air quality data sources and caches are unavailable.")

    async def get_forecast(
        self, lat: float, lon: float, cell_id: str, hours: int = 48
    ) -> list[ForecastHour]:
        """Fetch hourly forecast with Redis/memory caching."""
        cached = await self._get_cached_forecast(cell_id)
        if cached is not None:
            return cached[:hours]

        data = await retry_with_backoff(
            self.forecast_adapter.fetch_forecast, lat, lon, cell_id, hours
        )
        await self._cache_forecast(cell_id, data)
        return data[:hours]

    async def _fetch_station_with_fallback(
        self, station: StationInfo
    ) -> CanonicalReading | None:
        adapters: list[AirQualityAdapter] = (
            [self.primary, self.secondary]
            if station.source == self.primary.source_name
            else [self.secondary, self.primary]
        )
        for adapter in adapters:
            try:
                reading = await retry_with_backoff(
                    adapter.fetch_station_reading, station.id
                )
                if reading is not None:
                    return reading
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "adapter_fetch_failed",
                    adapter=adapter.source_name,
                    station_id=station.id,
                    error=str(exc),
                )
        return None

    async def _fetch_modeled_reading(
        self, lat: float, lon: float, cell_id: str
    ) -> CanonicalReading | None:
        try:
            hours = await retry_with_backoff(
                self.forecast_adapter.fetch_forecast, lat, lon, cell_id, 2
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("modeled_fallback_failed", cell_id=cell_id, error=str(exc))
            return None

        if not hours or hours[0].pm25_forecast is None:
            return None

        pm25 = hours[0].pm25_forecast
        naqi = compute_naqi({"pm25": pm25})
        return CanonicalReading(
            station_id=f"modeled:{cell_id}",
            source="open-meteo-modeled",
            observed_at=hours[0].forecast_for,
            pm25=pm25,
            aqi=naqi.aqi,
            category=naqi.category,
            dominant_pollutant=naqi.dominant_pollutant,
        )

    async def _cache_reading(self, reading: CanonicalReading) -> None:
        self._memory_reading_cache[reading.station_id] = reading
        hist = self._memory_reading_history.setdefault(reading.station_id, [])
        hist.append(reading)
        if len(hist) > 48:
            self._memory_reading_history[reading.station_id] = hist[-48:]
        if self.redis is None:
            return
        try:
            await self.redis.set(
                f"aq:{reading.station_id}",
                reading.model_dump_json(),
                ex=READING_CACHE_TTL_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_cache_write_failed", error=str(exc))

    async def _get_cached_reading(self, station_id: str) -> CanonicalReading | None:
        if self.redis is not None:
            try:
                raw = await self.redis.get(f"aq:{station_id}")
                if raw:
                    return CanonicalReading.model_validate_json(raw)
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_cache_read_failed", error=str(exc))
        return self._memory_reading_cache.get(station_id)

    async def _cache_forecast(self, cell_id: str, hours: list[ForecastHour]) -> None:
        self._memory_forecast_cache[cell_id] = hours
        if self.redis is None:
            return
        try:
            payload = json.dumps([h.model_dump(mode="json") for h in hours])
            await self.redis.set(
                f"forecast:{cell_id}",
                payload,
                ex=FORECAST_CACHE_TTL_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_forecast_write_failed", error=str(exc))

    async def _get_cached_forecast(self, cell_id: str) -> list[ForecastHour] | None:
        if self.redis is not None:
            try:
                raw = await self.redis.get(f"forecast:{cell_id}")
                if raw:
                    items = json.loads(raw)
                    return [ForecastHour.model_validate(item) for item in items]
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_forecast_read_failed", error=str(exc))
        return self._memory_forecast_cache.get(cell_id)


class IngestionWorker:
    """Background worker for 15-min readings and 1-hour forecasts."""

    def __init__(self, service: AirQualityService) -> None:
        self.service = service

    async def run_readings_once(self) -> int:
        """Ingest latest readings for all active seed stations."""
        ingested = 0
        for station in self.service.stations:
            if not station.active:
                continue
            reading = await self.service._fetch_station_with_fallback(station)
            if reading is not None:
                await self.service._cache_reading(reading)
                ingested += 1
        return ingested

    async def run_forecasts_once(self, cells: list[tuple[float, float, str]]) -> int:
        """Ingest hourly forecasts for active location cells."""
        ingested = 0
        for lat, lon, cell_id in cells:
            try:
                await self.service.get_forecast(lat, lon, cell_id, hours=48)
                ingested += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "forecast_ingest_failed", cell_id=cell_id, error=str(exc)
                )
        return ingested
