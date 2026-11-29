"""Deterministic Impact Calculator formulas and in-memory CalcResultStore."""

import hashlib
import json
from collections.abc import Sequence
from typing import Any, Literal

from app.calculator.constants import ConstantEntry, load_constants
from app.calculator.models import CalcResult, ConfidenceLevel, MicroenvironmentSegment

MINUTES_PER_HOUR = 60.0
PERCENT_SCALE = 100.0


class CalcResultStore:
    """In-memory store for calc_results (persisted by calc_id for assumptions drawers)."""

    def __init__(self) -> None:
        """Initialize empty calc_id -> CalcResult map."""
        self._items: dict[str, CalcResult] = {}

    def save(self, result: CalcResult) -> CalcResult:
        """Store and return a CalcResult by its calc_id."""
        self._items[result.calc_id] = result
        return result

    def get(self, calc_id: str) -> CalcResult | None:
        """Look up a stored CalcResult by calc_id."""
        return self._items.get(calc_id)

    def as_display_mapping(self) -> dict[str, str]:
        """Return calc_id -> display string ('value unit' or label) for placeholder rendering."""
        return {
            cid: (res.label if res.value is None else f"{res.value} {res.unit}")
            for cid, res in self._items.items()
        }


_DEFAULT_STORE = CalcResultStore()


def get_calc_store() -> CalcResultStore:
    """Return the singleton CalcResultStore."""
    return _DEFAULT_STORE


def _make_calc_id(kind: str, inputs: dict[str, Any], version: str) -> str:
    """Create a deterministic 12-char SHA-256 calc_id from kind, inputs, and constants version."""
    payload = json.dumps({"kind": kind, "inputs": inputs, "v": version}, sort_keys=True)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return f"c_{digest}"


def _derive_confidence_and_assumptions(
    assumptions: list[str],
    used_constants: Sequence[ConstantEntry],
    *,
    has_missing_or_default_inputs: bool,
    stale_data: bool,
) -> tuple[ConfidenceLevel, list[str]]:
    """Derive confidence level and append constant provenance and unverified warnings."""
    unverified = [c.key for c in used_constants if c.type != "product_choice" and not c.verified]
    final_assumptions = [
        *assumptions,
        *(f"{c.key}={c.value} {c.unit} ({c.source})" for c in used_constants),
    ]
    if stale_data or unverified:
        if unverified:
            final_assumptions.append(
                f"Low confidence: unverified constants used ({', '.join(unverified)})."
            )
        return "low", final_assumptions
    if has_missing_or_default_inputs:
        return "medium", final_assumptions
    return "high", final_assumptions


