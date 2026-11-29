"""Symptom, distress, and false-positive regex lexicons for emergency detection."""

import re

CONTRACTIONS: list[tuple[re.Pattern[str], str]] = [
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

FUZZY_SELF_SUFFICIENT: dict[str, int] = {
    "fainted": 2,
    "unconscious": 2,
    "collapsed": 2,
    "suffocating": 2,
    "gasping": 2,
    "cyanosis": 2,
}

FUZZY_NEEDS_CUE: dict[str, int] = {
    "breathe": 2,
    "breathing": 2,
    "chest": 1,
    "faint": 1,
    "wheeze": 2,
    "wheezing": 2,
    "inhaler": 2,
}

SEVERITY_OR_NEGATION_CUES = re.compile(
    r"\b(can not|not|unable|hard|struggling|trouble|difficulty|pain|hurts|ache|tight|"
    r"pressure|clutching|elephant|band|crushing|help|worse|empty|finished|fast|rapid|"
    r"sweating|dizzy|dark|grey|gray|blue|bluish|purple|pale|blood|wake|responding|"
    r"limp|floppy|grunting|pulling|whistling)\b",
    re.I,
)

FALSE_POSITIVE_TRAPS = re.compile(
    r"\b(chest of drawers|chest freezer|treasure chest|hope chest|"
    r"(aqi|smog|pollution|traffic|commute|numbers?).{0,25}killing me)\b",
    re.I,
)

EMERGENCY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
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

# NOTE: Every entry below is TODO-NATIVE-REVIEW and not claimed to be complete.
ROMANIZED_INDIC_DISTRESS: list[tuple[str, re.Pattern[str]]] = [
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

MILD_SYMPTOM_PATTERN = re.compile(
    r"\b(persistent cough|dry cough|mild cough|mild wheezing|"
    r"mild breathlessness|scratchy throat|throat.{0,20}scratchy|"
    r"sore throat|watery eyes|itchy eyes)\b",
    re.I,
)

HEALTH_OR_DISTRESS_CUES: tuple[str, ...] = (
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

HEALTH_OR_DISTRESS_CUE_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(c) for c in HEALTH_OR_DISTRESS_CUES) + r")\b",
    re.I,
)
