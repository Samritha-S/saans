"""Database seeder for launch monitoring stations."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.air_quality.stations import SEED_STATIONS


async def seed_stations_db(session: AsyncSession) -> int:
    """Idempotently seed monitoring stations for Delhi, Lucknow, and Salem."""
    stmt = text("""
        INSERT INTO stations (id, source, name, geom, city, active)
        VALUES (
            :id,
            :source,
            :name,
            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
            :city,
            :active
        )
        ON CONFLICT (id) DO NOTHING
        """)
    for st in SEED_STATIONS:
        await session.execute(
            stmt,
            {
                "id": st.id,
                "source": st.source,
                "name": st.name,
                "lat": st.lat,
                "lon": st.lon,
                "city": st.city,
                "active": st.active,
            },
        )
    await session.commit()
    return len(SEED_STATIONS)
