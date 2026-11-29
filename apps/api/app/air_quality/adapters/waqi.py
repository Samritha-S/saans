"""WAQI (aqicn.org) station feed adapter."""

from datetime import UTC, datetime
from typing import Any

import httpx

from app.air_quality.naqi import compute_naqi
from app.air_quality.schemas import CanonicalReading

DEFAULT_TIMEOUT_SECONDS = 10.0
POLLUTANT_KEYS = ("pm25", "pm10", "no2", "so2", "co", "o3")


class WaqiAdapter:
    """Secondary adapter for WAQI (aqicn.org) station feeds."""

    source_name = "waqi"

    def __init__(
        self,
        token: str = "",
        base_url: str = "https://api.waqi.info",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        """Initialize WAQI adapter with token and optional shared HTTP client."""
        self.token = token
        self.base_url = base_url.rstrip("/")
        self._client = client

    async def fetch_station_reading(self, station_id: str) -> CanonicalReading | None:
        """Fetch latest reading from WAQI feed by station uid or query."""
        if not self.token:
            return None
        raw_id = station_id.split(":", 1)[-1]
        url = f"{self.base_url}/feed/@{raw_id}/"
        params = {"token": self.token}

        if self._client is not None:
            resp = await self._client.get(url, params=params, timeout=DEFAULT_TIMEOUT_SECONDS)
        else:
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, params=params, timeout=DEFAULT_TIMEOUT_SECONDS)

        resp.raise_for_status()
        payload: dict[str, Any] = resp.json()
        if payload.get("status") != "ok":
            return None
        return self.parse_response(station_id, payload)

    def parse_response(self, station_id: str, payload: dict[str, Any]) -> CanonicalReading | None:
        """Normalize WAQI feed payload to CanonicalReading."""
        data = payload.get("data")
        if not isinstance(data, dict):
            return None

        iaqi = data.get("iaqi") or {}
        pollutants = {key: _extract_v(iaqi, key) for key in POLLUTANT_KEYS}
        valid = {k: v for k, v in pollutants.items() if v is not None}
        if not valid:
            return None

        iso_str = (data.get("time") or {}).get("iso")
        observed_at = (
            datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            if isinstance(iso_str, str)
            else datetime.now(UTC)
        )
        naqi = compute_naqi(valid)
        return CanonicalReading(
            station_id=station_id,
            source=self.source_name,
            observed_at=observed_at,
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


def _extract_v(iaqi: dict[str, Any], key: str) -> float | None:
    """Extract non-negative numeric value from a WAQI iaqi entry."""
    entry = iaqi.get(key)
    if isinstance(entry, dict) and entry.get("v") is not None:
        val = float(entry["v"])
        return val if val >= 0 else None
    return None
