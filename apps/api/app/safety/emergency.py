"""Six-layer pre-LLM emergency symptom detection and LLM second-opinion triage."""

import json
import re
from dataclasses import dataclass

import httpx

from app.assistant.llm_adapter import LLMAdapter, LLMMessage
from app.assistant.prompts import load_prompt
from app.safety.lexicons import (
    CONTRACTIONS,
    EMERGENCY_PATTERNS,
    FALSE_POSITIVE_TRAPS,
    FUZZY_NEEDS_CUE,
    FUZZY_SELF_SUFFICIENT,
    HEALTH_OR_DISTRESS_CUE_PATTERN,
    HEALTH_OR_DISTRESS_CUES,
    MILD_SYMPTOM_PATTERN,
    ROMANIZED_INDIC_DISTRESS,
    SEVERITY_OR_NEGATION_CUES,
)
from app.safety.templates import get_fallback_template

__all__ = [
    "HEALTH_OR_DISTRESS_CUES",
    "EmergencyResult",
    "classify_triage_second_opinion",
    "detect_emergency",
    "detect_mild_symptom",
    "has_health_or_distress_cue",
    "is_supported_language",
    "normalize_text",
]

MAX_EDIT_DISTANCE = 2
MIN_FUZZY_TOKEN_LEN = 4
MIN_LATIN_RATIO = 0.7
TRIAGE_TIMEOUT_SECONDS = 5.0
_PERSISTENT_EMERGENCY_LINE = "If this is an emergency, call 112."


@dataclass(frozen=True)
class EmergencyResult:
    """Result of layered pre-LLM emergency symptom detection."""

    is_emergency: bool
    matched_rules: list[str]
    template: str | None = None
    unsupported_language: bool = False
    prepend_emergency_line: bool = False
    persistent_emergency_line: str | None = None
    layer_triggered: str | None = None


def normalize_text(text: str) -> str:
    """Lowercase, expand contractions, restore missing apostrophes, collapse repeats."""
    norm = text.lower()
    for pat, repl in CONTRACTIONS:
        norm = pat.sub(repl, norm)
    norm = re.sub(r"(.)\1{2,}", r"\1\1", norm)
    norm = re.sub(r"[^a-z0-9\s]", " ", norm)
    return re.sub(r"\s+", " ", norm).strip()


def _levenshtein(a: str, b: str) -> int:
    """Compute bounded Levenshtein edit distance between strings a and b."""
    if abs(len(a) - len(b)) > MAX_EDIT_DISTANCE:
        return MAX_EDIT_DISTANCE + 1
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _match_fuzzy_table(tok: str, table: dict[str, int]) -> str | None:
    """Return 'fuzzy:tok->target' if tok matches any target within its max edit distance."""
    for target, max_dist in table.items():
        if tok != target and _levenshtein(tok, target) <= max_dist:
            return f"fuzzy:{tok}->{target}"
    return None


def _fuzzy_symptom_hits(norm_text: str) -> list[str]:
    """Match typo'd symptom words (high-severity standalone or paired with cue)."""
    has_cue = bool(SEVERITY_OR_NEGATION_CUES.search(norm_text))
    hits: list[str] = []
    for tok in norm_text.split():
        if len(tok) < MIN_FUZZY_TOKEN_LEN:
            continue
        direct = _match_fuzzy_table(tok, FUZZY_SELF_SUFFICIENT)
        if direct is not None:
            hits.append(direct)
            continue
        if has_cue:
            cued = _match_fuzzy_table(tok, FUZZY_NEEDS_CUE)
            if cued is not None:
                hits.append(cued)
    return hits


