"""Initial schema for users, consents, profile, locations, stations, readings, forecast.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-28 00:00:00.000000
"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create initial PostGIS, pgvector, user, consent, household, and station tables."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("auth_provider", sa.String(length=64), nullable=True),
        sa.Column("anonymous", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("language", sa.String(length=16), nullable=False, server_default=sa.text("'en'")),
        sa.Column("quiet_start", sa.Time(), nullable=True),
        sa.Column("quiet_end", sa.Time(), nullable=True),
    )

    op.create_table(
        "consents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column(
            "ts", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
    )
    op.create_index("ix_consents_user_id", "consents", ["user_id"])

    op.create_table(
        "households",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("size", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    op.create_index("ix_households_user_id", "households", ["user_id"])

    op.create_table(
        "members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "household_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("households.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("age_band", sa.String(length=16), nullable=False),
        sa.Column("pregnant_enc", sa.Text(), nullable=True),
        sa.Column("respiratory_enc", sa.Text(), nullable=True),
        sa.Column("cardiac_enc", sa.Text(), nullable=True),
    )
    op.create_index("ix_members_household_id", "members", ["household_id"])

    op.create_table(
        "lifestyle",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "commute_modes",
            postgresql.ARRAY(sa.String()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("wfh_days", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("cooking_fuel", sa.String(length=32), nullable=True),
        sa.Column("home_type", sa.String(length=32), nullable=True),
        sa.Column("has_purifier", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("purifier_cadr", sa.Numeric(10, 2), nullable=True),
        sa.Column("room_volume_m3", sa.Numeric(10, 2), nullable=True),
        sa.Column("has_ac", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("has_exhaust", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "budget_band", sa.String(length=16), nullable=False, server_default=sa.text("'low'")
        ),
    )

    op.create_table(
        "locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("pincode", sa.String(length=16), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.types.Geography(geometry_type="POINT", srid=4326),
            nullable=True,
        ),
        sa.Column("precise", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_locations_user_id", "locations", ["user_id"])

    op.create_table(
        "stations",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.types.Geography(geometry_type="POINT", srid=4326),
            nullable=False,
        ),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    op.create_table(
        "aq_readings",
        sa.Column(
            "station_id",
            sa.String(length=128),
            sa.ForeignKey("stations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("observed_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("aqi", sa.Integer(), nullable=True),
        sa.Column("pm25", sa.Numeric(10, 2), nullable=True),
        sa.Column("pm10", sa.Numeric(10, 2), nullable=True),
        sa.Column("no2", sa.Numeric(10, 2), nullable=True),
        sa.Column("so2", sa.Numeric(10, 2), nullable=True),
        sa.Column("co", sa.Numeric(10, 2), nullable=True),
        sa.Column("o3", sa.Numeric(10, 2), nullable=True),
        sa.Column("dominant", sa.String(length=16), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
    )

    op.create_table(
        "weather_forecast",
        sa.Column("cell_id", sa.String(length=64), primary_key=True),
        sa.Column("forecast_for", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("temp", sa.Numeric(6, 2), nullable=True),
        sa.Column("rh", sa.Numeric(6, 2), nullable=True),
        sa.Column("wind_speed", sa.Numeric(6, 2), nullable=True),
        sa.Column("wind_dir", sa.Numeric(6, 2), nullable=True),
        sa.Column("blh", sa.Numeric(10, 2), nullable=True),
        sa.Column("visibility", sa.Numeric(10, 2), nullable=True),
        sa.Column("pm25_forecast", sa.Numeric(10, 2), nullable=True),
        sa.Column("model", sa.String(length=64), nullable=False),
    )


def downgrade() -> None:
    """Drop all tables and indexes created in 0001_initial_schema."""
    op.drop_table("weather_forecast")
    op.drop_table("aq_readings")
    op.drop_table("stations")
    op.drop_index("ix_locations_user_id", table_name="locations")
    op.drop_table("locations")
    op.drop_table("lifestyle")
    op.drop_index("ix_members_household_id", table_name="members")
    op.drop_table("members")
    op.drop_index("ix_households_user_id", table_name="households")
    op.drop_table("households")
    op.drop_index("ix_consents_user_id", table_name="consents")
    op.drop_table("consents")
    op.drop_table("users")
