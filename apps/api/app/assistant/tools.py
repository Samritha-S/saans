from typing import Any

from app.air_quality.router import compute_best_worst_windows
from app.air_quality.schemas import ForecastHour
from app.calculator.formulas import (
    CalcResultStore,
    calc_cigarette_equivalent,
    calc_commute_saving,
    calc_indoor_pm,
    calc_purifier_suitability,
    calc_time_above_guideline_avoided,
    calc_time_weighted_exposure,
    get_calc_store,
)
from app.calculator.models import MicroenvironmentSegment

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "calc_exposure",
        "description": "Compute time-weighted PM2.5 exposure across microenvironment segments.",
        "parameters": {
            "type": "object",
            "properties": {
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "pm25": {"type": "number", "minimum": 0},
                            "hours": {"type": "number", "minimum": 0},
                            "activity": {
                                "type": "string",
                                "enum": ["rest", "light", "exercise"],
                            },
                        },
                        "required": ["name", "pm25", "hours"],
                    },
                },
                "scenario_label": {"type": "string"},
            },
            "required": ["segments"],
        },
    },
    {
        "name": "calc_indoor_pm",
        "description": "Estimate steady-state indoor PM2.5 concentration.",
        "parameters": {
            "type": "object",
            "properties": {
                "c_out": {"type": "number", "minimum": 0},
                "windows_open": {"type": "boolean"},
                "cadr": {"type": "number", "minimum": 0},
                "room_volume_m3": {"type": "number", "exclusiveMinimum": 0},
            },
            "required": ["c_out"],
        },
    },
    {
        "name": "calc_purifier_suitability",
        "description": "Check purifier ACH against AHAM room-size rating basis.",
        "parameters": {
            "type": "object",
            "properties": {
                "cadr": {"type": "number", "minimum": 0},
                "room_volume_m3": {"type": "number", "exclusiveMinimum": 0},
            },
            "required": ["cadr", "room_volume_m3"],
        },
    },
    {
        "name": "calc_cigarette_equivalent",
        "description": "Compute illustrative 24h cigarette equivalent.",
        "parameters": {
            "type": "object",
            "properties": {"avg_pm25_24h": {"type": "number", "minimum": 0}},
            "required": ["avg_pm25_24h"],
        },
    },
    {
        "name": "calc_time_above_guideline",
        "description": "Compute hours avoided above WHO guideline and Indian NAAQS standard.",
        "parameters": {
            "type": "object",
            "properties": {
                "baseline_pm25_hours": {"type": "array", "items": {"type": "number"}},
                "plan_pm25_hours": {"type": "array", "items": {"type": "number"}},
            },
            "required": ["baseline_pm25_hours", "plan_pm25_hours"],
        },
    },
    {
        "name": "calc_commute_saving",
        "description": "Compute CO2 saved (kg CO2) from switching commute modes.",
        "parameters": {
            "type": "object",
            "properties": {
                "mode_from": {
                    "type": "string",
                    "enum": ["petrol_car", "diesel_car", "two_wheeler", "bus", "metro"],
                },
                "mode_to": {
                    "type": "string",
                    "enum": ["bus", "metro", "cycling", "walking"],
                },
                "distance_km": {"type": "number", "minimum": 0},
                "trips": {"type": "integer", "minimum": 0},
            },
            "required": ["mode_from", "mode_to", "distance_km"],
        },
    },
]


class ToolExecutor:
    """Executes strict-schema calculator and forecast tools for the LLM."""

    def __init__(
        self,
        *,
        store: CalcResultStore | None = None,
        forecast_hours: list[ForecastHour] | None = None,
    ) -> None:
        self.store = store or get_calc_store()
        self.forecast_hours = forecast_hours or []

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "calc_exposure":
            segs = [
                MicroenvironmentSegment.model_validate(s) for s in arguments["segments"]
            ]
            res = calc_time_weighted_exposure(
                segs,
                scenario_label=str(
                    arguments.get("scenario_label", "Time-weighted PM2.5 exposure")
                ),
                store=self.store,
            )
            return res.model_dump()

        if name == "calc_indoor_pm":
            res = calc_indoor_pm(
                c_out=float(arguments["c_out"]),
                windows_open=bool(arguments.get("windows_open", False)),
                cadr=float(arguments.get("cadr", 0.0)),
                room_volume_m3=float(arguments.get("room_volume_m3", 40.0)),
                store=self.store,
            )
            return res.model_dump()

        if name == "calc_purifier_suitability":
            res = calc_purifier_suitability(
                cadr=float(arguments["cadr"]),
                room_volume_m3=float(arguments["room_volume_m3"]),
                store=self.store,
            )
            return res.model_dump()

        if name == "calc_cigarette_equivalent":
            res = calc_cigarette_equivalent(
                avg_pm25_24h=float(arguments["avg_pm25_24h"]),
                store=self.store,
            )
            return res.model_dump()

        if name == "calc_time_above_guideline":
            res = calc_time_above_guideline_avoided(
                baseline_pm25_hours=[
                    float(x) for x in arguments["baseline_pm25_hours"]
                ],
                plan_pm25_hours=[float(x) for x in arguments["plan_pm25_hours"]],
                store=self.store,
            )
            return res.model_dump()

        if name == "calc_commute_saving":
            res = calc_commute_saving(
                mode_from=arguments["mode_from"],
                mode_to=arguments["mode_to"],
                distance_km=float(arguments["distance_km"]),
                trips=int(arguments.get("trips", 1)),
                store=self.store,
            )
            return res.model_dump()

        if name == "get_forecast_window":
            best, worst = compute_best_worst_windows(self.forecast_hours)
            return {
                "best_window": best.model_dump(mode="json") if best else None,
                "worst_window": worst.model_dump(mode="json") if worst else None,
            }

        raise ValueError(f"Unknown tool: {name}")
