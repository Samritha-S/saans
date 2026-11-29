import random

from fastapi.testclient import TestClient

from app.calculator.constants import load_constants
from app.calculator.formulas import (
    CalcResultStore,
    calc_cigarette_equivalent,
    calc_commute_saving,
    calc_cooking_switch,
    calc_indoor_pm,
    calc_mask_effective_pm,
    calc_purifier_suitability,
    calc_time_above_guideline_avoided,
    calc_time_weighted_exposure,
    calc_weekly_impact_score,
)
from app.calculator.models import MicroenvironmentSegment
from app.main import create_app


def test_constants_registry_has_required_metadata_and_uniform_vehicle_units() -> None:
    reg = load_constants()
    assert reg.version == "2026.11.3"
    for key, entry in reg.entries.items():
        assert entry.source
        assert entry.unit
        assert entry.type in ("measured_literature", "product_choice", "definitional")
        assert isinstance(entry.verified, bool)
        if entry.verified:
            assert entry.source_url
            assert entry.verified_on == "2026-11-28"
        if key.startswith("ef_co2_"):
            assert entry.unit == "kg_co2/pkm"


def test_purifier_suitability_uses_aham_rating_basis_label() -> None:
    purifier = calc_purifier_suitability(cadr=240.0, room_volume_m3=40.0)
    assert purifier.value == 6.0
    assert purifier.label == "meets AHAM room-size rating basis"
    assert purifier.metadata["meets_aham_basis"] is True
    assert any("not a health threshold" in a.lower() for a in purifier.assumptions)

    undersized = calc_purifier_suitability(cadr=100.0, room_volume_m3=40.0)
    assert undersized.label == "below AHAM room-size rating basis"
    assert undersized.metadata["meets_aham_basis"] is False


def test_unverified_constant_never_reports_confidence_above_low() -> None:
    indoor = calc_indoor_pm(
        c_out=200.0, windows_open=False, cadr=0.0, room_volume_m3=40.0
    )
    assert indoor.confidence == "low"
    assert any("unverified constants used" in a.lower() for a in indoor.assumptions)

    mask = calc_mask_effective_pm(ambient_pm25=100.0, mask_type="n95")
    assert mask.confidence == "low"
    assert mask.value == 43.0  # 100 * (1 - 0.95 * 0.60)

    commute = calc_commute_saving(
        mode_from="two_wheeler", mode_to="walking", distance_km=10.0, trips=2
    )
    assert commute.value == 0.86  # 10 * 2 * 0.043
    assert commute.confidence == "low"

    cig = calc_cigarette_equivalent(avg_pm25_24h=44.0)
    assert cig.value == 2.0
    assert cig.confidence == "low"


def test_product_choice_constants_excluded_from_unverified_count_and_capping() -> None:
    reg = load_constants()
    assert "weekly_score_weight_exposure" not in reg.unverified_factual_keys()

    score = calc_weekly_impact_score(
        exposure_avoided_ratio=0.8,
        actions_completed_ratio=0.5,
        emissions_saved_ratio=0.5,
    )
    assert score.value == 65.0
    assert score.confidence == "high"


def test_cooking_switch_blocked_until_constants_verified() -> None:
    cooking = calc_cooking_switch(
        fuel_from="biomass", fuel_to="induction", cooking_minutes=60.0
    )
    assert cooking.value is None
    assert cooking.label == "insufficient verified data"
    assert cooking.confidence == "low"
    assert cooking.metadata.get("blocked") is True


def test_time_above_guideline_reports_who_and_india_standards_without_unsafe() -> None:
    avoided = calc_time_above_guideline_avoided(
        baseline_pm25_hours=[80.0, 40.0, 10.0],
        plan_pm25_hours=[50.0, 14.0, 10.0],
    )
    assert avoided.label == "hours above the WHO 24-hour guideline level"
    assert avoided.value == 1.0  # baseline: 2 > 15; plan: 1 > 15
    assert avoided.metadata["who_hours_avoided"] == 1
    assert (
        avoided.metadata["india_hours_avoided"] == 1
    )  # baseline: 1 > 60; plan: 0 > 60
    assert avoided.metadata["india_label"] == "hours above the Indian 24-hour standard"
    assert "unsafe" not in str(avoided.model_dump()).lower()


def test_hand_computed_indoor_mass_balance() -> None:
    # P=0.8, a=0.5, k=0.2, C_out=100, CADR=120, V=40 -> CADR/V=3.0
    # C_in = (0.8 * 0.5 * 100) / (0.5 + 0.2 + 3.0) = 40 / 3.7 = 10.81
    indoor = calc_indoor_pm(c_out=100.0, ach=0.5, cadr=120.0, room_volume_m3=40.0)
    assert indoor.value == 10.81


