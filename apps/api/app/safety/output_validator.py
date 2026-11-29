import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from app.safety.guardrail_log import get_guardrail_logger
from app.safety.templates import get_fallback_template


class StructuredSentence(BaseModel):
    """Single sentence returned by structured LLM output with supporting chunk IDs."""

    text: str = Field(min_length=1, max_length=1200)
    kb_chunk_ids: list[str] = Field(default_factory=list)


class StructuredDraftResponse(BaseModel):
    """Structured Gemini JSON output mapping each sentence to its retrieved KB chunk IDs."""

    sentences: list[StructuredSentence] = Field(min_length=1, max_length=20)
    impact_refs: list[str] = Field(default_factory=list)
    language: str = "en"


DRAFT_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "sentences": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "text": {"type": "STRING"},
                    "kb_chunk_ids": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                },
                "required": ["text", "kb_chunk_ids"],
            },
        },
        "impact_refs": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "language": {"type": "STRING"},
    },
    "required": ["sentences", "language"],
}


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
_CITATION_RE = re.compile(r"\[\^([a-zA-Z0-9_-]+)\]|\[((?:c\d+|\d+|[a-z0-9_]+_c\d+))\]")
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


def _resolve_citation_token(
    raw_id: str,
    declared_map: dict[str, str],
    retrieved_passage_ids: set[str],
) -> tuple[str | None, str | None]:
    """Resolve [^c1], [^1], [c1], [1], or [chunk_id] to (canonical_id, kb_chunk_id)."""
    if raw_id in declared_map:
        chunk_id = declared_map[raw_id]
        if chunk_id and chunk_id in retrieved_passage_ids:
            return raw_id, chunk_id
        return None, None
    if raw_id.isdigit():
        mapped = f"c{raw_id}"
        chunk_id = declared_map.get(mapped, "")
        if chunk_id and chunk_id in retrieved_passage_ids:
            return mapped, chunk_id
        return None, None
    if raw_id in retrieved_passage_ids:
        canonical = next((k for k, v in declared_map.items() if v == raw_id), raw_id)
        return canonical, raw_id
    return None, None


def _extract_citation_ids(text: str) -> list[str]:
    return [m.group(1) or m.group(2) for m in _CITATION_RE.finditer(text)]


_EXPOSURE_CONTEXT_RE = re.compile(r"\bexposure\b", re.I)


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def _normalize_citations(
    text: str,
    declared_map: dict[str, str],
    retrieved_passage_ids: set[str],
) -> str:
    def _repl(match: re.Match[str]) -> str:
        raw_id = match.group(1) or match.group(2)
        canonical, _ = _resolve_citation_token(
            raw_id, declared_map, retrieved_passage_ids
        )
        return f"[^{canonical}]" if canonical else match.group(0)

    return _CITATION_RE.sub(_repl, text)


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

    # A calculator value may only appear in a sentence about exposure, so it can
    # never be attached to an unrelated figure (particle size, deaths, years).
    for sentence in _split_sentences(text):
        if _PLACEHOLDER_RE.search(sentence) and not _EXPOSURE_CONTEXT_RE.search(
            sentence
        ):
            for calc_id in _PLACEHOLDER_RE.findall(sentence):
                reasons.append(f"misplaced_calc:{calc_id}")

    for num_str in _NUM_WITH_UNIT_RE.findall(text):
        if num_str not in context_numbers:
            reasons.append(f"unprovenanced_number:{num_str}")

    # 3. Citation presence & mapping for health/guideline claims
    used_cits = _extract_citation_ids(text)
    declared_map = {c.get("id", ""): c.get("kb_chunk_id", "") for c in draft.citations}
    valid_cits: list[str] = []
    for cid in used_cits:
        canonical, chunk_id = _resolve_citation_token(
            cid, declared_map, retrieved_passage_ids
        )
        if not canonical or not chunk_id:
            reasons.append(f"invalid_citation:{cid}")
        else:
            valid_cits.append(canonical)

    if _HEALTH_CLAIM_RE.search(text):
        sentences = _split_sentences(text)
        has_uncited_health_sentence = False
        for sentence in sentences or [text]:
            if _HEALTH_CLAIM_RE.search(sentence):
                s_cits = _extract_citation_ids(sentence)
                s_valid = [
                    canon
                    for cid in s_cits
                    for canon, chunk in [
                        _resolve_citation_token(
                            cid, declared_map, retrieved_passage_ids
                        )
                    ]
                    if canon and chunk
                ]
                if not s_valid:
                    has_uncited_health_sentence = True
                    break
        if has_uncited_health_sentence or not valid_cits:
            reasons.append("missing_citation_for_health_claim")

    # 4. Language match
    if draft.language != expected_language:
        reasons.append(f"language_mismatch:{draft.language}!={expected_language}")

    normalized_text = (
        _normalize_citations(text, declared_map, retrieved_passage_ids)
        if not reasons
        else None
    )
    return ValidationResult(
        valid=len(reasons) == 0,
        reasons=reasons,
        final_text=normalized_text,
        used_fallback=False,
    )


def _prune_unsupported_sentences(
    draft: DraftAnswer,
    *,
    retrieved_passage_ids: set[str],
) -> DraftAnswer | None:
    """Drop sentences with missing/invalid citations; return None if nothing supported remains."""
    sentences = _split_sentences(draft.answer_markdown)
    if len(sentences) <= 1:
        return None

    declared_map = {c.get("id", ""): c.get("kb_chunk_id", "") for c in draft.citations}
    kept: list[str] = []
    has_supported_citation = False

    for sentence in sentences:
        if _PLACEHOLDER_RE.search(sentence) and not _EXPOSURE_CONTEXT_RE.search(
            sentence
        ):
            continue
        cids = _extract_citation_ids(sentence)
        resolved = [
            _resolve_citation_token(cid, declared_map, retrieved_passage_ids)
            for cid in cids
        ]
        valid_in_sentence = [canon for canon, chunk in resolved if canon and chunk]
        has_invalid_in_sentence = any(canon is None for canon, _ in resolved)

        if has_invalid_in_sentence and not valid_in_sentence:
            continue
        if _HEALTH_CLAIM_RE.search(sentence) and not valid_in_sentence:
            continue
        if valid_in_sentence:
            has_supported_citation = True
        kept.append(_normalize_citations(sentence, declared_map, retrieved_passage_ids))

    if not kept or not has_supported_citation:
        return None
    return DraftAnswer(
        answer_markdown=" ".join(kept),
        citations=draft.citations,
        impact_refs=draft.impact_refs,
        language=draft.language,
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

    only_citation_issues = all(
        r == "missing_citation_for_health_claim"
        or r.startswith("invalid_citation:")
        or r.startswith("misplaced_calc:")
        for r in first.reasons
    )
    if only_citation_issues:
        pruned_draft = _prune_unsupported_sentences(
            draft, retrieved_passage_ids=retrieved_passage_ids
        )
        if pruned_draft is not None:
            pruned_res = validate_output(
                pruned_draft,
                valid_calc_ids=valid_calc_ids,
                context_numbers=context_numbers,
                retrieved_passage_ids=retrieved_passage_ids,
                expected_language=expected_language,
            )
            if pruned_res.valid:
                return pruned_res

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
