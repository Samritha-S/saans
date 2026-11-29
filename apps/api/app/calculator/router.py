"""FastAPI routes for daily exposure impact, purifier sizing, weekly summaries, and assumptions."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.calculator.formulas import (
    CalcResultStore,
    calc_cigarette_equivalent,
    calc_purifier_suitability,
    calc_time_above_guideline_avoided,
    calc_time_weighted_exposure,
    calc_weekly_impact_score,
    get_calc_store,
)
from app.calculator.models import (
    CalcResult,
    DailyImpactResponse,
    MicroenvironmentSegment,
    WeeklyImpactResponse,
)

router = APIRouter(prefix="/v1/impact", tags=["impact"])
summary_router = APIRouter(prefix="/v1/summary", tags=["summary"])

HOURS_PER_DAY = 24


class WeeklySummaryResponse(BaseModel):
    """Non-sensitive shareable weekly summary (8.5)."""

    week_label: str
    city: str
    actions_completed: int
    actions_total: int
    weekly_score: CalcResult
    uses_default_hours: bool = True
    routine_note: str | None = None
    share_text: str


def _make_day_segments(
    outdoor_pm25: float,
    indoor_pm25: float,
    outdoor_hours: float,
    outdoor_activity: Literal["rest", "light", "exercise"],
) -> list[MicroenvironmentSegment]:
    """Build 24-hour outdoor + indoor microenvironment segment pair."""
    return [
        MicroenvironmentSegment(
            name="outdoor",
            pm25=outdoor_pm25,
            hours=outdoor_hours,
            activity=outdoor_activity,
        ),
        MicroenvironmentSegment(
            name="indoor",
            pm25=indoor_pm25,
            hours=float(HOURS_PER_DAY) - outdoor_hours,
            activity="rest",
        ),
    ]


def _make_hourly_series(
    outdoor_pm25: float, indoor_pm25: float, outdoor_hours: float
) -> list[float]:
    """Expand outdoor/indoor concentrations into a 24-element hourly list."""
    out_count = round(outdoor_hours)
    return [outdoor_pm25] * out_count + [indoor_pm25] * (HOURS_PER_DAY - out_count)


@router.get("/daily", response_model=DailyImpactResponse)
async def get_daily_impact(
    outdoor_pm25: float = Query(default=150.0, ge=0),
    indoor_pm25: float = Query(default=60.0, ge=0),
    outdoor_hours_baseline: float = Query(default=2.0, ge=0, le=24),
    outdoor_hours_plan: float = Query(default=0.5, ge=0, le=24),
) -> DailyImpactResponse:
    """Compute daily exposure (baseline vs plan), cigarette equivalent, and hours avoided."""
    baseline_segs = _make_day_segments(
        outdoor_pm25, indoor_pm25, outdoor_hours_baseline, "exercise"
    )
    plan_segs = _make_day_segments(outdoor_pm25, indoor_pm25, outdoor_hours_plan, "light")

    exp_base = calc_time_weighted_exposure(
        baseline_segs,
        scenario_label="Baseline daily PM2.5 exposure",
        uses_default_hours=True,
    )
    exp_plan = calc_time_weighted_exposure(
        plan_segs,
        scenario_label="Plan daily PM2.5 exposure",
        uses_default_hours=True,
    )
    plan_avg = float(exp_plan.metadata.get("avg_pm25", indoor_pm25))
    cig = calc_cigarette_equivalent(avg_pm25_24h=plan_avg)
    avoided = calc_time_above_guideline_avoided(
        baseline_pm25_hours=_make_hourly_series(outdoor_pm25, indoor_pm25, outdoor_hours_baseline),
        plan_pm25_hours=_make_hourly_series(outdoor_pm25, indoor_pm25, outdoor_hours_plan),
    )

    return DailyImpactResponse(
        exposure_baseline=exp_base,
        exposure_plan=exp_plan,
        cigarette_equivalent=cig,
        hours_above_limit_avoided=avoided,
    )


@summary_router.get("/weekly", response_model=WeeklySummaryResponse)
async def get_weekly_summary(
    city: str = Query(default="Delhi", min_length=1, max_length=80),
    actions_completed: int = Query(default=4, ge=0, le=50),
    actions_total: int = Query(default=7, ge=1, le=50),
    exposure_avoided_ratio: float = Query(default=0.35, ge=0, le=1),
    emissions_saved_ratio: float = Query(default=0.25, ge=0, le=1),
    uses_default_hours: bool = Query(default=True),
) -> WeeklySummaryResponse:
    """Return non-sensitive weekly summary and shareable text (no PII/health fields)."""
    completed = min(actions_completed, actions_total)
    actions_ratio = completed / actions_total
    score = calc_weekly_impact_score(
        exposure_avoided_ratio=exposure_avoided_ratio,
        actions_completed_ratio=actions_ratio,
        emissions_saved_ratio=emissions_saved_ratio,
    )
    score_val = round(score.value or 0.0)
    is_default_or_low = uses_default_hours or score.confidence == "low"
    routine_note = (
        "Estimate based on a default routine, not your actual day." if is_default_or_low else None
    )
    share_text = (
        f"Saans Weekly Summary ({city}): completed {completed}/{actions_total} "
        f"protective steps, weekly score {score_val}/100 (rough estimate)."
    )
    if routine_note:
        share_text = f"{share_text} {routine_note}"
    return WeeklySummaryResponse(
        week_label="This Week",
        city=city,
        actions_completed=completed,
        actions_total=actions_total,
        weekly_score=score,
        uses_default_hours=uses_default_hours,
        routine_note=routine_note,
        share_text=share_text,
    )


@router.get("/weekly", response_model=WeeklyImpactResponse)
async def get_weekly_impact(
    exposure_avoided_ratio: float = Query(default=0.4, ge=0, le=1),
    actions_completed_ratio: float = Query(default=0.5, ge=0, le=1),
    emissions_saved_ratio: float = Query(default=0.3, ge=0, le=1),
) -> WeeklyImpactResponse:
    """Return weekly impact score and sample trend."""
    score = calc_weekly_impact_score(
        exposure_avoided_ratio=exposure_avoided_ratio,
        actions_completed_ratio=actions_completed_ratio,
        emissions_saved_ratio=emissions_saved_ratio,
    )
    return WeeklyImpactResponse(
        weekly_score=score,
        trend=[{"week": "current", "score": score.value}],
    )


@router.get("/purifier", response_model=CalcResult)
async def get_purifier_suitability(
    store: Annotated[CalcResultStore, Depends(get_calc_store)],
    cadr: float = Query(..., ge=0, le=5000),
    room_volume_m3: float = Query(..., gt=0, le=1000),
) -> CalcResult:
    """Evaluate purifier ACH against the AHAM room-size rating basis (not a health claim)."""
    return calc_purifier_suitability(cadr=cadr, room_volume_m3=room_volume_m3, store=store)


@router.get("/calc/{calc_id}", response_model=CalcResult)
async def get_calc_assumptions(
    calc_id: str,
    store: Annotated[CalcResultStore, Depends(get_calc_store)],
) -> CalcResult:
    """Retrieve stored calculation result and assumptions panel data by calc_id."""
    res = store.get(calc_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Calculation '{calc_id}' not found.")
    return res
