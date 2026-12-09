"""Which earlier answer does the citizen want to change? Whole-word-start matching in English, Hindi and Kannada."""
from typing import Optional

from app.services.understanding import tokens, phrase_in_text

FIELD_WORDS = {
    "name": ["name", "नाम", "ಹೆಸರು", "ಹೆಸರ"],
    "phone": ["number", "mobile", "phone", "contact", "नंबर", "मोबाइल", "फोन", "फ़ोन", "ಸಂಖ್ಯೆ", "ನಂಬರ್", "ಮೊಬೈಲ್", "ಫೋನ್"],
    "village": ["village", "town", "place", "गाँव", "गांव", "गाव", "जगह", "ಗ್ರಾಮ", "ಊರು", "ಊರ", "ಹಳ್ಳಿ"],
    "landmark": ["landmark", "nearby", "near", "पहचान", "लैंडमार्क", "ಗುರುತು", "ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್", "ಹತ್ತಿರ"],
    "description": ["problem", "complaint", "issue", "everything", "all", "समस्या", "शिकायत", "प्रॉब्लम", "सब", "ಸಮಸ್ಯೆ", "ದೂರು", "ಪ್ರಾಬ್ಲಂ", "ಎಲ್ಲಾ", "ಎಲ್ಲ"],
}
NONE_WORDS = ["nothing", "none", "cancel", "keep", "fine", "नहीं बदलना", "कुछ नहीं", "ठीक", "ಏನೂ ಇಲ್ಲ", "ಬೇಡ", "ಸರಿ"]
ORDER = ["name", "phone", "village", "landmark", "description"]   # specific answers before the generic "problem"


def detect_field(text: str) -> Optional[str]:
    """'name' | 'phone' | 'village' | 'landmark' | 'description' | 'none' | None (not a field word)."""
    t = tokens(text)
    if not t:
        return None
    for f in ORDER:
        if any(phrase_in_text(w, t) for w in FIELD_WORDS[f]):
            return f
    if any(phrase_in_text(w, t) for w in NONE_WORDS):
        return "none"
    return None
