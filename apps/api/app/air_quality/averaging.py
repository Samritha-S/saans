from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.air_quality.naqi import NaqiResult, compute_naqi
from app.air_quality.schemas import CanonicalReading

WINDOW_24H_POLLUTANTS = ("pm25", "pm10", "no2", "so2")
WINDOW_8H_POLLUTANTS = ("co", "o3")
MIN_HOURS_24H = 16
MIN_HOURS_8H = 6


@dataclass(frozen=True)
class RollingNaqiResult:
    """NAQI computed from CPCB rolling averages with provisional flag."""

    naqi: NaqiResult
    averaged_pollutants: dict[str, float | None]
    provisional: bool
    averaging_note: str | None


def compute_rolling_naqi(
    readings: Sequence[CanonicalReading],
    now: datetime | None = None,
) -> RollingNaqiResult:
    """Compute NAQI using CPCB 24h (PM2.5/PM10/NO2/SO2) and 8h (CO/O3) rolling averages.

    Marks the result as provisional when hourly history does not meet completeness
    thresholds (at least 16 of 24 hourly values for 24h pollutants, or 6 of 8 for
    8h pollutants).
    """
    if not readings:
        raise ValueError("At least one reading is required to compute rolling NAQI")

    ref_time = now or max(r.observed_at for r in readings)
    if ref_time.tzinfo is None:
        ref_time = ref_time.replace(tzinfo=UTC)

    sorted_readings = sorted(readings, key=lambda r: r.observed_at)
    latest = sorted_readings[-1]

    averaged: dict[str, float | None] = {}
    provisional = False
    insufficient: list[str] = []

    for pol in (*WINDOW_24H_POLLUTANTS, *WINDOW_8H_POLLUTANTS):
        is_8h = pol in WINDOW_8H_POLLUTANTS
        window = timedelta(hours=8) if is_8h else timedelta(hours=24)
        min_hours = MIN_HOURS_8H if is_8h else MIN_HOURS_24H
        cutoff = ref_time - window

        hourly_buckets: dict[datetime, float] = {}
        for r in sorted_readings:
            obs = (
                r.observed_at
                if r.observed_at.tzinfo
                else r.observed_at.replace(tzinfo=UTC)
            )
            if cutoff <= obs <= ref_time:
                val = getattr(r, pol)
                if val is not None:
                    hour_key = obs.replace(minute=0, second=0, microsecond=0)
                    hourly_buckets[hour_key] = float(val)

        if len(hourly_buckets) >= min_hours:
            averaged[pol] = round(sum(hourly_buckets.values()) / len(hourly_buckets), 2)
        else:
            latest_val = getattr(latest, pol)
            if latest_val is not None:
                averaged[pol] = float(latest_val)
                provisional = True
                insufficient.append(
                    f"{pol.upper()} ({len(hourly_buckets)}/{min_hours}h)"
                )
            else:
                averaged[pol] = None

    naqi = compute_naqi(averaged)
    note = (
        "Provisional: insufficient hourly history for CPCB rolling average "
        f"({', '.join(insufficient)})."
        if provisional
        else None
    )
    return RollingNaqiResult(
        naqi=naqi,
        averaged_pollutants=averaged,
        provisional=provisional,
        averaging_note=note,
    )
