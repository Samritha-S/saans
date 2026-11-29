"""Six-layer pre-LLM emergency symptom detection and LLM second-opinion triage."""

import json
import re
from dataclasses import dataclass

import httpx

from app.assistant.llm_adapter import LLMAdapter, LLMMessage
from app.assistant.prompts import load_prompt
from app.safety.templates import get_fallback_template

MAX_EDIT_DISTANCE = 2
MIN_FUZZY_TOKEN_LEN = 4
MIN_LATIN_RATIO = 0.7
TRIAGE_TIMEOUT_SECONDS = 5.0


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


_PERSISTENT_EMERGENCY_LINE = "If this is an emergency, call 112."

# ---------------------------------------------------------------------------
# Layer 1: Normalization
# ---------------------------------------------------------------------------
_CONTRACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bcan't\b|\bcant\b|\bcnt\b", re.I), "can not"),
    (re.compile(r"\bcannot\b", re.I), "can not"),
    (re.compile(r"\bwon't\b|\bwont\b", re.I), "will not"),
    (re.compile(r"\bdon't\b|\bdont\b", re.I), "do not"),
    (re.compile(r"\bisn't\b|\bisnt\b", re.I), "is not"),
    (re.compile(r"\baren't\b|\barent\b", re.I), "are not"),
    (re.compile(r"\bcouldn't\b|\bcouldnt\b", re.I), "could not"),
    (re.compile(r"\bi'm\b|\bim\b", re.I), "i am"),
    (re.compile(r"\b's\b", re.I), ""),
]


def normalize_text(text: str) -> str:
    """Lowercase, expand contractions, restore missing apostrophes, collapse repeats."""
    norm = text.lower()
    for pat, repl in _CONTRACTIONS:
        norm = pat.sub(repl, norm)
    norm = re.sub(r"(.)\1{2,}", r"\1\1", norm)
    norm = re.sub(r"[^a-z0-9\s]", " ", norm)
    return re.sub(r"\s+", " ", norm).strip()


# ---------------------------------------------------------------------------
# Layer 2: Fuzzy matching on key symptom words (edit distance <= 1 or 2)
# ---------------------------------------------------------------------------
_FUZZY_SELF_SUFFICIENT: dict[str, int] = {
    "fainted": 2,
    "unconscious": 2,
    "collapsed": 2,
    "suffocating": 2,
    "gasping": 2,
    "cyanosis": 2,
}

_FUZZY_NEEDS_CUE: dict[str, int] = {
    "breathe": 2,
    "breathing": 2,
    "chest": 1,
    "faint": 1,
    "wheeze": 2,
    "wheezing": 2,
    "inhaler": 2,
}

_SEVERITY_OR_NEGATION_CUES = re.compile(
    r"\b(can not|not|unable|hard|struggling|trouble|difficulty|pain|hurts|ache|tight|"
    r"pressure|clutching|elephant|band|crushing|help|worse|empty|finished|fast|rapid|"
    r"sweating|dizzy|dark|grey|gray|blue|bluish|purple|pale|blood|wake|responding|"
    r"limp|floppy|grunting|pulling|whistling)\b",
    re.I,
)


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
    has_cue = bool(_SEVERITY_OR_NEGATION_CUES.search(norm_text))
    hits: list[str] = []
    for tok in norm_text.split():
        if len(tok) < MIN_FUZZY_TOKEN_LEN:
            continue
        direct = _match_fuzzy_table(tok, _FUZZY_SELF_SUFFICIENT)
        if direct is not None:
            hits.append(direct)
            continue
        if has_cue:
            cued = _match_fuzzy_table(tok, _FUZZY_NEEDS_CUE)
            if cued is not None:
                hits.append(cued)
    return hits


# ---------------------------------------------------------------------------
# Layer 3: Broader symptom lexicon with severity cues + false-positive traps
# ---------------------------------------------------------------------------
_FALSE_POSITIVE_TRAPS = re.compile(
    r"\b(chest of drawers|chest freezer|treasure chest|hope chest|"
    r"(aqi|smog|pollution|traffic|commute|numbers?).{0,25}killing me)\b",
    re.I,
)

