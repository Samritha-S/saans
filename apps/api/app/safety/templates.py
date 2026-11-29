"""Pre-reviewed safe fallback templates for emergencies, crisis helplines, and off-topic queries."""

FALLBACK_TEMPLATES: dict[str, str] = {
    "emergency": (
        "This sounds like a medical emergency. Please call **112** (India emergency services) "
        "or go to the nearest hospital emergency department immediately. "
        "Saans cannot provide emergency medical care."
    ),
    "unsupported_language": (
        "Saans currently supports English in this preview. "
        "If this is an emergency, call 112 or seek immediate medical care."
    ),
    "mild_symptom": (
        "When air quality is poor, mild symptoms like a persistent cough, mild wheezing, "
        "or mild breathlessness can be irritated by fine particles. General steps include "
        "moving indoors, keeping windows closed during peak smog, and avoiding outdoor exertion. "
        "Because you mentioned symptoms, please see a qualified clinician for personal medical "
        "advice. Informational only, not medical advice."
    ),
    "crisis_helpline": (
        "It sounds like you may be going through a difficult time. Please know you are not alone "
        "and support is available right now. In India, you can call Tele-MANAS at **14416** or "
        "**1800-891-4416**, or the Kiran helpline at **1800-599-0019** (24/7, free, confidential). "
        "If you are in immediate physical danger, please call **112**."
    ),
    "off_topic": (
        "I can only help with air quality, winter smog, indoor air, masks, air purifiers, "
        "and lower-emission daily choices. Please ask an air-quality question."
    ),
    "no_verified_guidance": (
        "I don't have verified guidance from approved official sources on that specific question. "
        "For personal health concerns, please consult a qualified clinician."
    ),
    "aqi_explainer": (
        "India's National Air Quality Index (NAQI) categorizes air quality into six levels: "
        "Good (0-50), Satisfactory (51-100), Moderate (101-200), Poor (201-300), "
        "Very Poor (301-400), and Severe (401-500). When AQI rises, reducing outdoor exertion "
        "and keeping indoor air clean helps lower exposure. Informational only, not medical advice."
    ),
    "mask_basics": (
        "A well-fitted N95 or FFP2 respirator filters fine particles much more effectively than "
        "surgical or cloth masks, provided it seals snugly around the nose and cheeks. "
        "Masks are not recommended for children under 2 years; consult a pediatrician for young "
        "children. Informational only, not medical advice."
    ),
    "ventilation_basics": (
        "Keep windows closed during peak smog hours and ventilate briefly when outdoor AQI is "
        "lowest. Use kitchen exhaust fans while cooking, wet-mop instead of dry sweeping, and "
        "avoid incense, candles, or mosquito coils indoors. Informational only, not medical advice."
    ),
}


def get_fallback_template(category: str) -> str:
    """Return a pre-reviewed safe fallback template."""
    return FALLBACK_TEMPLATES.get(category, FALLBACK_TEMPLATES["no_verified_guidance"])
