# Air Quality Test Fixtures

Each fixture below is used for deterministic adapter contract tests (`tests/test_adapters.py` and `tests/test_air_endpoints.py`).

| Fixture | Source | Status | Notes |
|---|---|---|---|
| `openaq_delhi.json` | OpenAQ v3 `/locations/{id}/latest` | **Handwritten** | Constructed from OpenAQ v3 response schema; re-record with live `OPENAQ_API_KEY` when available. |
| `waqi_lucknow.json` | WAQI `/feed/@{id}/` | **Handwritten** | Constructed from WAQI JSON schema; re-record with live `WAQI_API_TOKEN` when available. |
| `open_meteo_salem.json` | Open-Meteo weather + air-quality APIs | **Handwritten** | Constructed from Open-Meteo hourly array schema; re-record from live API when needed. |
