from datetime import UTC, datetime
from typing import Any

import httpx

from app.air_quality.naqi import compute_naqi
from app.air_quality.schemas import CanonicalReading


class OpenAQAdapter:
    """Primary adapter for CPCB/OpenAQ v3 station readings."""

    source_name = "openaq"

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openaq.org/v3",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._client = client

    async def fetch_station_reading(self, station_id: str) -> CanonicalReading | None:
        """Fetch latest measurements for an OpenAQ location ID."""
        if not self.api_key.strip():
            return None
        # OpenAQ station IDs are prefixed in our DB as 'openaq:<id>'
        raw_id = station_id.split(":", 1)[-1]
        headers: dict[str, str] = {"X-API-Key": self.api_key}

        url = f"{self.base_url}/locations/{raw_id}/latest"
        if self._client is not None:
            resp = await self._client.get(url, headers=headers, timeout=10.0)
        else:
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, headers=headers, timeout=10.0)

        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        payload: dict[str, Any] = resp.json()
        return self.parse_response(station_id, payload)

    def parse_response(
        self, station_id: str, payload: dict[str, Any]
    ) -> CanonicalReading | None:
        """Normalize OpenAQ v3 /latest payload to CanonicalReading."""
        results = payload.get("results") or []
        if not results:
            return None

        pollutants: dict[str, float | None] = {
            "pm25": None,
            "pm10": None,
            "no2": None,
            "so2": None,
            "co": None,
            "o3": None,
        }
        latest_dt: datetime | None = None

        for item in results:
            param = str(
                item.get("parameter", {}).get("name") or item.get("parameter", "")
            ).lower()
            val = item.get("value")
            if val is None or float(val) < 0:
                continue
            dt_str = (
                item.get("datetime", {}).get("utc")
                if isinstance(item.get("datetime"), dict)
                else item.get("datetime")
            )
            if isinstance(dt_str, str):
                parsed = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                if latest_dt is None or parsed > latest_dt:
                    latest_dt = parsed

            if param in pollutants:
                # OpenAQ CO is often in ug/m3 or ppm; if > 100 assume ug/m3 -> mg/m3
                num = float(val)
                if param == "co" and num > 100:
                    num = round(num / 1000.0, 3)
                pollutants[param] = num

        if latest_dt is None:
            latest_dt = datetime.now(UTC)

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
