import pytest

from app.assistant.llm_adapter import (
    FakeLLMAdapter,
    LLMMessage,
    LLMResponse,
    TokenBudgetExceededError,
    TokenBudgetTracker,
)
from app.assistant.prompts import PROMPT_VERSION, load_prompt, render_answer_with_calcs
from app.assistant.tools import TOOL_DEFINITIONS, ToolExecutor
from app.calculator.formulas import CalcResultStore
from app.planner.rule_engine import DailyPlanContext, generate_candidate_actions


@pytest.mark.asyncio
async def test_fake_llm_adapter_generate_stream_and_timeout() -> None:
    adapter = FakeLLMAdapter(
        responses=[LLMResponse(content="Hello family", input_tokens=10, output_tokens=5)]
    )
    resp = await adapter.generate([LLMMessage(role="user", content="Hi")])
    assert resp.content == "Hello family"

    stream_adapter = FakeLLMAdapter(responses=[LLMResponse(content="one two")])
    chunks = [c async for c in stream_adapter.stream([LLMMessage(role="user", content="Hi")])]
    assert "".join(chunks).strip() == "one two"

    timeout_adapter = FakeLLMAdapter(raise_timeout=True)
    with pytest.raises(TimeoutError):
        await timeout_adapter.generate([LLMMessage(role="user", content="Hi")], timeout_seconds=1.0)


def test_token_budget_tracker_enforces_daily_limit() -> None:
    tracker = TokenBudgetTracker(daily_limit=100)
    tracker.check_and_consume("u1", 80)
    assert tracker.remaining("u1") == 20
    with pytest.raises(TokenBudgetExceededError):
        tracker.check_and_consume("u1", 30)


def test_tool_executor_and_calc_placeholder_substitution() -> None:
    assert len(TOOL_DEFINITIONS) >= 6
    store = CalcResultStore()
    executor = ToolExecutor(store=store)

    out = executor.execute(
        "calc_indoor_pm",
        {"c_out": 200.0, "windows_open": False, "cadr": 120.0, "room_volume_m3": 40.0},
    )
    calc_id = out["calc_id"]
    rendered = render_answer_with_calcs(
        f"Estimated indoor PM2.5 is {{{{calc:{calc_id}}}}}.", store=store
    )
    assert f"{out['value']} ug/m3" in rendered


def test_prompt_assets_load_with_language() -> None:
    assert PROMPT_VERSION == "2026.11.1"
    chat_prompt = load_prompt("system_chat", language="en")
    assert "AirWise" in chat_prompt
    assert "Reply in en" in chat_prompt


def test_rule_engine_prioritizes_sensitive_and_checks_city_feasibility() -> None:
    store = CalcResultStore()
    ctx = DailyPlanContext(
        aqi=220,
        outdoor_pm25=110.0,
        sensitivity_level="elevated",
        has_child=True,
        commute_modes=("two_wheeler",),
        has_purifier=False,
        city="Salem",
    )
    version, actions = generate_candidate_actions(ctx, store=store)
    assert version == "2026.11.1"
    assert 1 <= len(actions) <= 8
    rule_ids = [a.rule_id for a in actions]
    assert "move_exercise_indoors_sensitive" in rule_ids
    assert "school_run_mask_or_car" in rule_ids
    assert "run_purifier" not in rule_ids
    # Salem has no metro -> suggests bus/carpool instead of metro
    commute_action = next(a for a in actions if a.rule_id == "commute_shift_metro_or_bus")
    assert "bus" in commute_action.title.lower()
    assert "metro" not in commute_action.title.lower()
    assert commute_action.why_calc_id is not None


def test_planner_tailors_to_elderly_cooking_fuel_budget_and_community() -> None:
    ctx = DailyPlanContext(
        aqi=180,
        outdoor_pm25=85.0,
        sensitivity_level="elevated",
        has_elderly=True,
        cooking_fuel="biomass",
        has_purifier=False,
        budget_band="low",
        city="Delhi",
    )
    _, actions = generate_candidate_actions(ctx)
    by_id = {a.rule_id: a for a in actions}
    assert "elderly_pace_indoors" in by_id
    assert "diy_gap_seal_low_budget" in by_id
    assert "clean_cooking_switch_or_vent" in by_id
    assert "solid fuel" in by_id["clean_cooking_switch_or_vent"].title.lower()
    assert "community_clean_window_and_no_burn" in by_id
