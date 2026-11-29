from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.calculator.formulas import (
    CalcResultStore,
    calc_commute_saving,
    calc_indoor_pm,
    calc_time_weighted_exposure,
    get_calc_store,
)
from app.calculator.models import MicroenvironmentSegment

RULES_PATH = Path(__file__).with_name("rules.yaml")


@dataclass(frozen=True)
class PlanActionCandidate:
    """Deterministic daily plan action candidate with calculator why_ref."""

    rule_id: str
    priority: int
    category: str
    time_slot: str
    title: str
    why_calc_id: str | None = None


@dataclass(frozen=True)
class DailyPlanContext:
    """Minimal inputs needed by the deterministic rule engine."""

    aqi: int
    outdoor_pm25: float
    best_window: str = "13:00-15:00"
    worst_window: str = "06:00-08:00"
    sensitivity_level: str = "general"
    has_child: bool = False
    has_elderly: bool = False
    commute_modes: tuple[str, ...] = ()
    cooking_fuel: str = "lpg"
    has_purifier: bool = False
    purifier_cadr: float = 0.0
    room_volume_m3: float = 40.0
    budget_band: str = "low"
    city: str = "Delhi"


@lru_cache
def load_rules() -> tuple[str, list[dict[str, Any]]]:
    raw: dict[str, Any] = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    return str(raw["version"]), list(raw["rules"])


def generate_candidate_actions(
    ctx: DailyPlanContext,
    *,
    store: CalcResultStore | None = None,
) -> tuple[str, list[PlanActionCandidate]]:
    """Evaluate YAML rules against DailyPlanContext and attach Impact Calculator calc_ids."""
    rules_version, rules = load_rules()
    calc_store = store or get_calc_store()
    is_sensitive = ctx.sensitivity_level == "elevated"

    # Precompute reusable calculator results for "Why this matters"
    indoor_res = calc_indoor_pm(
        c_out=ctx.outdoor_pm25,
        windows_open=False,
        cadr=ctx.purifier_cadr if ctx.has_purifier else 0.0,
        room_volume_m3=ctx.room_volume_m3,
        store=calc_store,
    )
    indoor_pm = (
        indoor_res.value if indoor_res.value is not None else ctx.outdoor_pm25 * 0.6
    )
    plan_exp = calc_time_weighted_exposure(
        [
            MicroenvironmentSegment(
                name="outdoor", pm25=ctx.outdoor_pm25, hours=0.5, activity="light"
            ),
            MicroenvironmentSegment(
                name="indoor", pm25=indoor_pm, hours=23.5, activity="rest"
            ),
        ],
        store=calc_store,
    )

    candidates: list[PlanActionCandidate] = []
    for rule in rules:
        if ctx.aqi < int(rule.get("min_aqi", 0)):
            continue
        if rule.get("requires_sensitive") and not is_sensitive:
            continue
        if rule.get("requires_child") and not ctx.has_child:
            continue
        if rule.get("requires_elderly") and not ctx.has_elderly:
            continue
        if rule.get("requires_purifier") and not ctx.has_purifier:
            continue
        if rule.get("requires_no_purifier") and ctx.has_purifier:
            continue

        req_budgets = rule.get("requires_budget_bands")
        if req_budgets and ctx.budget_band not in req_budgets:
            continue

        req_modes = rule.get("requires_commute_modes")
        if req_modes and not any(m in req_modes for m in ctx.commute_modes):
            continue

        # Feasibility check: don't suggest metro in cities without a metro (e.g. Salem) (R9.2)
        title = str(rule["title"])
        why_id = plan_exp.calc_id
        if rule["id"] == "clean_cooking_switch_or_vent":
            if ctx.cooking_fuel in ("biomass", "kerosene", "coal"):
                title = (
                    "Cook with cross-ventilation and consider switching from solid fuel "
                    "to LPG or electric induction"
                )
            elif ctx.cooking_fuel == "electric":
                continue
        if rule["id"] == "commute_shift_metro_or_bus":
            target_mode = "metro" if ctx.city.lower() in ("delhi", "lucknow") else "bus"
            if target_mode == "bus":
                title = "Switch commute to bus or carpool to cut emissions and exposure"
            first_mode = ctx.commute_modes[0]
            if first_mode in ("petrol_car", "diesel_car", "two_wheeler"):
                comm_res = calc_commute_saving(
                    mode_from=first_mode,  # type: ignore[arg-type]
                    mode_to=target_mode,  # type: ignore[arg-type]
                    distance_km=10.0,
                    trips=2,
                    store=calc_store,
                )
                why_id = comm_res.calc_id
        elif rule["category"] == "indoor" or rule["category"] == "ventilation":
            why_id = indoor_res.calc_id

        slot = (
            str(rule["time_slot"])
            .replace("{best_window}", ctx.best_window)
            .replace("{worst_window}", ctx.worst_window)
        )
        candidates.append(
            PlanActionCandidate(
                rule_id=str(rule["id"]),
                priority=int(rule["priority"]),
                category=str(rule["category"]),
                time_slot=slot,
                title=title,
                why_calc_id=why_id,
            )
        )

    candidates.sort(key=lambda c: c.priority)
    return rules_version, candidates[:8]