def test_property_determinism_and_non_negativity() -> None:
    rng = random.Random(42)
    store = CalcResultStore()
    for _ in range(50):
        c_out = rng.uniform(0.0, 500.0)
        cadr = rng.uniform(0.0, 600.0)
        vol = rng.uniform(15.0, 120.0)
        r1 = calc_indoor_pm(c_out=c_out, cadr=cadr, room_volume_m3=vol, store=store)
        r2 = calc_indoor_pm(c_out=c_out, cadr=cadr, room_volume_m3=vol, store=store)
        assert r1.value == r2.value
        assert r1.calc_id == r2.calc_id
        assert r1.value is not None and r1.value >= 0.0


def test_property_more_cadr_never_raises_indoor_pm() -> None:
    rng = random.Random(99)
    for _ in range(50):
        c_out = rng.uniform(10.0, 400.0)
        vol = rng.uniform(20.0, 100.0)
        cadr_low = rng.uniform(0.0, 200.0)
        cadr_high = cadr_low + rng.uniform(0.0, 400.0)
        r_low = calc_indoor_pm(c_out=c_out, cadr=cadr_low, room_volume_m3=vol)
        r_high = calc_indoor_pm(c_out=c_out, cadr=cadr_high, room_volume_m3=vol)
        assert r_low.value is not None and r_high.value is not None
        assert r_high.value <= r_low.value


def test_property_protective_plan_exposure_never_exceeds_baseline() -> None:
    rng = random.Random(7)
    for _ in range(50):
        c_out = rng.uniform(50.0, 400.0)
        c_in = rng.uniform(10.0, c_out)
        t_out_base = rng.uniform(1.0, 6.0)
        t_out_plan = rng.uniform(0.0, t_out_base)

        base = calc_time_weighted_exposure(
            [
                MicroenvironmentSegment(
                    name="out", pm25=c_out, hours=t_out_base, activity="exercise"
                ),
                MicroenvironmentSegment(
                    name="in", pm25=c_in, hours=24.0 - t_out_base, activity="rest"
                ),
            ]
        )
        plan = calc_time_weighted_exposure(
            [
                MicroenvironmentSegment(
                    name="out", pm25=c_out, hours=t_out_plan, activity="light"
                ),
                MicroenvironmentSegment(
                    name="in", pm25=c_in, hours=24.0 - t_out_plan, activity="rest"
                ),
            ]
        )
        assert plan.value is not None and base.value is not None
        assert plan.value <= base.value


def test_impact_endpoints_and_assumptions_lookup() -> None:
    client = TestClient(create_app())

    daily = client.get(
        "/v1/impact/daily"
        "?outdoor_pm25=200&indoor_pm25=50&outdoor_hours_baseline=2&outdoor_hours_plan=0.5"
    )
    assert daily.status_code == 200
    body = daily.json()
    calc_id = body["exposure_plan"]["calc_id"]
    assert body["exposure_plan"]["value"] < body["exposure_baseline"]["value"]

    assumptions = client.get(f"/v1/impact/calc/{calc_id}")
    assert assumptions.status_code == 200
    assert assumptions.json()["calc_id"] == calc_id

    weekly = client.get("/v1/impact/weekly")
    assert weekly.status_code == 200
    assert weekly.json()["weekly_score"]["confidence"] == "high"


def test_default_hours_marked_in_assumptions_and_low_confidence() -> None:
    client = TestClient(create_app())
    res = client.get("/v1/impact/daily")
    assert res.status_code == 200
    body = res.json()
    for key in ("exposure_baseline", "exposure_plan"):
        assert body[key]["confidence"] == "low"
        assert any(
            "default, not your routine" in a.lower() for a in body[key]["assumptions"]
        )


def test_weekly_summary_endpoint_excludes_sensitive_profile_data() -> None:
    client = TestClient(create_app())
    res = client.get(
        "/v1/summary/weekly?city=Delhi&actions_completed=4&actions_total=7"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["city"] == "Delhi"
    assert body["actions_completed"] == 4
    assert body["actions_total"] == 7
    assert "Saans Weekly Summary (Delhi)" in body["share_text"]
    assert (
        "Estimate based on a default routine, not your actual day" in body["share_text"]
    )
    assert (
        body["routine_note"]
        == "Estimate based on a default routine, not your actual day."
    )
    serialized = str(body).lower()
    for forbidden in (
        "respiratory",
        "pregnant",
        "cardiac",
        "token",
        "secret",
        "unsafe",
        "lat",
        "lon",
    ):
        assert forbidden not in serialized