def _finalize_result(
    *,
    kind: str,
    value: float | None,
    unit: str,
    label: str,
    inputs: dict[str, Any],
    assumptions: list[str],
    used_constants: Sequence[ConstantEntry],
    has_missing_or_default_inputs: bool = False,
    stale_data: bool = False,
    metadata: dict[str, Any] | None = None,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Build, store, and return a CalcResult with confidence capping and provenance."""
    registry = load_constants()
    confidence, final_assumptions = _derive_confidence_and_assumptions(
        assumptions,
        used_constants,
        has_missing_or_default_inputs=has_missing_or_default_inputs,
        stale_data=stale_data,
    )
    calc_id = _make_calc_id(kind, inputs, registry.version)
    result = CalcResult(
        value=round(value, 2) if value is not None else None,
        unit=unit,
        label=label,
        confidence=confidence,
        inputs=inputs,
        assumptions=final_assumptions,
        constants_version=registry.version,
        calc_id=calc_id,
        metadata=metadata or {},
    )
    (store or _DEFAULT_STORE).save(result)
    return result


def calc_time_weighted_exposure(
    segments: Sequence[MicroenvironmentSegment],
    *,
    scenario_label: str = "Time-weighted PM2.5 exposure",
    stale_data: bool = False,
    uses_default_hours: bool = False,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute time-weighted PM2.5 exposure (ug*h/m3) and inhaled dose."""
    reg = load_constants()
    vr_map = {act: reg.get(f"vr_{act}") for act in ("rest", "light", "exercise")}
    total_exposure = sum(s.pm25 * s.hours for s in segments)
    total_hours = sum(s.hours for s in segments)
    avg_pm25 = total_exposure / total_hours if total_hours > 0 else 0.0
    total_dose = sum(s.pm25 * s.hours * vr_map[s.activity].value for s in segments)

    extra_assumptions = [f"Total duration {round(total_hours, 2)} h"]
    if uses_default_hours:
        extra_assumptions.append("Hours spent outdoors/indoors are default, not your routine.")

    return _finalize_result(
        kind="exposure",
        value=total_exposure,
        unit="ug*h/m3",
        label=scenario_label,
        inputs={"segments": [s.model_dump() for s in segments]},
        assumptions=extra_assumptions,
        used_constants=[vr_map[s.activity] for s in segments],
        has_missing_or_default_inputs=uses_default_hours,
        stale_data=stale_data or uses_default_hours,
        metadata={
            "avg_pm25": round(avg_pm25, 2),
            "inhaled_dose_ug": round(total_dose, 2),
            "uses_default_hours": uses_default_hours,
        },
        store=store,
    )


def _resolve_ach(ach: float | None, windows_open: bool) -> tuple[float, list[ConstantEntry], bool]:
    """Resolve explicit or default air-change rate (ACH) and used constants."""
    reg = load_constants()
    p_const = reg.get("indoor_penetration_factor")
    k_const = reg.get("indoor_deposition_rate")
    ach_const = reg.get("ach_windows_open" if windows_open else "ach_windows_closed")
    if ach is None:
        return ach_const.value, [p_const, k_const, ach_const], True
    if ach < 0:
        raise ValueError("ach must be >= 0.")
    return ach, [p_const, k_const], False


def calc_indoor_pm(
    *,
    c_out: float,
    windows_open: bool = False,
    ach: float | None = None,
    cadr: float = 0.0,
    room_volume_m3: float = 40.0,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Steady-state indoor PM2.5 mass-balance: C_in = (P * a * C_out) / (a + k + CADR/V)."""
    if c_out < 0 or cadr < 0 or room_volume_m3 <= 0:
        raise ValueError("c_out and cadr must be >= 0; room_volume_m3 must be > 0.")

    a_val, used, used_default = _resolve_ach(ach, windows_open)
    p_val, k_val = used[0].value, used[1].value
    denom = a_val + k_val + (cadr / room_volume_m3)
    c_in = (p_val * a_val * c_out) / denom if denom > 0 else 0.0

    return _finalize_result(
        kind="indoor_pm",
        value=c_in,
        unit="ug/m3",
        label="Estimated indoor PM2.5 concentration",
        inputs={
            "c_out": c_out,
            "windows_open": windows_open,
            "ach": a_val,
            "cadr": cadr,
            "room_volume_m3": room_volume_m3,
        },
        assumptions=["Estimated steady-state indoor concentration (no indoor sensor)."],
        used_constants=used,
        has_missing_or_default_inputs=used_default,
        store=store,
    )


def calc_purifier_suitability(
    *,
    cadr: float,
    room_volume_m3: float,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute purifier ACH = CADR / V against the AHAM room-size rating basis."""
    if cadr < 0 or room_volume_m3 <= 0:
        raise ValueError("cadr must be >= 0 and room_volume_m3 must be > 0.")

    reg = load_constants()
    target = reg.get("purifier_target_ach")
    ach_purifier = cadr / room_volume_m3
    meets_basis = ach_purifier >= target.value
    label = (
        "meets AHAM room-size rating basis" if meets_basis else "below AHAM room-size rating basis"
    )

    return _finalize_result(
        kind="purifier_suitability",
        value=ach_purifier,
        unit="ACH",
        label=label,
        inputs={"cadr": cadr, "room_volume_m3": room_volume_m3},
        assumptions=[
            f"AHAM room-size rating basis is {target.value} ACH "
            "(manufacturer rating, not a health threshold)."
        ],
        used_constants=[target],
        metadata={"meets_aham_basis": meets_basis},
        store=store,
    )


def calc_cigarette_equivalent(
    *,
    avg_pm25_24h: float,
    stale_data: bool = False,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute illustrative cigarette equivalence (avg_pm25_24h / 22)."""
    if avg_pm25_24h < 0:
        raise ValueError("avg_pm25_24h must be >= 0.")

    reg = load_constants()
    cig_const = reg.get("berkeley_earth_cig_pm25")
    cig_eq = avg_pm25_24h / cig_const.value

    return _finalize_result(
        kind="cigarette_equivalent",
        value=cig_eq,
        unit="cigarettes",
        label="Illustrative cigarette equivalent (not a clinical measure)",
        inputs={"avg_pm25_24h": avg_pm25_24h},
        assumptions=["Illustrative rule of thumb, not a clinical measure."],
        used_constants=[cig_const],
        stale_data=stale_data,
        store=store,
    )


def _hours_exceeded(series: Sequence[float], threshold: float) -> int:
    """Count hours in series strictly above threshold."""
    return sum(1 for v in series if v > threshold)


def calc_time_above_guideline_avoided(
    *,
    baseline_pm25_hours: Sequence[float],
    plan_pm25_hours: Sequence[float],
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute hours avoided above the WHO 24-hour guideline level and Indian 24-hour standard."""
    reg = load_constants()
    who, india = reg.get("who_pm25_24h_guideline"), reg.get("india_naaqs_pm25_24h")
    who_base, who_plan = _hours_exceeded(baseline_pm25_hours, who.value), _hours_exceeded(
        plan_pm25_hours, who.value
    )
    india_base, india_plan = _hours_exceeded(baseline_pm25_hours, india.value), _hours_exceeded(
        plan_pm25_hours, india.value
    )
    who_avoided, india_avoided = max(0, who_base - who_plan), max(0, india_base - india_plan)

    return _finalize_result(
        kind="time_above_guideline",
        value=float(who_avoided),
        unit="hours",
        label="hours above the WHO 24-hour guideline level",
        inputs={
            "who_baseline_hours_above": who_base,
            "who_plan_hours_above": who_plan,
            "india_baseline_hours_above": india_base,
            "india_plan_hours_above": india_plan,
        },
        assumptions=[
            f"WHO 24-hour guideline level: {who.value} {who.unit}",
            f"Indian 24-hour standard (CPCB NAAQS): {india.value} {india.unit}",
        ],
        used_constants=[who, india],
        metadata={
            "who_hours_avoided": who_avoided,
            "who_label": "hours above the WHO 24-hour guideline level",
            "india_hours_avoided": india_avoided,
            "india_label": "hours above the Indian 24-hour standard",
        },
        store=store,
    )


def calc_mask_effective_pm(
    *,
    ambient_pm25: float,
    mask_type: Literal["n95", "surgical", "cloth"] = "n95",
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute effective inhaled PM2.5 concentration: C * (1 - filtration * fit_factor)."""
    if ambient_pm25 < 0:
        raise ValueError("ambient_pm25 must be >= 0.")

    reg = load_constants()
    filt = reg.get(f"mask_{mask_type}_filtration")
    fit = reg.get(f"mask_{mask_type}_fit_factor")
    effective = ambient_pm25 * (1.0 - filt.value * fit.value)

    return _finalize_result(
        kind="mask_effective_pm",
        value=effective,
        unit="ug/m3",
        label=f"Effective PM2.5 with {mask_type.upper()} mask",
        inputs={"ambient_pm25": ambient_pm25, "mask_type": mask_type},
        assumptions=["Poorly fitted masks provide substantially less protection."],
        used_constants=[filt, fit],
        store=store,
    )


def calc_commute_saving(
    *,
    mode_from: Literal["petrol_car", "diesel_car", "two_wheeler", "bus", "metro"],
    mode_to: Literal["bus", "metro", "cycling", "walking"],
    distance_km: float,
    trips: int = 1,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute CO2 emissions saved (kg CO2) from switching commute modes."""
    if distance_km < 0 or trips < 0:
        raise ValueError("distance_km and trips must be >= 0.")

    reg = load_constants()
    ef_from = reg.get(f"ef_co2_{mode_from}")
    ef_to = reg.get(f"ef_co2_{mode_to}")
    delta_co2 = max(0.0, distance_km * trips * (ef_from.value - ef_to.value))

    return _finalize_result(
        kind="commute_saving",
        value=delta_co2,
        unit="kg_co2",
        label=f"CO2 saved switching from {mode_from} to {mode_to}",
        inputs={
            "mode_from": mode_from,
            "mode_to": mode_to,
            "distance_km": distance_km,
            "trips": trips,
        },
        assumptions=["PM emission factors omitted where not verified."],
        used_constants=[ef_from, ef_to],
        store=store,
    )


def calc_cooking_switch(
    *,
    fuel_from: Literal["biomass", "lpg"],
    fuel_to: Literal["lpg", "induction"],
    cooking_minutes: float,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Estimate indoor PM2.5 exposure reduction (ug*h/m3) from switching cooking fuel."""
    if cooking_minutes < 0:
        raise ValueError("cooking_minutes must be >= 0.")

    reg = load_constants()
    pm_from, pm_to = reg.get(f"cooking_pm_{fuel_from}"), reg.get(f"cooking_pm_{fuel_to}")
    inputs = {"fuel_from": fuel_from, "fuel_to": fuel_to, "cooking_minutes": cooking_minutes}
    if not pm_from.verified or not pm_to.verified:
        return _finalize_result(
            kind="cooking_switch",
            value=None,
            unit="",
            label="insufficient verified data",
            inputs=inputs,
            assumptions=[
                "Blocked: cooking_pm_* constants are unverified; no numeric estimate returned."
            ],
            used_constants=[pm_from, pm_to],
            metadata={"blocked": True},
            store=store,
        )

    delta_exposure = max(0.0, (pm_from.value - pm_to.value) * (cooking_minutes / MINUTES_PER_HOUR))
    return _finalize_result(
        kind="cooking_switch",
        value=delta_exposure,
        unit="ug*h/m3",
        label=f"Indoor PM2.5 exposure avoided switching {fuel_from} to {fuel_to}",
        inputs=inputs,
        assumptions=["Assumes standard kitchen mixing during active cooking."],
        used_constants=[pm_from, pm_to],
        store=store,
    )


def calc_weekly_impact_score(
    *,
    exposure_avoided_ratio: float,
    actions_completed_ratio: float,
    emissions_saved_ratio: float,
    store: CalcResultStore | None = None,
) -> CalcResult:
    """Compute weekly engagement & impact score (0-100)."""
    reg = load_constants()
    w_exp = reg.get("weekly_score_weight_exposure")
    w_act = reg.get("weekly_score_weight_actions")
    w_emi = reg.get("weekly_score_weight_emissions")

    e_ratio = max(0.0, min(1.0, exposure_avoided_ratio))
    a_ratio = max(0.0, min(1.0, actions_completed_ratio))
    m_ratio = max(0.0, min(1.0, emissions_saved_ratio))
    score = PERCENT_SCALE * (w_exp.value * e_ratio + w_act.value * a_ratio + w_emi.value * m_ratio)

    return _finalize_result(
        kind="weekly_score",
        value=score,
        unit="score_0_100",
        label="Weekly Saans impact score (engagement aid)",
        inputs={
            "exposure_avoided_ratio": e_ratio,
            "actions_completed_ratio": a_ratio,
            "emissions_saved_ratio": m_ratio,
        },
        assumptions=["Engagement and feedback aid; ratios clamped to [0, 1]."],
        used_constants=[w_exp, w_act, w_emi],
        store=store,
    )
