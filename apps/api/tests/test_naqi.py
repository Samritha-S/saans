import pytest

from app.air_quality.naqi import category_for_aqi, compute_naqi, compute_sub_index


@pytest.mark.parametrize(
    ("pollutant", "concentration", "expected_sub_index"),
    [
        # PM2.5 (24h, ug/m3)
        ("pm25", 0.0, 0),
        ("pm25", 30.0, 50),
        ("pm25", 31.0, 51),
        ("pm25", 60.0, 100),
        ("pm25", 61.0, 101),
        ("pm25", 90.0, 200),
        ("pm25", 91.0, 201),
        ("pm25", 120.0, 300),
        ("pm25", 121.0, 301),
        ("pm25", 250.0, 400),
        ("pm25", 251.0, 401),
        ("pm25", 1000.0, 500),
        # PM10 (24h, ug/m3)
        ("pm10", 0.0, 0),
        ("pm10", 50.0, 50),
        ("pm10", 51.0, 51),
        ("pm10", 100.0, 100),
        ("pm10", 101.0, 101),
        ("pm10", 250.0, 200),
        ("pm10", 251.0, 201),
        ("pm10", 350.0, 300),
        ("pm10", 351.0, 301),
        ("pm10", 430.0, 400),
        ("pm10", 431.0, 401),
        # NO2 (24h, ug/m3)
        ("no2", 0.0, 0),
        ("no2", 40.0, 50),
        ("no2", 41.0, 51),
        ("no2", 80.0, 100),
        ("no2", 81.0, 101),
        ("no2", 180.0, 200),
        ("no2", 181.0, 201),
        ("no2", 280.0, 300),
        ("no2", 281.0, 301),
        ("no2", 400.0, 400),
        ("no2", 401.0, 401),
        # O3 (8h, ug/m3)
        ("o3", 0.0, 0),
        ("o3", 50.0, 50),
        ("o3", 51.0, 51),
        ("o3", 100.0, 100),
        ("o3", 101.0, 101),
        ("o3", 168.0, 200),
        ("o3", 169.0, 201),
        ("o3", 208.0, 300),
        ("o3", 209.0, 301),
        ("o3", 748.0, 400),
        ("o3", 749.0, 401),
        # CO (8h, mg/m3)
        ("co", 0.0, 0),
        ("co", 1.0, 50),
        ("co", 1.1, 51),
        ("co", 2.0, 100),
        ("co", 2.1, 101),
        ("co", 10.0, 200),
        ("co", 10.1, 201),
        ("co", 17.0, 300),
        ("co", 17.1, 301),
        ("co", 34.0, 400),
        ("co", 34.1, 401),
        # SO2 (24h, ug/m3)
        ("so2", 0.0, 0),
        ("so2", 40.0, 50),
        ("so2", 41.0, 51),
        ("so2", 80.0, 100),
        ("so2", 81.0, 101),
        ("so2", 380.0, 200),
        ("so2", 381.0, 201),
        ("so2", 800.0, 300),
        ("so2", 801.0, 301),
        ("so2", 1600.0, 400),
        ("so2", 1601.0, 401),
        # Fractional gap between 50 and 51 for PM10
        ("pm10", 50.5, 50),
    ],
)
def test_cpcb_breakpoint_boundaries(
    pollutant: str, concentration: float, expected_sub_index: int
) -> None:
    assert compute_sub_index(pollutant, concentration) == expected_sub_index


@pytest.mark.parametrize(
    ("aqi", "expected_category"),
    [
        (0, "Good"),
        (50, "Good"),
        (51, "Satisfactory"),
        (100, "Satisfactory"),
        (101, "Moderate"),
        (200, "Moderate"),
        (201, "Poor"),
        (300, "Poor"),
        (301, "Very Poor"),
        (400, "Very Poor"),
        (401, "Severe"),
        (500, "Severe"),
    ],
)
def test_category_boundaries(aqi: int, expected_category: str) -> None:
    assert category_for_aqi(aqi) == expected_category


def test_compute_naqi_selects_dominant_and_official_criteria() -> None:
    result = compute_naqi({"pm25": 91.0, "pm10": 100.0, "no2": 40.0})
    assert result.aqi == 201
    assert result.category == "Poor"
    assert result.dominant_pollutant == "PM25"
    assert result.official_criteria_met is True


def test_compute_naqi_flags_partial_pollutants_when_below_three() -> None:
    result = compute_naqi({"pm25": 60.0})
    assert result.aqi == 100
    assert result.category == "Satisfactory"
    assert result.official_criteria_met is False


def test_compute_naqi_rejects_negative_or_empty() -> None:
    with pytest.raises(ValueError, match="negative"):
        compute_sub_index("pm25", -1.0)
    with pytest.raises(ValueError, match="valid pollutant"):
        compute_naqi({})