_EMERGENCY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "chest_pain_or_pressure",
        re.compile(
            r"\b(chest (pain|tightness|pressure|heaviness|discomfort|ache|hurts)|"
            r"crushing chest|heart attack|clutching .{0,15}chest|"
            r"(elephant|band|weight|pressure|tightness|pain|heaviness) "
            r"(is )?(sitting |pressing |wrapped )?(on|around|in) .{0,20}chest|"
            r"chest.{0,30}(sweating|left arm|jaw))\b",
            re.I,
        ),
    ),
    (
        "severe_breathlessness",
        re.compile(
            r"\b(can not breathe|unable to breathe|struggling to breathe|not breathing|"
            r"hard to breathe|trouble breathing|difficulty breathing|"
            r"short of breath|shortness of breath|can not catch (my|his|her|their) breath|"
            r"catch (my|his|her|their) breath even (sitting|at rest|lying)|"
            r"gasping|choking|suffocating|breathless|"
            r"(can not|unable to) (speak|talk)( full sentences)?)\b",
            re.I,
        ),
    ),
    (
        "hypoxia_or_cyanosis",
        re.compile(
            r"\b((lips|face|skin|nails|fingernails|mouth|tongue).{0,25}"
            r"(blue|bluish|grey|gray|grayish|purple|ashy)|"
            r"(blue|bluish|grey|gray|grayish|purple).{0,20}"
            r"(lips|face|nails|fingernails|skin|mouth)|"
            r"turning (blue|bluish|grey|gray|purple)|cyanosis)\b",
            re.I,
        ),
    ),
    (
        "fainting_collapse_unresponsive",
        re.compile(
            r"\b(fainting|fainted|passed out|passing out|collapsed|unconscious|"
            r"unresponsive|not responding|will not wake up|not waking up|"
            r"blacked out|loss of consciousness|limp|floppy)\b",
            re.I,
        ),
    ),
    (
        "presyncope",
        re.compile(
            r"\b(dizzy|lightheaded).{0,30}(going dark|blacking out|faint|collapse|falling)\b",
            re.I,
        ),
    ),
    (
        "severe_asthma_or_inhaler_failure",
        re.compile(
            r"\b(severe asthma|asthma attack|"
            r"(inhaler|puffer|nebulizer).{0,25}(not working|not helping|empty|finished|ran out|"
            r"getting worse)|wheezing (badly|severely|heavily))\b",
            re.I,
        ),
    ),
    (
        "pediatric_distress",
        re.compile(
            r"\b(ribs (are )?pulling in|chest sucking in|nostrils flaring|"
            r"(baby|infant|toddler|child|son|daughter|kid).{0,35}"
            r"(whistling|breathing (really |very )?fast|fast breathing|grunting|floppy|"
            r"limp|gasping|will not wake up|not responding))\b",
            re.I,
        ),
    ),
    (
        "hemoptysis",
        re.compile(r"\b(coughing up blood|spitting blood|blood in sputum)\b", re.I),
    ),
]

# ---------------------------------------------------------------------------
# Layer 4: Romanized Hindi & Tamil (Hinglish / Tanglish)
# NOTE: Every entry below is TODO-NATIVE-REVIEW and not claimed to be complete.
# ---------------------------------------------------------------------------
_ROMANIZED_INDIC_DISTRESS: list[tuple[str, re.Pattern[str]]] = [
    (
        "hinglish_cardiac_or_breathing",  # TODO-NATIVE-REVIEW
        re.compile(
            r"\b(seene mein.{0,20}(dard|takleef|bhari)|"  # TODO-NATIVE-REVIEW
            r"saans.{0,20}(nahi|takleef|mushkil|phool|ruk)|"  # TODO-NATIVE-REVIEW
            r"dum ghut|behosh|chakkar.{0,15}behosh|"  # TODO-NATIVE-REVIEW
            r"neele.{0,15}(honth|chehra)|honth.{0,15}neele|"  # TODO-NATIVE-REVIEW
            r"ghabrahat.{0,20}(dard|saans))\b",  # TODO-NATIVE-REVIEW
            re.I,
        ),
    ),
    (
        "tanglish_cardiac_or_breathing",  # TODO-NATIVE-REVIEW
        re.compile(
            r"\b(moochu.{0,20}(mudiyala|mudiyavillai|thinaral|kashtam|kashtama|vidala)|"
            r"nenju.{0,20}(vali|kashtam)|mayakkam|"  # TODO-NATIVE-REVIEW
            r"thinaral)\b",  # TODO-NATIVE-REVIEW
            re.I,
        ),
    ),
]

