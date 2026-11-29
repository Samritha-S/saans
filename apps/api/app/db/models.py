import uuid
from datetime import datetime, time

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    """User account or anonymous session."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    auth_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    anonymous: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    quiet_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    quiet_end: Mapped[time | None] = mapped_column(Time, nullable=True)

    consents: Mapped[list["Consent"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    households: Mapped[list["Household"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    locations: Mapped[list["Location"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Consent(Base):
    """Explicit user consent record (DPDP Act 2023)."""

    __tablename__ = "consents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="consents")


class Household(Base):
    """Household profile."""

    __tablename__ = "households"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user: Mapped["User"] = relationship(back_populates="households")
    members: Mapped[list["Member"]] = relationship(
        back_populates="household", cascade="all, delete-orphan"
    )


class Member(Base):
    """Household member with optional encrypted sensitivity flags."""

    __tablename__ = "members"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    age_band: Mapped[str] = mapped_column(String(16), nullable=False)
    pregnant_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    respiratory_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    cardiac_enc: Mapped[str | None] = mapped_column(Text, nullable=True)

    household: Mapped["Household"] = relationship(back_populates="members")


class Lifestyle(Base):
    """Household lifestyle and equipment details."""

    __tablename__ = "lifestyle"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    commute_modes: Mapped[list[str]] = mapped_column(
        ARRAY(String), default=list, nullable=False
    )
    wfh_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cooking_fuel: Mapped[str | None] = mapped_column(String(32), nullable=True)
    home_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    has_purifier: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    purifier_cadr: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    room_volume_m3: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    has_ac: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_exhaust: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    budget_band: Mapped[str] = mapped_column(String(16), default="low", nullable=False)


class Location(Base):
    """Saved user location (coarse cell centroid by default)."""

    __tablename__ = "locations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    geom: Mapped[object | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326), nullable=True
    )
    precise: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="locations")


class Station(Base):
    """Air quality monitoring station."""

    __tablename__ = "stations"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    geom: Mapped[object] = mapped_column(
        Geography(geometry_type="POINT", srid=4326), nullable=False
    )
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AqReading(Base):
    """Normalized air quality reading for a station."""

    __tablename__ = "aq_readings"

    station_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("stations.id", ondelete="CASCADE"), primary_key=True
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    aqi: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pm25: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    pm10: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    no2: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    so2: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    co: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    o3: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    dominant: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)


class WeatherForecast(Base):
    """Hourly weather and modeled PM2.5 forecast per coarse cell."""

    __tablename__ = "weather_forecast"

    cell_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    forecast_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    temp: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    rh: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    wind_speed: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    wind_dir: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    blh: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    visibility: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    pm25_forecast: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
