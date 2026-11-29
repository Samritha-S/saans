"""FastAPI routes for generating today's personalized plan and updating action statuses."""

import asyncio
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import httpx
import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.air_quality.geocoding import GeoLocation, lookup_location
from app.air_quality.ingestion import AirQualityService
from app.air_quality.router import compute_best_worst_windows, get_air_quality_service
from app.auth.jwt import get_current_user_id
from app.calculator.formulas import CalcResultStore, get_calc_store
from app.planner.repository import (
    ActionStatus,
    InMemoryPlanRepository,
    PlanRepository,
    StoredPlan,
    StoredPlanAction,
    new_action_id,
    new_plan_id,
)
from app.planner.rule_engine import DailyPlanContext, generate_candidate_actions

router = APIRouter(prefix="/v1/plan", tags=["plan"])
logger = structlog.get_logger(__name__)

DEFAULT_PLAN_AQI = 200
DEFAULT_PLAN_PM25 = 90.0
DEFAULT_BEST_WINDOW = "13:00-15:00"
DEFAULT_WORST_WINDOW = "06:00-08:00"


class PlanActionOut(BaseModel):
    """Single daily plan action with Impact Calculator reference and assumptions."""

    id: str
    rule_id: str
    time_slot: str
    title: str
    category: str
    status: ActionStatus
    why_calc_id: str | None = None
    why_value: float | None = None
    why_unit: str | None = None
    why_label: str | None = None
    why_confidence: str | None = None
    why_assumptions: list[str] = []


class DailyPlanOut(BaseModel):
    """Response for GET /v1/plan/today."""

    plan_id: str
    date: str
    city: str
    aqi: int
    rules_version: str
    actions: list[PlanActionOut]


class UpdateActionStatusIn(BaseModel):
    """Body for POST /v1/plan/actions/{id}."""

    status: ActionStatus


@lru_cache
def get_shared_plan_repo() -> InMemoryPlanRepository:
    """Return shared in-memory PlanRepository."""
    return InMemoryPlanRepository()


def _hydrate_action(action: StoredPlanAction, store: CalcResultStore) -> PlanActionOut:
    """Attach stored Impact Calculator metadata to a persisted plan action."""
    calc = store.get(action.why_calc_id) if action.why_calc_id else None
    return PlanActionOut(
        id=action.id,
        rule_id=action.rule_id,
        time_slot=action.time_slot,
        title=action.title,
        category=action.category,
        status=action.status,
        why_calc_id=action.why_calc_id,
        why_value=calc.value if calc else None,
        why_unit=calc.unit if calc else None,
        why_label=calc.label if calc else None,
        why_confidence=calc.confidence if calc else None,
        why_assumptions=calc.assumptions if calc else [],
    )


def _to_daily_plan_out(plan: StoredPlan, aqi: int, store: CalcResultStore) -> DailyPlanOut:
    """Serialize a StoredPlan and current AQI into DailyPlanOut."""
    return DailyPlanOut(
        plan_id=plan.plan_id,
        date=plan.plan_date.isoformat(),
        city=plan.city,
        aqi=aqi,
        rules_version=plan.rules_version,
        actions=[_hydrate_action(a, store) for a in plan.actions],
    )


async def _fetch_air_and_windows(
    geo: GeoLocation, air_service: AirQualityService
) -> tuple[int, float, str, str]:
    """Fetch current AQI, PM2.5, and best/worst forecast window strings with safe fallback."""
    aqi = DEFAULT_PLAN_AQI
    outdoor_pm25 = DEFAULT_PLAN_PM25
    best_win_str = DEFAULT_BEST_WINDOW
    worst_win_str = DEFAULT_WORST_WINDOW
    try:
        current, hours = await asyncio.gather(
            air_service.get_current_air(geo.lat, geo.lon, geo.cell_id),
            air_service.get_forecast(geo.lat, geo.lon, geo.cell_id, hours=48),
        )
        if current.reading.aqi is not None:
            aqi = current.reading.aqi
        if current.reading.pm25 is not None:
            outdoor_pm25 = current.reading.pm25
        best, worst = compute_best_worst_windows(hours)
        if best:
            best_win_str = f"{best.start.strftime('%H:%M')}-{best.end.strftime('%H:%M')}"
        if worst:
            worst_win_str = f"{worst.start.strftime('%H:%M')}-{worst.end.strftime('%H:%M')}"
    except (RuntimeError, TimeoutError, httpx.HTTPError, ValueError) as exc:
        logger.warning("planner_air_quality_fallback", city=geo.city, error=str(exc))
    return aqi, outdoor_pm25, best_win_str, worst_win_str


