from datetime import UTC, datetime
from typing import Any

import httpx

from app.air_quality.schemas import ForecastHour


class OpenMeteoAdapter:
    """Weather + modeled PM2.5 forecast adapter (Open-Meteo)."""

    source_name = "open-meteo"

    def __init__(
        self,
        weather_url: str = "https://api.open-meteo.com/v1/forecast",
        air_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.weather_url = weather_url.rstrip("/")
        self.air_url = air_url.rstrip("/")
        self._client = client

    async def fetch_forecast(
        self, lat: float, lon: float, cell_id: str, hours: int = 48
    ) -> list[ForecastHour]:
        """Fetch hourly weather, boundary layer height, and modeled PM2.5."""
        weather_params: dict[str, str | int | float] = {
            "latitude": lat,
            "longitude": lon,
            "hourly": (
                "temperature_2m,relative_humidity_2m,wind_speed_10m,"
                "wind_direction_10m,boundary_layer_height,visibility"
            ),
            "forecast_hours": hours,
            "timezone": "UTC",
        }
        air_params: dict[str, str | int | float] = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "pm2_5",
            "forecast_hours": hours,
            "timezone": "UTC",
        }

        if self._client is not None:
            w_resp = await self._client.get(
                self.weather_url, params=weather_params, timeout=10.0
            )
            a_resp = await self._client.get(
                self.air_url, params=air_params, timeout=10.0
            )
        else:
            async with httpx.AsyncClient() as client:
                w_resp = await client.get(
                    self.weather_url, params=weather_params, timeout=10.0
                )
                a_resp = await client.get(self.air_url, params=air_params, timeout=10.0)

        w_resp.raise_for_status()
        a_resp.raise_for_status()
        return self.parse_responses(cell_id, w_resp.json(), a_resp.json())

    def parse_responses(
        self,
        cell_id: str,
        weather_payload: dict[str, Any],
        air_payload: dict[str, Any],
    ) -> list[ForecastHour]:
        """Merge Open-Meteo weather and air-quality hourly arrays."""
        w_hourly = weather_payload.get("hourly") or {}
        a_hourly = air_payload.get("hourly") or {}

        times = w_hourly.get("time") or a_hourly.get("time") or []
        air_times = a_hourly.get("time") or []
        pm25_list = a_hourly.get("pm2_5") or []
        pm25_by_time = dict(zip(air_times, pm25_list, strict=False))

        fetched_at = datetime.now(UTC)
        results: list[ForecastHour] = []
        for idx, t_str in enumerate(times):
            dt = datetime.fromisoformat(str(t_str)).replace(tzinfo=UTC)
            pm_raw = pm25_by_time.get(t_str)
            pm_val = (
                float(pm_raw) if pm_raw is not None and float(pm_raw) >= 0 else None
            )
            results.append(
                ForecastHour(
                    cell_id=cell_id,
                    forecast_for=dt,
                    fetched_at=fetched_at,
                    temp=_at(w_hourly, "temperature_2m", idx),
                    rh=_at(w_hourly, "relative_humidity_2m", idx),
                    wind_speed=_at(w_hourly, "wind_speed_10m", idx),
                    wind_dir=_at(w_hourly, "wind_direction_10m", idx),
                    blh=_at(w_hourly, "boundary_layer_height", idx),
                    visibility=_at(w_hourly, "visibility", idx),
                    pm25_forecast=pm_val,
                    model="open-meteo-cams",
                )
            )
        return results


def _at(hourly: dict[str, Any], key: str, idx: int) -> float | None:
    arr = hourly.get(key)
    if isinstance(arr, list) and idx < len(arr) and arr[idx] is not None:
        return float(arr[idx])
    return None
