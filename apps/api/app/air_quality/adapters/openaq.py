"""OpenAQ v3 station reading adapter."""

from datetime import UTC, datetime
from typing import Any

import httpx

from app.air_quality.naqi import compute_naqi
from app.air_quality.schemas import CanonicalReading

DEFAULT_TIMEOUT_SECONDS = 10.0
HTTP_NOT_FOUND = 404
CO_UG_TO_MG_THRESHOLD = 100.0
POLLUTANT_KEYS = ("pm25", "pm10", "no2", "so2", "co", "o3")


def _extract_item_datetime(item: dict[str, Any]) -> datetime | None:
    """Extract UTC observation timestamp from an OpenAQ result item."""
    raw_dt = item.get("datetime")
    dt_str = raw_dt.get("utc") if isinstance(raw_dt, dict) else raw_dt
    if isinstance(dt_str, str):
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    return None


def _extract_pollutants(
    results: list[dict[str, Any]],
) -> tuple[dict[str, float | None], datetime]:
    """Extract pollutant concentrations and latest timestamp from OpenAQ results."""
    pollutants: dict[str, float | None] = dict.fromkeys(POLLUTANT_KEYS)
    latest_dt: datetime | None = None

    for item in results:
        param_obj = item.get("parameter")
        param_name = param_obj.get("name") if isinstance(param_obj, dict) else param_obj
        param = str(param_name or "").lower()
        val = item.get("value")
        if val is None or float(val) < 0:
            continue
        parsed_dt = _extract_item_datetime(item)
        if parsed_dt is not None and (latest_dt is None or parsed_dt > latest_dt):
            latest_dt = parsed_dt
        if param in pollutants:
            num = float(val)
            if param == "co" and num > CO_UG_TO_MG_THRESHOLD:
                num = round(num / 1000.0, 3)
            pollutants[param] = num

    return pollutants, (latest_dt or datetime.now(UTC))


class OpenAQAdapter:
    """Primary adapter for CPCB/OpenAQ v3 station readings."""

    source_name = "openaq"

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openaq.org/v3",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        """Initialize OpenAQ v3 adapter with API key and optional shared HTTP client."""
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._client = client

    async def fetch_station_reading(self, station_id: str) -> CanonicalReading | None:
        """Fetch latest measurements for an OpenAQ location ID."""
        if not self.api_key.strip():
            return None
        raw_id = station_id.split(":", 1)[-1]
        headers: dict[str, str] = {"X-API-Key": self.api_key}
        url = f"{self.base_url}/locations/{raw_id}/latest"

        if self._client is not None:
            resp = await self._client.get(url, headers=headers, timeout=DEFAULT_TIMEOUT_SECONDS)
        else:
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, headers=headers, timeout=DEFAULT_TIMEOUT_SECONDS)

        if resp.status_code == HTTP_NOT_FOUND:
            return None
        resp.raise_for_status()
        payload: dict[str, Any] = resp.json()
        return self.parse_response(station_id, payload)

    def parse_response(self, station_id: str, payload: dict[str, Any]) -> CanonicalReading | None:
        """Normalize OpenAQ v3 /latest payload to CanonicalReading."""
        results = payload.get("results") or []
        if not results:
            return None

        pollutants, latest_dt = _extract_pollutants(results)
        valid = {k: v for k, v in pollutants.items() if v is not None}
        if not valid:
            return None

        naqi = compute_naqi(valid)
        return CanonicalReading(
            station_id=station_id,
            source=self.source_name,
            observed_at=latest_dt,
            pm25=pollutants["pm25"],
            pm10=pollutants["pm10"],
            no2=pollutants["no2"],
            so2=pollutants["so2"],
            co=pollutants["co"],
            o3=pollutants["o3"],
            aqi=naqi.aqi,
            category=naqi.category,
            dominant_pollutant=naqi.dominant_pollutant,
        )
