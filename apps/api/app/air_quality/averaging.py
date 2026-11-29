"""CPCB 24-hour and 8-hour rolling average calculations for NAQI."""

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


def _collect_hourly_buckets(
    sorted_readings: Sequence[CanonicalReading],
    pollutant: str,
    cutoff: datetime,
    ref_time: datetime,
) -> dict[datetime, float]:
    """Bucket readings by UTC hour within [cutoff, ref_time]."""
    buckets: dict[datetime, float] = {}
    for r in sorted_readings:
        obs = r.observed_at if r.observed_at.tzinfo else r.observed_at.replace(tzinfo=UTC)
        if cutoff <= obs <= ref_time:
            val = getattr(r, pollutant)
            if val is not None:
                hour_key = obs.replace(minute=0, second=0, microsecond=0)
                buckets[hour_key] = float(val)
    return buckets


def _average_single_pollutant(
    sorted_readings: Sequence[CanonicalReading],
    latest: CanonicalReading,
    pollutant: str,
    ref_time: datetime,
) -> tuple[float | None, str | None]:
    """Compute rolling mean for one pollutant; return (value, provisional_reason)."""
    is_8h = pollutant in WINDOW_8H_POLLUTANTS
    window = timedelta(hours=8) if is_8h else timedelta(hours=24)
    min_hours = MIN_HOURS_8H if is_8h else MIN_HOURS_24H
    buckets = _collect_hourly_buckets(sorted_readings, pollutant, ref_time - window, ref_time)

    if len(buckets) >= min_hours:
        return round(sum(buckets.values()) / len(buckets), 2), None

    latest_val = getattr(latest, pollutant)
    if latest_val is not None:
        return float(latest_val), f"{pollutant.upper()} ({len(buckets)}/{min_hours}h)"
    return None, None


def compute_rolling_naqi(
    readings: Sequence[CanonicalReading],
    now: datetime | None = None,
) -> RollingNaqiResult:
    """Compute NAQI using CPCB 24h (PM2.5/PM10/NO2/SO2) and 8h (CO/O3) rolling averages."""
    if not readings:
        raise ValueError("At least one reading is required to compute rolling NAQI")
    ref_time = now or max(r.observed_at for r in readings)
    if ref_time.tzinfo is None:
        ref_time = ref_time.replace(tzinfo=UTC)

    sorted_readings = sorted(readings, key=lambda r: r.observed_at)
    latest = sorted_readings[-1]
    averaged: dict[str, float | None] = {}
    insufficient: list[str] = []
    for pol in (*WINDOW_24H_POLLUTANTS, *WINDOW_8H_POLLUTANTS):
        val, reason = _average_single_pollutant(sorted_readings, latest, pol, ref_time)
        averaged[pol] = val
        if reason is not None:
            insufficient.append(reason)

    provisional = len(insufficient) > 0
    note = (
        "Provisional: insufficient hourly history for CPCB rolling average "
        f"({', '.join(insufficient)})."
        if provisional
        else None
    )
    return RollingNaqiResult(
        naqi=compute_naqi(averaged),
        averaged_pollutants=averaged,
        provisional=provisional,
        averaging_note=note,
    )
