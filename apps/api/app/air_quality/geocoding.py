"""Offline city/PIN-code geocoding and ~1.1 km privacy grid cell helpers."""

from dataclasses import dataclass

CELL_COORDINATE_PARTS = 2


@dataclass(frozen=True)
class GeoLocation:
    """Resolved coarse location for a city or PIN code."""

    city: str
    state: str
    pincode: str | None
    lat: float
    lon: float
    cell_id: str
    source: str = "offline_lookup"


def make_cell_id(lat: float, lon: float) -> str:
    """Return a coarse ~1.1 km grid cell ID (0.01 deg precision) for privacy."""
    return f"{round(lat, 2):.2f}_{round(lon, 2):.2f}"


_CITY_TABLE: dict[str, tuple[str, str, float, float]] = {
    "delhi": ("Delhi", "Delhi", 28.6139, 77.2090),
    "new delhi": ("Delhi", "Delhi", 28.6139, 77.2090),
    "lucknow": ("Lucknow", "Uttar Pradesh", 26.8467, 80.9462),
    "salem": ("Salem", "Tamil Nadu", 11.6643, 78.1460),
}

_PINCODE_TABLE: dict[str, tuple[str, str, float, float]] = {
    "110001": ("Delhi", "Delhi", 28.6328, 77.2197),
    "110003": ("Delhi", "Delhi", 28.5921, 77.2290),
    "110016": ("Delhi", "Delhi", 28.5494, 77.2001),
    "110021": ("Delhi", "Delhi", 28.5823, 77.1695),
    "110092": ("Delhi", "Delhi", 28.6469, 77.3160),
    "226001": ("Lucknow", "Uttar Pradesh", 26.8467, 80.9462),
    "226010": ("Lucknow", "Uttar Pradesh", 26.8542, 81.0055),
    "226016": ("Lucknow", "Uttar Pradesh", 26.8851, 80.9942),
    "636001": ("Salem", "Tamil Nadu", 11.6643, 78.1460),
    "636004": ("Salem", "Tamil Nadu", 11.6782, 78.1245),
    "636007": ("Salem", "Tamil Nadu", 11.6489, 78.1632),
    "636016": ("Salem", "Tamil Nadu", 11.7120, 78.0810),
}


def _build_geo(city: str, state: str, lat: float, lon: float, pincode: str | None) -> GeoLocation:
    """Create a GeoLocation with a derived coarse cell_id."""
    return GeoLocation(
        city=city,
        state=state,
        pincode=pincode,
        lat=lat,
        lon=lon,
        cell_id=make_cell_id(lat, lon),
    )


def lookup_location(query: str) -> GeoLocation | None:
    """Resolve a city name or 6-digit Indian PIN code using the offline lookup table."""
    cleaned = query.strip()
    if not cleaned:
        return None

    if cleaned in _PINCODE_TABLE:
        city, state, lat, lon = _PINCODE_TABLE[cleaned]
        return _build_geo(city, state, lat, lon, pincode=cleaned)

    lowered = cleaned.lower()
    if lowered in _CITY_TABLE:
        city, state, lat, lon = _CITY_TABLE[lowered]
        return _build_geo(city, state, lat, lon, pincode=None)

    for key, (city, state, lat, lon) in _CITY_TABLE.items():
        if key.startswith(lowered) or lowered in key:
            return _build_geo(city, state, lat, lon, pincode=None)

    return None


def parse_cell_id(cell_id: str) -> tuple[float, float] | None:
    """Parse a coarse cell_id ('lat_lon') back to its centroid coordinates."""
    parts = cell_id.split("_")
    if len(parts) != CELL_COORDINATE_PARTS:
        return None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None