def _build_plan_from_context(
    ctx: DailyPlanContext, user_key: str, today: datetime, store: CalcResultStore
) -> StoredPlan:
    """Run rule engine and construct a StoredPlan for today."""
    rules_version, candidates = generate_candidate_actions(ctx, store=store)
    return StoredPlan(
        plan_id=new_plan_id(),
        user_key=user_key,
        plan_date=today.date(),
        city=ctx.city,
        rules_version=rules_version,
        actions=[
            StoredPlanAction(
                id=new_action_id(),
                rule_id=c.rule_id,
                time_slot=c.time_slot,
                title=c.title,
                category=c.category,
                why_calc_id=c.why_calc_id,
            )
            for c in candidates
        ],
    )


class PlanQueryIn:
    """Dependency grouping query parameters for GET /v1/plan/today."""

    def __init__(
        self,
        city: str = Query(default="Delhi"),
        sensitivity_level: str = Query(default="general"),
        has_child: bool = Query(default=False),
        has_elderly: bool = Query(default=False),
        has_purifier: bool = Query(default=False),
        commute_mode: str = Query(default="two_wheeler"),
        cooking_fuel: str = Query(default="lpg"),
        budget_band: str = Query(default="low"),
    ) -> None:
        """Bind query parameters for today's plan request."""
        self.city = city
        self.sensitivity_level = sensitivity_level
        self.has_child = has_child
        self.has_elderly = has_elderly
        self.has_purifier = has_purifier
        self.commute_mode = commute_mode
        self.cooking_fuel = cooking_fuel
        self.budget_band = budget_band

    def user_key(self, user_id: UUID) -> str:
        """Build composite cache key for user and household preferences."""
        return (
            f"user:{user_id}:{self.sensitivity_level}:{self.has_child}:{self.has_elderly}:"
            f"{self.has_purifier}:{self.commute_mode}:{self.cooking_fuel}:{self.budget_band}"
        )


@router.get("/today", response_model=DailyPlanOut)
async def get_today_plan(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    repo: Annotated[PlanRepository, Depends(get_shared_plan_repo)],
    store: Annotated[CalcResultStore, Depends(get_calc_store)],
    params: Annotated[PlanQueryIn, Depends()],
) -> DailyPlanOut:
    """Return today's personalized daily plan from the deterministic rule engine."""
    now = datetime.now(UTC)
    user_key = params.user_key(user_id)
    geo = lookup_location(params.city)
    if geo is None:
        raise HTTPException(status_code=404, detail=f"City not found: {params.city}")

    aqi, outdoor_pm25, best_win, worst_win = await _fetch_air_and_windows(geo, air_service)
    existing = repo.get_plan(user_key, now.date(), geo.city)
    if existing is not None:
        return _to_daily_plan_out(existing, aqi, store)

    ctx = DailyPlanContext(
        aqi=aqi,
        outdoor_pm25=outdoor_pm25,
        best_window=best_win,
        worst_window=worst_win,
        sensitivity_level=params.sensitivity_level,
        has_child=params.has_child,
        has_elderly=params.has_elderly,
        commute_modes=(params.commute_mode,) if params.commute_mode else (),
        cooking_fuel=params.cooking_fuel,
        has_purifier=params.has_purifier,
        budget_band=params.budget_band,
        city=geo.city,
    )
    plan = repo.save_plan(_build_plan_from_context(ctx, user_key, now, store))
    return _to_daily_plan_out(plan, aqi, store)


@router.post("/actions/{action_id}", response_model=PlanActionOut)
async def update_plan_action_status(
    action_id: str,
    payload: UpdateActionStatusIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repo: Annotated[PlanRepository, Depends(get_shared_plan_repo)],
    store: Annotated[CalcResultStore, Depends(get_calc_store)],
) -> PlanActionOut:
    """Mark a plan action as done, skipped, or pending (enforces owner)."""
    owner = repo.get_action_owner(action_id)
    if owner is not None and not owner.startswith(f"user:{user_id}:"):
        raise HTTPException(status_code=403, detail="Not authorized to modify this plan action.")
    updated = repo.update_action_status(action_id, payload.status)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Plan action '{action_id}' not found.")
    return _hydrate_action(updated, store)
