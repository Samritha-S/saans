"""Pydantic models for Impact Calculator envelopes, microenvironment segments, and responses."""

from typing import Any, Literal

from pydantic import BaseModel, Field

ConfidenceLevel = Literal["high", "medium", "low"]


class CalcResult(BaseModel):
    """Standard Impact Calculator output envelope (Design §3.3, R11)."""

    value: float | None
    unit: str
    label: str
    confidence: ConfidenceLevel
    inputs: dict[str, Any]
    assumptions: list[str]
    constants_version: str
    calc_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class MicroenvironmentSegment(BaseModel):
    """Single microenvironment exposure segment."""

    name: str
    pm25: float = Field(ge=0)
    hours: float = Field(ge=0)
    activity: Literal["rest", "light", "exercise"] = "light"


class DailyImpactResponse(BaseModel):
    """Response for GET /v1/impact/daily."""

    exposure_baseline: CalcResult
    exposure_plan: CalcResult
    cigarette_equivalent: CalcResult
    hours_above_limit_avoided: CalcResult


class WeeklyImpactResponse(BaseModel):
    """Response for GET /v1/impact/weekly."""

    weekly_score: CalcResult
    trend: list[dict[str, Any]]
