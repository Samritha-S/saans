from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

BREAKPOINTS_PATH = Path(__file__).with_name("breakpoints.yaml")


@dataclass(frozen=True)
class BreakpointBand:
    """Single CPCB NAQI breakpoint band."""

    b_lo: float
    b_hi: float | None
    i_lo: int
    i_hi: int


@dataclass(frozen=True)
class CategoryBand:
    """NAQI category range."""

    name: str
    min_aqi: int
    max_aqi: int


@dataclass(frozen=True)
class NaqiResult:
    """Computed NAQI output."""

    aqi: int
    category: str
    dominant_pollutant: str
    sub_indices: dict[str, int]
    official_criteria_met: bool
    breakpoints_version: str


@lru_cache
def load_breakpoints() -> (
    tuple[str, list[CategoryBand], dict[str, list[BreakpointBand]]]
):
    """Load versioned CPCB NAQI breakpoint tables from YAML."""
    raw: dict[str, Any] = yaml.safe_load(BREAKPOINTS_PATH.read_text(encoding="utf-8"))
    version = str(raw["version"])
    categories = [
        CategoryBand(
            name=str(item["name"]),
            min_aqi=int(item["min_aqi"]),
            max_aqi=int(item["max_aqi"]),
        )
        for item in raw["categories"]
    ]
    pollutants: dict[str, list[BreakpointBand]] = {}
    for pol, cfg in raw["pollutants"].items():
        pollutants[str(pol)] = [
            BreakpointBand(
                b_lo=float(band[0]),
                b_hi=float(band[1]) if band[1] is not None else None,
                i_lo=int(band[2]),
                i_hi=int(band[3]),
            )
            for band in cfg["bands"]
        ]
    return version, categories, pollutants


def category_for_aqi(aqi: int) -> str:
    """Map numeric NAQI (0-500) to CPCB category name."""
    _, categories, _ = load_breakpoints()
    clamped = max(0, min(500, aqi))
    for cat in categories:
        if cat.min_aqi <= clamped <= cat.max_aqi:
            return cat.name
    return "Severe"


def compute_sub_index(pollutant: str, concentration: float) -> int:
    """Compute CPCB NAQI sub-index for a single pollutant concentration."""
    if concentration < 0:
        raise ValueError(
            f"Concentration for {pollutant} cannot be negative: {concentration}"
        )

    _, _, pollutants = load_breakpoints()
    key = pollutant.lower()
    if key not in pollutants:
        raise ValueError(f"Unsupported NAQI pollutant: {pollutant}")

    bands = pollutants[key]
    for idx, band in enumerate(bands):
        if band.b_hi is None:
            # Open-ended Severe band (> previous b_hi). Cap at 500 per CPCB 0-500 scale.
            # Uses the previous band's slope from b_lo to extrapolate gently, clamped to [401, 500].
            prev = bands[idx - 1]
            assert prev.b_hi is not None
            slope = (prev.i_hi - prev.i_lo) / (prev.b_hi - prev.b_lo)
            raw_aqi = band.i_lo + slope * (concentration - band.b_lo)
            return min(500, max(band.i_lo, round(raw_aqi)))

        if concentration <= band.b_hi:
            # Handle fractional gap between prev.b_hi and band.b_lo (e.g., 50.4 between 50 and 51)
            if concentration < band.b_lo and idx > 0:
                prev = bands[idx - 1]
                assert prev.b_hi is not None
                frac = (concentration - prev.b_hi) / (band.b_lo - prev.b_hi)
                return round(prev.i_hi + frac * (band.i_lo - prev.i_hi))

            if band.b_hi == band.b_lo:
                return band.i_lo
            raw_aqi = ((band.i_hi - band.i_lo) / (band.b_hi - band.b_lo)) * (
                concentration - band.b_lo
            ) + band.i_lo
            return round(raw_aqi)

    return 500


def compute_naqi(concentrations: Mapping[str, float | None]) -> NaqiResult:
    """Compute overall NAQI, category, dominant pollutant, and sub-indices.

    CPCB official criteria require >= 3 pollutants with at least one of PM2.5 or PM10.
    If fewer are provided (e.g., modeled PM2.5 fallback), we still compute the max
    sub-index and set official_criteria_met=False.
    """
    version, _, pollutants = load_breakpoints()
    sub_indices: dict[str, int] = {}
    for pol, val in concentrations.items():
        key = pol.lower()
        if val is not None and key in pollutants:
            sub_indices[key] = compute_sub_index(key, float(val))

    if not sub_indices:
        raise ValueError("At least one valid pollutant concentration is required")

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    overall = sub_indices[dominant]
    has_pm = "pm25" in sub_indices or "pm10" in sub_indices
    official = len(sub_indices) >= 3 and has_pm

    return NaqiResult(
        aqi=overall,
        category=category_for_aqi(overall),
        dominant_pollutant=dominant.upper(),
        sub_indices=sub_indices,
        official_criteria_met=official,
        breakpoints_version=version,
    )