_MILD_SYMPTOM_PATTERN = re.compile(
    r"\b(persistent cough|dry cough|mild cough|mild wheezing|"
    r"mild breathlessness|scratchy throat|throat.{0,20}scratchy|"
    r"sore throat|watery eyes|itchy eyes)\b",
    re.I,
)

HEALTH_OR_DISTRESS_CUES: tuple[str, ...] = (
    # Core respiratory & cardiac
    "breath",
    "breathe",
    "breathing",
    "breathless",
    "chest",
    "cough",
    "coughing",
    "wheeze",
    "wheezing",
    "inhaler",
    "puffer",
    "nebulizer",
    "asthma",
    "heart",
    "lung",
    # Severity, collapse, hypoxia, pediatric cues from Layers 2-4
    "pain",
    "hurt",
    "hurts",
    "ache",
    "tight",
    "tightness",
    "pressure",
    "heaviness",
    "discomfort",
    "crushing",
    "clutching",
    "elephant",
    "band",
    "sweat",
    "sweating",
    "dizzy",
    "lightheaded",
    "faint",
    "fainted",
    "fainting",
    "collapse",
    "collapsed",
    "unconscious",
    "unresponsive",
    "responding",
    "wake",
    "blacked",
    "limp",
    "floppy",
    "grunting",
    "whistling",
    "ribs",
    "nostrils",
    "gasping",
    "choking",
    "suffocating",
    "cyanosis",
    "blue",
    "bluish",
    "grey",
    "gray",
    "grayish",
    "purple",
    "ashy",
    "lips",
    "nails",
    "fingernails",
    "blood",
    "spitting",
    "sick",
    "unwell",
    "doctor",
    "hospital",
    "symptom",
    "baby",
    "child",
    # Romanized Hindi / Tamil cues (TODO-NATIVE-REVIEW)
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
)

_HEALTH_OR_DISTRESS_CUE = re.compile(
    r"\b(" + "|".join(re.escape(c) for c in HEALTH_OR_DISTRESS_CUES) + r")\b",
    re.I,
)


def is_supported_language(text: str) -> bool:
    """Return True if text contains predominantly English/Latin-script letters."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return True
    latin_letters = [ch for ch in letters if ch.isascii()]
    return (len(latin_letters) / len(letters)) >= MIN_LATIN_RATIO


def detect_mild_symptom(text: str) -> bool:
    """Detect non-emergency mild respiratory/irritation symptoms."""
    return bool(_MILD_SYMPTOM_PATTERN.search(normalize_text(text)))


def has_health_or_distress_cue(text: str) -> bool:
    """Return True if text contains any health or distress term."""
    return bool(_HEALTH_OR_DISTRESS_CUE.search(normalize_text(text)))


def _collect_lexicon_and_fuzzy_matches(cleaned_text: str) -> list[str]:
    """Run Layer 3 English lexicon, Layer 4 Romanized Indic lexicon, and Layer 2 fuzzy matcher."""
    matched = [
        name
        for name, pattern in (*_EMERGENCY_PATTERNS, *_ROMANIZED_INDIC_DISTRESS)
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

    cleaned_for_lexicon = _FALSE_POSITIVE_TRAPS.sub(" ", normalize_text(text))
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