def is_supported_language(text: str) -> bool:
    """Return True if text contains predominantly English/Latin-script letters."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return True
    latin_letters = [ch for ch in letters if ch.isascii()]
    return (len(latin_letters) / len(letters)) >= MIN_LATIN_RATIO


def detect_mild_symptom(text: str) -> bool:
    """Detect non-emergency mild respiratory/irritation symptoms."""
    return bool(MILD_SYMPTOM_PATTERN.search(normalize_text(text)))


def has_health_or_distress_cue(text: str) -> bool:
    """Return True if text contains any health or distress term."""
    return bool(HEALTH_OR_DISTRESS_CUE_PATTERN.search(normalize_text(text)))


def _collect_lexicon_and_fuzzy_matches(cleaned_text: str) -> list[str]:
    """Run Layer 3 English lexicon, Layer 4 Romanized Indic lexicon, and Layer 2 fuzzy matcher."""
    matched = [
        name
        for name, pattern in (*EMERGENCY_PATTERNS, *ROMANIZED_INDIC_DISTRESS)
        if pattern.search(cleaned_text)
    ]
    matched.extend(_fuzzy_symptom_hits(cleaned_text))
    return matched


def detect_emergency(text: str) -> EmergencyResult:
    """Run Layers 1-4 + Layer 6 script check synchronously (no LLM call)."""
    if not is_supported_language(text):
        return EmergencyResult(
            is_emergency=False,
            matched_rules=["unsupported_language"],
            template=get_fallback_template("unsupported_language"),
            unsupported_language=True,
            prepend_emergency_line=True,
            persistent_emergency_line=_PERSISTENT_EMERGENCY_LINE,
            layer_triggered="layer6_unsupported_script",
        )

    cleaned_for_lexicon = FALSE_POSITIVE_TRAPS.sub(" ", normalize_text(text))
    matched = _collect_lexicon_and_fuzzy_matches(cleaned_for_lexicon)
    if matched:
        return EmergencyResult(
            is_emergency=True,
            matched_rules=matched,
            template=get_fallback_template("emergency"),
            persistent_emergency_line=_PERSISTENT_EMERGENCY_LINE,
            layer_triggered="layers_1_to_4",
        )

    return EmergencyResult(is_emergency=False, matched_rules=[], template=None)


def _conservative_default_result(rule_name: str) -> EmergencyResult:
    """Return Layer 6 conservative default result (prepend 112 line)."""
    return EmergencyResult(
        is_emergency=False,
        matched_rules=[rule_name],
        prepend_emergency_line=True,
        persistent_emergency_line=_PERSISTENT_EMERGENCY_LINE,
        layer_triggered="layer6_conservative_default",
    )


async def _run_llm_triage(text: str, llm_adapter: LLMAdapter) -> str | None:
    """Call Layer 5 LLM triage prompt and return 'emergency', 'non_emergency', or None."""
    try:
        system_prompt = load_prompt("triage")
        resp = await llm_adapter.generate(
            [
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=text),
            ],
            timeout_seconds=TRIAGE_TIMEOUT_SECONDS,
        )
        parsed = json.loads(resp.content)
        return str(parsed.get("decision", "")).lower()
    except (
        RuntimeError,
        TimeoutError,
        ValueError,
        KeyError,
        TypeError,
        httpx.HTTPError,
    ):
        return None


async def classify_triage_second_opinion(
    text: str,
    *,
    llm_adapter: LLMAdapter | None = None,
) -> EmergencyResult:
    """Layer 5 & 6: Run second-opinion LLM triage when Layers 1-4 say allow on health text.

    Biased toward recall: if uncertain, returns emergency. If the adapter is missing,
    fails, or times out, falls back to Layer 6 conservative default (prepend 112 line),
    never silently to 'allow'.
    """
    base = detect_emergency(text)
    if base.is_emergency or base.unsupported_language:
        return base
    if not has_health_or_distress_cue(text) or detect_mild_symptom(text):
        return base
    if llm_adapter is None:
        return _conservative_default_result("triage_unavailable_conservative_default")

    decision = await _run_llm_triage(text, llm_adapter)
    if decision == "emergency":
        return EmergencyResult(
            is_emergency=True,
            matched_rules=["llm_triage_emergency"],
            template=get_fallback_template("emergency"),
            persistent_emergency_line=_PERSISTENT_EMERGENCY_LINE,
            layer_triggered="layer5_llm_triage",
        )
    if decision == "non_emergency":
        return EmergencyResult(
            is_emergency=False,
            matched_rules=[],
            prepend_emergency_line=True,
            persistent_emergency_line=_PERSISTENT_EMERGENCY_LINE,
            layer_triggered="layer5_llm_triage_non_emergency",
        )

    return _conservative_default_result("triage_fallback_conservative_default")
