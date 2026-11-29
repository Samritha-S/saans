"""Monitoring station registry and Haversine/PostGIS nearest-station resolution."""

import math
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

REPRESENTATIVENESS_THRESHOLD_KM = 15.0
EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class StationInfo:
    """Monitoring station metadata."""

    id: str
    source: str
    name: str
    city: str
    lat: float
    lon: float
    active: bool = True


@dataclass(frozen=True)
class ResolvedStation:
    """Nearest station with distance and representativeness flag."""

    station: StationInfo | None
    distance_km: float | None
    representativeness: str  # "high" | "low"


PoolResolvedStation = ResolvedStation

# Seed stations for launch cities: Delhi, Lucknow, and Salem.
# TODO-VERIFY: Confirm exact OpenAQ location IDs and WAQI station UIDs with live API keys.
# Sona College of Technology, Salem - TNPCB/CPCB is a verified CAAQMS site (~11.6781, 78.1244);
# queries > 15 km away from any station trigger representativeness="low" + modeled fallback.
SEED_STATIONS: list[StationInfo] = [
    StationInfo(
        id="openaq:2501",
        source="openaq",
        name="Anand Vihar, Delhi - DPCC",
        city="Delhi",
        lat=28.6468,
        lon=77.3160,
    ),
    StationInfo(
        id="openaq:2502",
        source="openaq",
        name="R K Puram, Delhi - DPCC",
        city="Delhi",
        lat=28.5633,
        lon=77.1869,
    ),
    StationInfo(
        id="openaq:2503",
        source="openaq",
        name="Mandir Marg, Delhi - DPCC",
        city="Delhi",
        lat=28.6364,
        lon=77.2011,
    ),
    StationInfo(
        id="waqi:11294",
        source="waqi",
        name="Talkatora District Industries Center, Lucknow - UPPCB",
        city="Lucknow",
        lat=26.8350,
        lon=80.8920,
    ),
    StationInfo(
        id="waqi:11295",
        source="waqi",
        name="Lalbagh, Lucknow - CPCB",
        city="Lucknow",
        lat=26.8459,
        lon=80.9365,
    ),
    StationInfo(
        id="openaq:8118",
        source="openaq",
        name="Sona College of Technology, Salem - TNPCB",
        city="Salem",
        lat=11.6781,
        lon=78.1244,
    ),
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two WGS84 coordinates in km."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def resolve_nearest_station_in_memory(
    lat: float,
    lon: float,
    stations: list[StationInfo] | None = None,
) -> ResolvedStation:
    """Find nearest active station using haversine distance."""
    pool = [s for s in (stations if stations is not None else SEED_STATIONS) if s.active]
    if not pool:
        return ResolvedStation(station=None, distance_km=None, representativeness="low")

    nearest = min(pool, key=lambda s: haversine_km(lat, lon, s.lat, s.lon))
    dist = haversine_km(lat, lon, nearest.lat, nearest.lon)
    rep = "low" if dist > REPRESENTATIVENESS_THRESHOLD_KM else "high"
    return ResolvedStation(station=nearest, distance_km=dist, representativeness=rep)


async def resolve_nearest_station_db(
    session: AsyncSession, lat: float, lon: float
) -> ResolvedStation:
    """Query PostGIS for nearest active station and compute distance in km."""
    stmt = text("""
        SELECT
            id,
            source,
            name,
            city,
            ST_Y(geom::geometry) AS lat,
            ST_X(geom::geometry) AS lon,
            ST_Distance(
                geom,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
            ) / 1000.0 AS distance_km
        FROM stations
        WHERE active = true
        ORDER BY geom <-> ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
        LIMIT 1
        """)
    result = await session.execute(stmt, {"lat": lat, "lon": lon})
    row = result.mappings().first()
    if row is None:
        return ResolvedStation(station=None, distance_km=None, representativeness="low")

    dist = round(float(row["distance_km"]), 2)
    rep = "low" if dist > REPRESENTATIVENESS_THRESHOLD_KM else "high"
    station = StationInfo(
        id=str(row["id"]),
        source=str(row["source"]),
        name=str(row["name"]),
        city=str(row["city"] or ""),
        lat=float(row["lat"]),
        lon=float(row["lon"]),
        active=True,
    )
    return ResolvedStation(station=station, distance_km=dist, representativeness=rep)
