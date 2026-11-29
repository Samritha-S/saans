import asyncio
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.air_quality.geocoding import lookup_location
from app.air_quality.ingestion import AirQualityService
from app.air_quality.router import compute_best_worst_windows, get_air_quality_service
from app.assistant.llm_adapter import FakeLLMAdapter, LLMMessage, LLMResponse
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


async def _optional_rewrite_titles(titles: list[str]) -> list[str]:
    """Optional LLM rewrite using FakeLLMAdapter; falls back to rule titles on error."""
    adapter = FakeLLMAdapter(
        responses=[LLMResponse(content="\n".join(titles))],
    )
    try:
        resp = await adapter.generate([LLMMessage(role="user", content="\n".join(titles))])
        rewritten = [line.strip() for line in resp.content.splitlines() if line.strip()]
        if len(rewritten) == len(titles):
            return rewritten
    except Exception:  # noqa: BLE001
        pass
    return titles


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


@router.get("/today", response_model=DailyPlanOut)
async def get_today_plan(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    repo: Annotated[PlanRepository, Depends(get_shared_plan_repo)],
    store: Annotated[CalcResultStore, Depends(get_calc_store)],
    city: str = Query(default="Delhi"),
    sensitivity_level: str = Query(default="general"),
    has_child: bool = Query(default=False),
    has_elderly: bool = Query(default=False),
    has_purifier: bool = Query(default=False),
    commute_mode: str = Query(default="two_wheeler"),
    cooking_fuel: str = Query(default="lpg"),
    budget_band: str = Query(default="low"),
) -> DailyPlanOut:
    """Return today's personalized daily plan from the deterministic rule engine."""
    today = datetime.now(UTC).date()
    user_key = (
        f"user:{user_id}:{sensitivity_level}:{has_child}:{has_elderly}:"
        f"{has_purifier}:{commute_mode}:{cooking_fuel}:{budget_band}"
    )

    geo = lookup_location(city)
    if geo is None:
        raise HTTPException(status_code=404, detail=f"City not found: {city}")

    aqi = 200
    outdoor_pm25 = 90.0
    best_win_str = "13:00-15:00"
    worst_win_str = "06:00-08:00"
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
    except Exception as exc:  # noqa: BLE001
        logger.warning("planner_air_quality_fallback", city=geo.city, error=str(exc))

    existing = repo.get_plan(user_key, today, geo.city)
    if existing is not None:
        return DailyPlanOut(
            plan_id=existing.plan_id,
            date=existing.plan_date.isoformat(),
            city=existing.city,
            aqi=aqi,
            rules_version=existing.rules_version,
            actions=[_hydrate_action(a, store) for a in existing.actions],
        )

    ctx = DailyPlanContext(
        aqi=aqi,
        outdoor_pm25=outdoor_pm25,
        best_window=best_win_str,
        worst_window=worst_win_str,
        sensitivity_level=sensitivity_level,
        has_child=has_child,
        has_elderly=has_elderly,
        commute_modes=(commute_mode,) if commute_mode else (),
        cooking_fuel=cooking_fuel,
        has_purifier=has_purifier,
        budget_band=budget_band,
        city=geo.city,
    )
    rules_version, candidates = generate_candidate_actions(ctx, store=store)
    titles = await _optional_rewrite_titles([c.title for c in candidates])

    stored_actions = [
        StoredPlanAction(
            id=new_action_id(),
            rule_id=c.rule_id,
            time_slot=c.time_slot,
            title=title,
            category=c.category,
            why_calc_id=c.why_calc_id,
        )
        for c, title in zip(candidates, titles, strict=True)
    ]
    plan = StoredPlan(
        plan_id=new_plan_id(),
        user_key=user_key,
        plan_date=today,
        city=geo.city,
        rules_version=rules_version,
        actions=stored_actions,
    )
    repo.save_plan(plan)

    return DailyPlanOut(
        plan_id=plan.plan_id,
        date=plan.plan_date.isoformat(),
        city=plan.city,
        aqi=aqi,
        rules_version=plan.rules_version,
        actions=[_hydrate_action(a, store) for a in plan.actions],
    )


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
