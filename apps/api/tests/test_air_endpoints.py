import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.air_quality.adapters.open_meteo import OpenMeteoAdapter
from app.air_quality.adapters.openaq import OpenAQAdapter
from app.air_quality.adapters.waqi import WaqiAdapter
from app.air_quality.ingestion import AirQualityService, IngestionWorker
from app.air_quality.router import get_air_quality_service
from app.air_quality.schemas import CanonicalReading, ForecastHour
from app.air_quality.stations import SEED_STATIONS, resolve_nearest_station_in_memory
from app.main import create_app

FIXTURES = Path(__file__).parent / "fixtures"


def _make_test_service(*, fail_live: bool = False) -> AirQualityService:
    openaq_payload = json.loads((FIXTURES / "openaq_delhi.json").read_text(encoding="utf-8"))
    waqi_payload = json.loads((FIXTURES / "waqi_lucknow.json").read_text(encoding="utf-8"))
    meteo_payload = json.loads((FIXTURES / "open_meteo_salem.json").read_text(encoding="utf-8"))

    def openaq_handler(_req: httpx.Request) -> httpx.Response:
        if fail_live:
            return httpx.Response(503)
        return httpx.Response(200, json=openaq_payload)

    def waqi_handler(_req: httpx.Request) -> httpx.Response:
        if fail_live:
            return httpx.Response(503)
        return httpx.Response(200, json=waqi_payload)

    def meteo_handler(req: httpx.Request) -> httpx.Response:
        if "air-quality-api" in str(req.url):
            return httpx.Response(200, json=meteo_payload["air"])
        return httpx.Response(200, json=meteo_payload["weather"])

    return AirQualityService(
        primary_adapter=OpenAQAdapter(
            api_key="test-key",
            client=httpx.AsyncClient(transport=httpx.MockTransport(openaq_handler)),
        ),
        secondary_adapter=WaqiAdapter(
            client=httpx.AsyncClient(transport=httpx.MockTransport(waqi_handler))
        ),
        forecast_adapter=OpenMeteoAdapter(
            client=httpx.AsyncClient(transport=httpx.MockTransport(meteo_handler))
        ),
    )


def test_geocode_city_and_pincode_offline() -> None:
    app = create_app()
    client = TestClient(app)

    res_city = client.get("/v1/air/geocode?q=Delhi")
    assert res_city.status_code == 200
    assert res_city.json()["city"] == "Delhi"

    res_pin = client.get("/v1/air/geocode?q=636001")
    assert res_pin.status_code == 200
    assert res_pin.json()["city"] == "Salem"
    assert res_pin.json()["cell_id"] == "11.66_78.15"


def test_current_air_delhi_live_station() -> None:
    app = create_app()
    service = _make_test_service()
    app.dependency_overrides[get_air_quality_service] = lambda: service
    client = TestClient(app)

    res = client.get("/v1/air/current?city=Delhi")
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "openaq"
    assert body["station"]["representativeness"] == "high"
    assert body["station"]["distance_km"] <= 15.0
    assert body["is_modeled_fallback"] is False
    assert body["aqi"] >= 301


def test_salem_far_from_station_uses_modeled_fallback_low_representativeness() -> None:
    # Query a point in Salem district > 15 km from the nearest seed station (e.g. Attur/Mettur)
    resolved = resolve_nearest_station_in_memory(11.5950, 78.6000, SEED_STATIONS)
    assert resolved.distance_km is not None
    assert resolved.distance_km > 15.0
    assert resolved.representativeness == "low"

    app = create_app()
    service = _make_test_service()
    app.dependency_overrides[get_air_quality_service] = lambda: service
    client = TestClient(app)

    res = client.get("/v1/air/current?lat=11.5950&lon=78.6000")
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "open-meteo-modeled"
    assert body["is_modeled_fallback"] is True
    assert body["station"]["representativeness"] == "low"
    assert body["confidence"] == "low"
    assert body["warning"] is not None


def test_forecast_windows_and_stagnation_flag() -> None:
    app = create_app()
    service = _make_test_service()
    app.dependency_overrides[get_air_quality_service] = lambda: service
    client = TestClient(app)

    res = client.get("/v1/air/forecast?city=Salem&hours=48")
    assert res.status_code == 200
    body = res.json()
    assert body["is_forecast"] is True
    assert len(body["hours"]) == 4
    assert body["best_window"]["avg_pm25"] == 23.0  # 13:00 (24) & 14:00 (22)
    assert body["worst_window"]["avg_pm25"] == 35.0  # 14:00 (22) & 15:00 (48)
    assert body["stagnation"] is True
    assert "build up" in body["stagnation_note"].lower()


async def test_ingestion_worker_runs_readings_and_forecasts() -> None:
    service = _make_test_service()
    worker = IngestionWorker(service)

    readings_count = await worker.run_readings_once()
    forecasts_count = await worker.run_forecasts_once([(11.6643, 78.1460, "11.66_78.15")])

    assert readings_count == len(SEED_STATIONS)
    assert forecasts_count == 1


async def test_stale_cached_fallback_when_all_sources_fail() -> None:
    service = _make_test_service(fail_live=True)
    # Seed stale reading (>3h old) in memory cache for Delhi station
    delhi_station = SEED_STATIONS[0]
    stale_reading = CanonicalReading(
        station_id=delhi_station.id,
        source="openaq",
        observed_at=datetime.now(UTC) - timedelta(hours=5),
        pm25=150.0,
        aqi=324,
        category="Very Poor",
        dominant_pollutant="PM25",
    )
    await service._cache_reading(stale_reading)

    # Also force forecast adapter to fail so cache fallback is exercised
    async def fail_forecast(
        _lat: float, _lon: float, _cell_id: str, _hours: int = 48
    ) -> list[ForecastHour]:
        raise httpx.ConnectError("offline")

    service.forecast_adapter.fetch_forecast = fail_forecast  # type: ignore[method-assign,assignment]

    result = await service.get_current_air(delhi_station.lat, delhi_station.lon, "28.65_77.32")
    assert result.stale is True
    assert result.confidence == "low"
    assert result.age_seconds >= 5 * 3600 - 5
    assert "cached" in (result.warning or "").lower()
