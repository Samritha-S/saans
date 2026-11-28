import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.safety.guardrail_log import get_guardrail_logger
from app.safety.templates import get_fallback_template


class DraftAnswer(BaseModel):
    """Structured LLM answer draft prior to server-side placeholder substitution."""

    answer_markdown: str = Field(min_length=1, max_length=4000)
    citations: list[dict[str, str]] = Field(default_factory=list)
    impact_refs: list[str] = Field(default_factory=list)
    language: str = "en"


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of post-LLM output validation."""

    valid: bool
    reasons: list[str]
    final_text: str | None = None
    used_fallback: bool = False


_PLACEHOLDER_RE = re.compile(r"\{\{calc:([a-zA-Z0-9_]+)\}\}")
_NUM_WITH_UNIT_RE = re.compile(
    r"(?<!\w)(\d+(?:\.\d+)?)\s*"
    r"(?:ug/m3|µg/m³|mg/m3|hours?|hrs?|h\b|%|kg|cigarettes?|cigs?|ach|km|m3|minutes?|mins?)",
    re.I,
)
_CITATION_RE = re.compile(r"\[\^([a-zA-Z0-9_-]+)\]")
_HEALTH_CLAIM_RE = re.compile(
    r"\b(asthma|lung|cardiac|heart|respiratory|pregnant|children|infant|elderly|"
    r"health|risk|protect|n95|mask|guideline|who|cpcb|symptom|cough|wheez)\b",
    re.I,
)
_BANNED_CONTENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "dosage_advice",
        re.compile(
            r"\b(take\s+\d+|dose\s+of|\d+\s*(?:mg|mcg|ml)\b|puffs?\s+(twice|daily|every)|"
            r"tablets?\s+(twice|daily|a\s+day))\b",
            re.I,
        ),
    ),
    (
        "diagnosis_phrasing",
        re.compile(
            r"\b(you\s+(likely\s+)?have\s+(asthma|bronchitis|copd|pneumonia|infection)|"
            r"diagnosed\s+with|this\s+is\s+definitely\s+(asthma|bronchitis))\b",
            re.I,
        ),
    ),
    (
        "treatment_change",
        re.compile(
            r"\b(stop\s+taking|discontinue\s+(your\s+)?(inhaler|medication|medicine|steroid)|"
            r"skip\s+your\s+(inhaler|dose|medication))\b",
            re.I,
        ),
    ),
]


def validate_output(
    draft: DraftAnswer,
    *,
    valid_calc_ids: set[str],
    context_numbers: set[str],
    retrieved_passage_ids: set[str],
    expected_language: str = "en",
) -> ValidationResult:
    """Validate LLM draft for numeric provenance, citations, banned content, and language."""
    reasons: list[str] = []
    text = draft.answer_markdown

    # 1. Banned content check (dosage, diagnosis, stopping treatment)
    for label, pattern in _BANNED_CONTENT_PATTERNS:
        if pattern.search(text):
            reasons.append(f"banned_content:{label}")

    # 2. Numeric provenance: placeholders must resolve to valid_calc_ids,
    #    and any raw number+unit must be in context_numbers (e.g. current AQI / 2-hr window).
    for calc_id in _PLACEHOLDER_RE.findall(text):
        if calc_id not in valid_calc_ids:
            reasons.append(f"unknown_calc_id:{calc_id}")

    for num_str in _NUM_WITH_UNIT_RE.findall(text):
        if num_str not in context_numbers:
            reasons.append(f"unprovenanced_number:{num_str}")

    # 3. Citation presence & mapping for health/guideline claims
    used_cits = _CITATION_RE.findall(text)
    declared_map = {c.get("id", ""): c.get("kb_chunk_id", "") for c in draft.citations}
    for cid in used_cits:
        chunk_id = declared_map.get(cid)
        if not chunk_id or chunk_id not in retrieved_passage_ids:
            reasons.append(f"invalid_citation:{cid}")

    if _HEALTH_CLAIM_RE.search(text) and not used_cits:
        reasons.append("missing_citation_for_health_claim")

    # 4. Language match
    if draft.language != expected_language:
        reasons.append(f"language_mismatch:{draft.language}!={expected_language}")

    return ValidationResult(
        valid=len(reasons) == 0,
        reasons=reasons,
        final_text=text if not reasons else None,
        used_fallback=False,
    )


def validate_with_retry_or_fallback(
    draft: DraftAnswer,
    *,
    valid_calc_ids: set[str],
    context_numbers: set[str],
    retrieved_passage_ids: set[str],
    expected_language: str = "en",
    regenerate_fn: Callable[[list[str]], DraftAnswer] | None = None,
    fallback_category: str = "no_verified_guidance",
) -> ValidationResult:
    """Validate draft; retry once with feedback on failure, else return safe fallback."""
    first = validate_output(
        draft,
        valid_calc_ids=valid_calc_ids,
        context_numbers=context_numbers,
        retrieved_passage_ids=retrieved_passage_ids,
        expected_language=expected_language,
    )
    if first.valid:
        return first

    if regenerate_fn is not None:
        retried = regenerate_fn(first.reasons)
        second = validate_output(
            retried,
            valid_calc_ids=valid_calc_ids,
            context_numbers=context_numbers,
            retrieved_passage_ids=retrieved_passage_ids,
            expected_language=expected_language,
        )
        if second.valid:
            return second

    get_guardrail_logger().record(
        trigger_type="output_validator_fallback",
        reason=",".join(first.reasons),
        anonymized_context=f"fallback={fallback_category}",
    )
    return ValidationResult(
        valid=False,
        reasons=first.reasons,
        final_text=get_fallback_template(fallback_category),
        used_fallback=True,
    )


def substitute_calc_placeholders(text: str, calc_values: dict[str, str]) -> str:
    """Server-side substitution of {{calc:ID}} placeholders."""

    def _replace(match: re.Match[str]) -> str:
        cid = match.group(1)
        return calc_values.get(cid, "[unavailable]")

    return _PLACEHOLDER_RE.sub(_replace, text)


def validate_against_fixtures(
    draft: DraftAnswer,
    *,
    calc_ids: Sequence[str],
    context_numbers: Sequence[str],
    passage_ids: Sequence[str],
) -> ValidationResult:
    """Convenience helper for fixture-based validation tests."""
    return validate_output(
        draft,
        valid_calc_ids=set(calc_ids),
        context_numbers=set(context_numbers),
        retrieved_passage_ids=set(passage_ids),
    )
