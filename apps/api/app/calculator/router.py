from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.calculator.formulas import (
    CalcResultStore,
    calc_cigarette_equivalent,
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


@router.get("/daily", response_model=DailyImpactResponse)
async def get_daily_impact(
    outdoor_pm25: float = Query(default=150.0, ge=0),
    indoor_pm25: float = Query(default=60.0, ge=0),
    outdoor_hours_baseline: float = Query(default=2.0, ge=0, le=24),
    outdoor_hours_plan: float = Query(default=0.5, ge=0, le=24),
) -> DailyImpactResponse:
    """Compute daily exposure (baseline vs plan), cigarette equivalent, and hours avoided."""
    baseline_segs = [
        MicroenvironmentSegment(
            name="outdoor", pm25=outdoor_pm25, hours=outdoor_hours_baseline, activity="exercise"
        ),
        MicroenvironmentSegment(
            name="indoor", pm25=indoor_pm25, hours=24.0 - outdoor_hours_baseline, activity="rest"
        ),
    ]
    plan_segs = [
        MicroenvironmentSegment(
            name="outdoor", pm25=outdoor_pm25, hours=outdoor_hours_plan, activity="light"
        ),
        MicroenvironmentSegment(
            name="indoor", pm25=indoor_pm25, hours=24.0 - outdoor_hours_plan, activity="rest"
        ),
    ]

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

    # Approximate hourly series for baseline vs plan
    base_hours = [outdoor_pm25] * round(outdoor_hours_baseline) + [indoor_pm25] * (
        24 - round(outdoor_hours_baseline)
    )
    plan_hours = [outdoor_pm25] * round(outdoor_hours_plan) + [indoor_pm25] * (
        24 - round(outdoor_hours_plan)
    )
    avoided = calc_time_above_guideline_avoided(
        baseline_pm25_hours=base_hours, plan_pm25_hours=plan_hours
    )

    return DailyImpactResponse(
        exposure_baseline=exp_base,
        exposure_plan=exp_plan,
        cigarette_equivalent=cig,
        hours_above_limit_avoided=avoided,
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
