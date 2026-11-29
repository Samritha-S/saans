from datetime import UTC, datetime, timedelta

from app.air_quality.averaging import compute_rolling_naqi
from app.air_quality.schemas import CanonicalReading


def _make_reading(
    hours_ago: int, pm25: float, co: float | None = None
) -> CanonicalReading:
    base = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    return CanonicalReading(
        station_id="openaq:2501",
        source="openaq",
        observed_at=base - timedelta(hours=hours_ago),
        pm25=pm25,
        pm10=pm25 * 1.5,
        no2=40.0,
        co=co,
    )


def test_rolling_naqi_is_not_provisional_with_16_of_24_hours() -> None:
    base = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    readings = [_make_reading(h, pm25=60.0) for h in range(16)]

    res = compute_rolling_naqi(readings, now=base)
    assert res.provisional is False
    assert res.averaging_note is None
    assert res.averaged_pollutants["pm25"] == 60.0
    assert res.naqi.aqi == 100
    assert res.naqi.category == "Satisfactory"


def test_rolling_naqi_is_provisional_when_fewer_than_16_hours() -> None:
    base = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    readings = [_make_reading(h, pm25=120.0) for h in range(10)]

    res = compute_rolling_naqi(readings, now=base)
    assert res.provisional is True
    assert res.averaging_note is not None
    assert "10/16h" in res.averaging_note
    assert res.naqi.aqi == 300


def test_rolling_naqi_8h_completeness_for_co() -> None:
    base = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    # 16 hours of PM2.5/PM10/NO2, and 6 hours of CO within last 8h -> not provisional
    readings = [
        _make_reading(h, pm25=30.0, co=2.0 if h < 6 else None) for h in range(16)
    ]
    res = compute_rolling_naqi(readings, now=base)
    assert res.provisional is False
    assert res.averaged_pollutants["co"] == 2.0

    # Only 4 hours of CO -> provisional
    readings_short_co = [
        _make_reading(h, pm25=30.0, co=2.0 if h < 4 else None) for h in range(16)
    ]
    res_short = compute_rolling_naqi(readings_short_co, now=base)
    assert res_short.provisional is True
    assert "CO (4/6h)" in (res_short.averaging_note or "")
