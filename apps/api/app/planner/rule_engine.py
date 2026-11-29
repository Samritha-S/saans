"""Deterministic YAML rule engine for generating daily protective and low-emission actions."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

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
MAX_DAILY_ACTIONS = 8
METRO_CITIES = ("delhi", "lucknow")
SOLID_FUELS = ("biomass", "kerosene", "coal")
MOTORIZED_MODES: dict[str, Literal["petrol_car", "diesel_car", "two_wheeler"]] = {
    "petrol_car": "petrol_car",
    "diesel_car": "diesel_car",
    "two_wheeler": "two_wheeler",
}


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
    """Load and cache versioned planner rules from rules.yaml."""
    raw: dict[str, Any] = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    return str(raw["version"]), list(raw["rules"])


def _rule_matches_context(rule: dict[str, Any], ctx: DailyPlanContext) -> bool:
    """Return True if all preconditions on a planner rule match DailyPlanContext."""
    is_sensitive = ctx.sensitivity_level == "elevated"
    checks = (
        ctx.aqi >= int(rule.get("min_aqi", 0)),
        not (rule.get("requires_sensitive") and not is_sensitive),
        not (rule.get("requires_child") and not ctx.has_child),
        not (rule.get("requires_elderly") and not ctx.has_elderly),
        not (rule.get("requires_purifier") and not ctx.has_purifier),
        not (rule.get("requires_no_purifier") and ctx.has_purifier),
    )
    if not all(checks):
        return False

    req_budgets = rule.get("requires_budget_bands")
    if req_budgets and ctx.budget_band not in req_budgets:
        return False

    req_modes = rule.get("requires_commute_modes")
    if req_modes and not any(m in req_modes for m in ctx.commute_modes):
        return False

    return not (rule["id"] == "clean_cooking_switch_or_vent" and ctx.cooking_fuel == "electric")


def _resolve_rule_title_and_calc(
    rule: dict[str, Any],
    ctx: DailyPlanContext,
    *,
    plan_exp_id: str,
    indoor_res_id: str,
    calc_store: CalcResultStore,
) -> tuple[str, str]:
    """Customize action title and attach the relevant Impact Calculator calc_id."""
    title = str(rule["title"])
    why_id = plan_exp_id
    rule_id = str(rule["id"])

    if rule_id == "clean_cooking_switch_or_vent" and ctx.cooking_fuel in SOLID_FUELS:
        title = (
            "Cook with cross-ventilation and consider switching from solid fuel "
            "to LPG or electric induction"
        )
    elif rule_id == "commute_shift_metro_or_bus":
        target_mode: Literal["metro", "bus"] = (
            "metro" if ctx.city.lower() in METRO_CITIES else "bus"
        )
        if target_mode == "bus":
            title = "Switch commute to bus or carpool to cut emissions and exposure"
        mode_from = MOTORIZED_MODES.get(ctx.commute_modes[0])
        if mode_from is not None:
            comm_res = calc_commute_saving(
                mode_from=mode_from,
                mode_to=target_mode,
                distance_km=10.0,
                trips=2,
                store=calc_store,
            )
            why_id = comm_res.calc_id
    elif rule["category"] in ("indoor", "ventilation"):
        why_id = indoor_res_id

    return title, why_id


def _precompute_plan_calcs(ctx: DailyPlanContext, calc_store: CalcResultStore) -> tuple[str, str]:
    """Precompute indoor PM2.5 and daily exposure calc_ids for plan action rationale."""
    indoor_res = calc_indoor_pm(
        c_out=ctx.outdoor_pm25,
        windows_open=False,
        cadr=ctx.purifier_cadr if ctx.has_purifier else 0.0,
        room_volume_m3=ctx.room_volume_m3,
        store=calc_store,
    )
    indoor_pm = indoor_res.value if indoor_res.value is not None else ctx.outdoor_pm25 * 0.6
    plan_exp = calc_time_weighted_exposure(
        [
            MicroenvironmentSegment(
                name="outdoor", pm25=ctx.outdoor_pm25, hours=0.5, activity="light"
            ),
            MicroenvironmentSegment(name="indoor", pm25=indoor_pm, hours=23.5, activity="rest"),
        ],
        store=calc_store,
    )
    return plan_exp.calc_id, indoor_res.calc_id


def generate_candidate_actions(
    ctx: DailyPlanContext,
    *,
    store: CalcResultStore | None = None,
) -> tuple[str, list[PlanActionCandidate]]:
    """Evaluate YAML rules against DailyPlanContext and attach Impact Calculator calc_ids."""
    rules_version, rules = load_rules()
    calc_store = store or get_calc_store()
    plan_exp_id, indoor_res_id = _precompute_plan_calcs(ctx, calc_store)

    candidates: list[PlanActionCandidate] = []
    for rule in rules:
        if not _rule_matches_context(rule, ctx):
            continue
        title, why_id = _resolve_rule_title_and_calc(
            rule,
            ctx,
            plan_exp_id=plan_exp_id,
            indoor_res_id=indoor_res_id,
            calc_store=calc_store,
        )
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
    return rules_version, candidates[:MAX_DAILY_ACTIONS]
