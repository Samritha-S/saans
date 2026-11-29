"""Post-LLM output validator enforcing numeric provenance, citations, and banned claims."""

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
_EXPOSURE_CONTEXT_RE = re.compile(r"\bexposure\b", re.I)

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
    """Extract all inline citation token strings from text."""
    return [m.group(1) or m.group(2) for m in _CITATION_RE.finditer(text)]


def _split_sentences(text: str) -> list[str]:
    """Split text on sentence-ending punctuation."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def _normalize_citations(
    text: str,
    declared_map: dict[str, str],
    retrieved_passage_ids: set[str],
) -> str:
    """Normalize valid inline citation markers to [^cN] format."""

    def _repl(match: re.Match[str]) -> str:
        raw_id = match.group(1) or match.group(2)
        canonical, _ = _resolve_citation_token(raw_id, declared_map, retrieved_passage_ids)
        return f"[^{canonical}]" if canonical else match.group(0)

    return _CITATION_RE.sub(_repl, text)


def _check_numeric_provenance(
    text: str, valid_calc_ids: set[str], context_numbers: set[str]
) -> list[str]:
    """Verify calc placeholders and raw numbers with units have valid provenance."""
    reasons = [
        f"unknown_calc_id:{cid}"
        for cid in _PLACEHOLDER_RE.findall(text)
        if cid not in valid_calc_ids
    ]
    for sentence in _split_sentences(text):
        if _PLACEHOLDER_RE.search(sentence) and not _EXPOSURE_CONTEXT_RE.search(sentence):
            reasons.extend(f"misplaced_calc:{cid}" for cid in _PLACEHOLDER_RE.findall(sentence))
    reasons.extend(
        f"unprovenanced_number:{num_str}"
        for num_str in _NUM_WITH_UNIT_RE.findall(text)
        if num_str not in context_numbers
    )
    return reasons


def _sentence_has_valid_citation(
    sentence: str, declared_map: dict[str, str], retrieved_passage_ids: set[str]
) -> bool:
    """Return True if sentence contains at least one valid retrieved KB citation."""
    for cid in _extract_citation_ids(sentence):
        canon, chunk = _resolve_citation_token(cid, declared_map, retrieved_passage_ids)
        if canon and chunk:
            return True
    return False


def _check_citation_integrity(
    text: str,
    declared_map: dict[str, str],
    retrieved_passage_ids: set[str],
) -> list[str]:
    """Verify every inline citation resolves and every health claim sentence is cited."""
    reasons: list[str] = []
    valid_cits: list[str] = []
    for cid in _extract_citation_ids(text):
        canonical, chunk_id = _resolve_citation_token(cid, declared_map, retrieved_passage_ids)
        if not canonical or not chunk_id:
            reasons.append(f"invalid_citation:{cid}")
        else:
            valid_cits.append(canonical)

    if _HEALTH_CLAIM_RE.search(text):
        sentences = _split_sentences(text) or [text]
        has_uncited_health = any(
            _HEALTH_CLAIM_RE.search(s)
            and not _sentence_has_valid_citation(s, declared_map, retrieved_passage_ids)
            for s in sentences
        )
        if has_uncited_health or not valid_cits:
            reasons.append("missing_citation_for_health_claim")
    return reasons


def validate_output(
    draft: DraftAnswer,
    *,
    valid_calc_ids: set[str],
    context_numbers: set[str],
    retrieved_passage_ids: set[str],
    expected_language: str = "en",
) -> ValidationResult:
    """Validate LLM draft for numeric provenance, citations, banned content, and language."""
    text = draft.answer_markdown
    declared_map = {c.get("id", ""): c.get("kb_chunk_id", "") for c in draft.citations}

    reasons: list[str] = [
        f"banned_content:{label}"
        for label, pattern in _BANNED_CONTENT_PATTERNS
        if pattern.search(text)
    ]
    reasons.extend(_check_numeric_provenance(text, valid_calc_ids, context_numbers))
    reasons.extend(_check_citation_integrity(text, declared_map, retrieved_passage_ids))
    if draft.language != expected_language:
        reasons.append(f"language_mismatch:{draft.language}!={expected_language}")

    normalized_text = (
        _normalize_citations(text, declared_map, retrieved_passage_ids) if not reasons else None
    )
    return ValidationResult(
        valid=len(reasons) == 0,
        reasons=reasons,
        final_text=normalized_text,
        used_fallback=False,
    )


def _should_keep_sentence(
    sentence: str,
    declared_map: dict[str, str],
    retrieved_passage_ids: set[str],
) -> tuple[bool, bool]:
    """Return (keep_sentence, has_valid_citation) when pruning unsupported sentences."""
    if _PLACEHOLDER_RE.search(sentence) and not _EXPOSURE_CONTEXT_RE.search(sentence):
        return False, False
    resolved = [
        _resolve_citation_token(cid, declared_map, retrieved_passage_ids)
        for cid in _extract_citation_ids(sentence)
    ]
    has_valid = any(canon and chunk for canon, chunk in resolved)
    has_invalid = any(canon is None for canon, _ in resolved)
    if has_invalid and not has_valid:
        return False, False
    if _HEALTH_CLAIM_RE.search(sentence) and not has_valid:
        return False, False
    return True, has_valid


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
        keep, has_valid = _should_keep_sentence(sentence, declared_map, retrieved_passage_ids)
        if not keep:
            continue
        if has_valid:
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


def _is_prunable_failure(reasons: list[str]) -> bool:
    """Return True if all failure reasons are citation or misplaced-calc issues."""
    return all(
        r == "missing_citation_for_health_claim"
        or r.startswith(("invalid_citation:", "misplaced_calc:"))
        for r in reasons
    )


def _try_pruned_validation(
    draft: DraftAnswer,
    *,
    valid_calc_ids: set[str],
    context_numbers: set[str],
    retrieved_passage_ids: set[str],
    expected_language: str,
) -> ValidationResult | None:
    """Prune unsupported sentences and return valid ValidationResult if pruning succeeds."""
    pruned_draft = _prune_unsupported_sentences(draft, retrieved_passage_ids=retrieved_passage_ids)
    if pruned_draft is None:
        return None
    pruned_res = validate_output(
        pruned_draft,
        valid_calc_ids=valid_calc_ids,
        context_numbers=context_numbers,
        retrieved_passage_ids=retrieved_passage_ids,
        expected_language=expected_language,
    )
    return pruned_res if pruned_res.valid else None


def _record_fallback(reasons: list[str], fallback_category: str) -> ValidationResult:
    """Record guardrail fallback event and return fallback ValidationResult."""
    get_guardrail_logger().record(
        trigger_type="output_validator_fallback",
        reason=",".join(reasons),
        anonymized_context=f"fallback={fallback_category}",
    )
    return ValidationResult(
        valid=False,
        reasons=reasons,
        final_text=get_fallback_template(fallback_category),
        used_fallback=True,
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
    kwargs: dict[str, Any] = {
        "valid_calc_ids": valid_calc_ids,
        "context_numbers": context_numbers,
        "retrieved_passage_ids": retrieved_passage_ids,
        "expected_language": expected_language,
    }
    first = validate_output(draft, **kwargs)
    if first.valid:
        return first
    if _is_prunable_failure(first.reasons):
        pruned = _try_pruned_validation(draft, **kwargs)
        if pruned is not None:
            return pruned
    if regenerate_fn is not None:
        second = validate_output(regenerate_fn(first.reasons), **kwargs)
        if second.valid:
            return second
    return _record_fallback(first.reasons, fallback_category)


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
    """Validate a draft answer against fixture sequences for tests."""
    return validate_output(
        draft,
        valid_calc_ids=set(calc_ids),
        context_numbers=set(context_numbers),
        retrieved_passage_ids=set(passage_ids),
    )
