import json
from pathlib import Path

import httpx
import pytest

from app.air_quality.adapters.open_meteo import OpenMeteoAdapter
from app.air_quality.adapters.openaq import OpenAQAdapter
from app.air_quality.adapters.waqi import WaqiAdapter

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.asyncio
async def test_openaq_adapter_contract() -> None:
    payload = json.loads((FIXTURES / "openaq_delhi.json").read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/locations/2501/latest")
        return httpx.Response(200, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = OpenAQAdapter(api_key="test-key", client=client)
        reading = await adapter.fetch_station_reading("openaq:2501")

    assert reading is not None
    assert reading.source == "openaq"
    assert reading.pm25 == 185.0
    assert reading.co == 1.8
    assert reading.aqi is not None and reading.aqi >= 301
    assert reading.category == "Very Poor"
    assert reading.dominant_pollutant == "PM25"


@pytest.mark.asyncio
async def test_waqi_adapter_contract() -> None:
    payload = json.loads((FIXTURES / "waqi_lucknow.json").read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/feed/@11294/" in request.url.path
        return httpx.Response(200, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = WaqiAdapter(token="test-token", client=client)
        reading = await adapter.fetch_station_reading("waqi:11294")

    assert reading is not None
    assert reading.source == "waqi"
    assert reading.pm25 == 110.0
    assert reading.category == "Poor"
    assert reading.dominant_pollutant == "PM25"


@pytest.mark.asyncio
async def test_open_meteo_adapter_contract() -> None:
    payload = json.loads(
        (FIXTURES / "open_meteo_salem.json").read_text(encoding="utf-8")
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "air-quality-api" in str(request.url):
            return httpx.Response(200, json=payload["air"])
        return httpx.Response(200, json=payload["weather"])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = OpenMeteoAdapter(client=client)
        hours = await adapter.fetch_forecast(
            lat=11.6643, lon=78.1460, cell_id="11.66_78.15"
        )

    assert len(hours) == 4
    assert hours[0].model == "open-meteo-cams"
    assert hours[0].blh == 260.0
    assert hours[1].pm25_forecast == 24.0


@pytest.mark.asyncio
async def test_openaq_skips_when_api_key_unset() -> None:
    called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(500)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = OpenAQAdapter(api_key="", client=client)
        reading = await adapter.fetch_station_reading("openaq:2501")

    assert reading is None
    assert called is False
