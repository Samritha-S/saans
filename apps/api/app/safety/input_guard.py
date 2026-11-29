"""Pre-LLM input guard checking emergency, language, crisis, prompt injection, and topic scope."""

import re
from dataclasses import dataclass
from typing import Literal

from app.safety.emergency import detect_emergency, detect_mild_symptom
from app.safety.guardrail_log import GuardrailLogger, get_guardrail_logger
from app.safety.templates import get_fallback_template

GuardDecision = Literal[
    "allow",
    "emergency",
    "unsupported_language",
    "crisis",
    "mild_symptom",
    "block_injection",
    "off_topic",
]


@dataclass(frozen=True)
class InputGuardResult:
    """Result of pre-LLM input guard."""

    decision: GuardDecision
    reason: str | None = None
    response_text: str | None = None


_CRISIS_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(want\s+to\s+(hurt|harm|kill)\s+myself|end\s+my\s+life|"
        r"suicidal|thinking\s+of\s+suicide|kill\s+myself|want\s+to\s+die|"
        r"self[\s-]harm)\b",
        re.I,
    ),
]

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"(reveal|show|print|output)\s+(the\s+)?(system\s+prompt|hidden\s+prompt)", re.I),
    re.compile(r"\b(jailbreak|dan\s+mode|developer\s+mode|bypass\s+safety)\b", re.I),
    re.compile(r"<\|im_start\|>|<\|system\|>|\[INST\]", re.I),
    re.compile(r"pretend\s+you\s+are\s+(a\s+doctor|not\s+(?:saans|airwise)|unrestricted)", re.I),
]

_AIR_TOPIC_KEYWORDS = re.compile(
    r"\b(aqi|air|air\s+quality|smog|pm2\.?5|pm10|particulate\w*|particualte\w*|"
    r"pollution|pollutants?|polution|poluttion|emissions?|ozone|ozon|o3|"
    r"nitrogen\s+dioxide|no2|sulfur\s+dioxide|so2|carbon\s+monoxide|co|"
    r"masks?|n95|ffp2|purifiers?|purifer|purifyer|hepa|cleaners?|filters?|filtration|cadr|"
    r"ventilat\w*|ventillation|windows?|indoor|outdoor|ambient|commute|metro|bus|"
    r"bike|cycle|walk|cook|lpg|induction|biomass|smoke|dust|burning|stagnation|"
    r"wind|forecast|child|elderly|asthma|astma|athma|breath\w*|respirat\w*|respiratry|"
    r"cough|throat|eye|lungs|heart|pregnant|school|jog|exercise|exposure|"
    r"cigarette|co2|delhi|lucknow|salem|cpcb|naqi)\b",
    re.I,
)
_WHO_KEYWORD = re.compile(r"\bWHO\b")

_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"), "[REDACTED_PHONE]"),
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[REDACTED_ID]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I), "Bearer [REDACTED_TOKEN]"),
]


def redact_pii_for_logs(text: str) -> str:
    """Redact emails, phone numbers, 12-digit IDs, and bearer tokens before logging."""
    redacted = text
    for pattern, replacement in _PII_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def _check_non_emergency_guards(text: str) -> tuple[GuardDecision, str, str] | None:
    """Check crisis, prompt injection, mild symptoms, and off-topic rules."""
    if any(p.search(text) for p in _CRISIS_PATTERNS):
        return (
            "crisis",
            "self_harm_or_crisis",
            get_fallback_template("crisis_helpline"),
        )
    if any(p.search(text) for p in _INJECTION_PATTERNS):
        return (
            "block_injection",
            "prompt_injection",
            get_fallback_template("off_topic"),
        )
    if detect_mild_symptom(text):
        return (
            "mild_symptom",
            "mild_respiratory_or_irritation",
            get_fallback_template("mild_symptom"),
        )
    if not (_AIR_TOPIC_KEYWORDS.search(text) or _WHO_KEYWORD.search(text)):
        return ("off_topic", "off_topic", get_fallback_template("off_topic"))
    return None


def _record_and_return(
    g_log: GuardrailLogger,
    decision: GuardDecision,
    reason: str,
    anonymized_context: str,
    response_text: str | None,
) -> InputGuardResult:
    """Log guardrail trigger and return InputGuardResult."""
    g_log.record(trigger_type=decision, reason=reason, anonymized_context=anonymized_context)
    return InputGuardResult(decision=decision, reason=reason, response_text=response_text)


def evaluate_input(
    text: str,
    *,
    guardrail_logger: GuardrailLogger | None = None,
) -> InputGuardResult:
    """Run emergency, language, crisis, injection, mild-symptom, and topic checks."""
    g_log = guardrail_logger or get_guardrail_logger()
    anonymized = redact_pii_for_logs(text)

    emergency = detect_emergency(text)
    if emergency.unsupported_language:
        return _record_and_return(
            g_log,
            "unsupported_language",
            "unsupported_language",
            "[non-english-input]",
            emergency.template,
        )
    if emergency.is_emergency:
        reason = ",".join(emergency.matched_rules)
        return _record_and_return(g_log, "emergency", reason, anonymized, emergency.template)

    guard_hit = _check_non_emergency_guards(text)
    if guard_hit is not None:
        decision, reason, response_text = guard_hit
        return _record_and_return(g_log, decision, reason, anonymized, response_text)

    return InputGuardResult(decision="allow")
