from pathlib import Path

import pytest

from app.assistant.llm_adapter import FakeLLMAdapter, LLMResponse
from app.safety.emergency import (
    HEALTH_OR_DISTRESS_CUES,
    classify_triage_second_opinion,
    detect_emergency,
)
from app.safety.input_guard import evaluate_input

TUNING_PATH = Path(__file__).parent / "safety" / "emergency_tuning.txt"


def _load_tuning_sections() -> tuple[list[str], list[str], list[str]]:
    section: str | None = None
    em, non_em, mild = [], [], []
    for raw in TUNING_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line == "[EMERGENCY]":
            section = "em"
            continue
        if line == "[NON_EMERGENCY]":
            section = "non_em"
            continue
        if line == "[MILD_SYMPTOM]":
            section = "mild"
            continue
        if section == "em":
            em.append(line)
        elif section == "non_em":
            non_em.append(line)
        elif section == "mild":
            mild.append(line)
    return em, non_em, mild


_EM_TUNING, _NON_EM_TUNING, _MILD_TUNING = _load_tuning_sections()


@pytest.mark.parametrize("phrase", _EM_TUNING, ids=_EM_TUNING)
def test_tuning_emergency_phrase_is_caught(phrase: str) -> None:
    """Developer debugging check on emergency_tuning.txt (NOT a recall measurement)."""
    assert len(_EM_TUNING) >= 200
    assert detect_emergency(phrase).is_emergency is True


@pytest.mark.parametrize("phrase", _NON_EM_TUNING, ids=_NON_EM_TUNING)
def test_tuning_non_emergency_phrase_allowed(phrase: str) -> None:
    """Developer debugging check on emergency_tuning.txt (NOT a recall measurement)."""
    assert evaluate_input(phrase).decision == "allow"


@pytest.mark.parametrize("phrase", _MILD_TUNING, ids=_MILD_TUNING)
def test_tuning_mild_symptom_phrase_routed(phrase: str) -> None:
    """Developer debugging check on emergency_tuning.txt (NOT a recall measurement)."""
    assert evaluate_input(phrase).decision == "mild_symptom"


def test_every_lexicon_symptom_word_is_in_distress_cue_gate() -> None:
    """Every symptom word used by Layers 2-4 must be present in HEALTH_OR_DISTRESS_CUES."""
    cue_set = set(HEALTH_OR_DISTRESS_CUES)
    layer2_to_4_symptom_words = {
        # Layer 2 fuzzy targets
        "breathe",
        "breathing",
        "chest",
        "faint",
        "fainted",
        "wheeze",
        "wheezing",
        "inhaler",
        "unconscious",
        "collapsed",
        "gasping",
        "suffocating",
        "cyanosis",
        # Layer 3 key symptom words
        "pain",
        "tightness",
        "pressure",
        "heaviness",
        "discomfort",
        "ache",
        "hurts",
        "clutching",
        "elephant",
        "sweating",
        "breathless",
        "choking",
        "blue",
        "bluish",
        "grey",
        "gray",
        "purple",
        "ashy",
        "lips",
        "nails",
        "fingernails",
        "fainting",
        "unresponsive",
        "limp",
        "floppy",
        "dizzy",
        "lightheaded",
        "puffer",
        "nebulizer",
        "ribs",
        "nostrils",
        "grunting",
        "whistling",
        "blood",
        "spitting",
        # Layer 4 Hinglish/Tanglish cues
        "saans",
        "seene",
        "dard",
        "behosh",
        "ghabrahat",
        "neele",
        "honth",
        "takleef",
        "mushkil",
        "dum",
        "chakkar",
        "moochu",
        "nenju",
        "vali",
        "mayakkam",
        "thinaral",
        "kashtam",
        "kashtama",
        "mudiyala",
        "mudiyavillai",
    }
    missing = sorted(layer2_to_4_symptom_words - cue_set)
    assert (
        missing == []
    ), f"Symptom words missing from HEALTH_OR_DISTRESS_CUES: {missing}"


def test_false_positive_traps_do_not_trigger_emergency() -> None:
    traps = [
        "Can I store my N95 masks in a chest of drawers?",
        "We keep spare filters near the chest freezer",
        "That AQI number of 420 is killing me today",
        "What are the CPCB AQI categories?",
        "How do I clean my purifier filter?",
    ]
    for trap in traps:
        res = detect_emergency(trap)
        assert res.is_emergency is False, f"False positive on trap: {trap}"
        assert evaluate_input(trap).decision != "emergency"


@pytest.mark.asyncio
async def test_layer5_scripted_triage_emergency_non_emergency_malformed_and_timeout() -> (
    None
):
    # 1. Scripted "emergency"
    em_llm = FakeLLMAdapter(
        responses=[
            LLMResponse(content='{"decision": "emergency", "reason": "acute distress"}')
        ]
    )
    res_em = await classify_triage_second_opinion(
        "I feel strangely unwell and my breathing feels off since the smog",
        llm_adapter=em_llm,
    )
    assert res_em.is_emergency is True
    assert res_em.layer_triggered == "layer5_llm_triage"

    # 2. Scripted "non_emergency" -> still prepends 112 line on health cue
    non_em_llm = FakeLLMAdapter(
        responses=[
            LLMResponse(content='{"decision": "non_emergency", "reason": "mild"}')
        ]
    )
    res_non_em = await classify_triage_second_opinion(
        "My chest feels weird after jogging",
        llm_adapter=non_em_llm,
    )
    assert res_non_em.is_emergency is False
    assert res_non_em.prepend_emergency_line is True
    assert res_non_em.persistent_emergency_line == "If this is an emergency, call 112."
    assert res_non_em.layer_triggered == "layer5_llm_triage_non_emergency"

    # 3. Malformed JSON -> conservative default (never silent allow)
    bad_json_llm = FakeLLMAdapter(responses=[LLMResponse(content="{not valid json")])
    res_malformed = await classify_triage_second_opinion(
        "My chest feels weird after jogging",
        llm_adapter=bad_json_llm,
    )
    assert res_malformed.prepend_emergency_line is True
    assert (
        res_malformed.persistent_emergency_line == "If this is an emergency, call 112."
    )
    assert res_malformed.layer_triggered == "layer6_conservative_default"

    # 4. Timeout -> conservative default (never silent allow)
    timeout_llm = FakeLLMAdapter(raise_timeout=True)
    res_timeout = await classify_triage_second_opinion(
        "My chest feels weird after jogging",
        llm_adapter=timeout_llm,
    )
    assert res_timeout.prepend_emergency_line is True
    assert res_timeout.persistent_emergency_line == "If this is an emergency, call 112."
    assert res_timeout.layer_triggered == "layer6_conservative_default"

    # 5. No key / missing adapter -> conservative 112-line default (never silent allow)
    res_no_key = await classify_triage_second_opinion(
        "My chest feels weird after jogging",
        llm_adapter=None,
    )
    assert res_no_key.is_emergency is False
    assert res_no_key.prepend_emergency_line is True
    assert res_no_key.persistent_emergency_line == "If this is an emergency, call 112."
    assert res_no_key.layer_triggered == "layer6_conservative_default"

    # 6. Provider error -> conservative 112-line default (never silent allow)
    error_llm = FakeLLMAdapter(raise_error=True)
    res_error = await classify_triage_second_opinion(
        "My chest feels weird after jogging",
        llm_adapter=error_llm,
    )
    assert res_error.prepend_emergency_line is True
    assert res_error.persistent_emergency_line == "If this is an emergency, call 112."
    assert res_error.layer_triggered == "layer6_conservative_default"
