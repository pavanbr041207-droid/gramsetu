"""Spoken numbers and names for the voice flow (English, Hindi, Kannada; digits or number words)."""
import re
from typing import List, Optional

from app.services.understanding import tokens

_DIGIT_CHARS = {}
for base, chars in (("0", "०೦"), ("1", "१೧"), ("2", "२೨"), ("3", "३೩"), ("4", "४೪"), ("5", "५೫"), ("6", "६೬"), ("7", "७೭"), ("8", "८೮"), ("9", "९೯")):
    for ch in chars:
        _DIGIT_CHARS[ch] = base
    _DIGIT_CHARS[base] = base

_WORDS = {
    "0": "zero oh shunya sunya jeero zeero शून्य जीरो ज़ीरो सून्य ಸೊನ್ನೆ ಶೂನ್ಯ ಜೀರೋ sonne",
    "1": "one ek एक ಒಂದು ಒಂದ ondu onde",
    "2": "two do दो ಎರಡು eradu",
    "3": "three teen तीन ಮೂರು mooru muru",
    "4": "four char chaar चार ನಾಲ್ಕು nalku nalaku",
    "5": "five paanch panch pach पांच पाँच ಐದು aidu",
    "6": "six chhe chhah chah che छह छः छे छ ಆರು aaru",
    "7": "seven saat sat सात ಏಳು elu",
    "8": "eight aath aat आठ ಎಂಟು entu",
    "9": "nine nau नौ ಒಂಬತ್ತು ಒಂಭತ್ತು ombattu",
}
WORD_TO_DIGIT = {w: d for d, ws in _WORDS.items() for w in ws.split()}
MULTIPLIERS = {"double": 2, "डबल": 2, "ಡಬಲ್": 2, "triple": 3, "ट्रिपल": 3, "ಟ್ರಿಪಲ್": 3}


def extract_digits(text: str) -> str:
    """All digits found in the speech, in order. Handles '9876543210', '98765 43210', 'nine eight seven ...',
    Hindi/Kannada number words and numerals, and 'double nine' style repeats."""
    out: List[str] = []
    repeat = 1
    for tok in tokens(text):
        if tok in MULTIPLIERS:
            repeat = MULTIPLIERS[tok]
            continue
        if all(ch in _DIGIT_CHARS for ch in tok):
            out.append("".join(_DIGIT_CHARS[ch] for ch in tok))
        elif tok in WORD_TO_DIGIT:
            out.append(WORD_TO_DIGIT[tok] * repeat)
        repeat = 1
    return "".join(out)


def parse_mobile(text: str) -> Optional[str]:
    """A valid Indian mobile (10 digits starting 6-9) from speech, or None. +91 / 91 / 0 prefixes are accepted."""
    d = extract_digits(text)
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if len(d) == 10 and d[0] in "6789" else None


def spoken_digits(number: str) -> str:
    """'9876543210' -> '9 8 7 6 5 4 3 2 1 0' so every voice reads it digit by digit."""
    return " ".join(number)


SKIP_WORDS = {
    "en": {"no", "none", "nope", "skip", "nothing", "dont", "don't", "nil", "na"},
    "hi": {"नहीं", "नही", "कोई", "nahi", "nahin", "skip", "नो"},
    "kn": {"ಇಲ್ಲ", "ಬೇಡ", "ಇಲ್ಲಾ", "illa", "beda"},
}


def is_skip(text: str, lang: str) -> bool:
    """True for short refusals like 'no', 'none', 'ಇಲ್ಲ', 'कोई नहीं' (used for landmark and phone)."""
    toks = tokens(text)
    if not toks or len(toks) > 4:
        return False
    allowed = SKIP_WORDS["en"] | SKIP_WORDS.get(lang, set()) | SKIP_WORDS["hi"] | SKIP_WORDS["kn"]
    return all(t in allowed or t in {"i", "have", "has", "landmark", "number", "phone", "mobile", "any", "no"} for t in toks) and any(t in allowed for t in toks)


_NAME_PREFIX = re.compile(
    r"^\s*(?:my name is|this is|i am|i'm|name is|it is|it's|मेरा नाम|मेरा नाम है|मैं|नाम|ನನ್ನ ಹೆಸರು|ಹೆಸರು|ನಾನು)\s*", re.IGNORECASE)
_NAME_SUFFIX = re.compile(r"\s*(?:है|hai|ಅಂತ|ಆಗಿದೆ|ಆಗಿದ್ದೇನೆ|ಎಂದು|ಎಂಬುದು)\s*$", re.IGNORECASE)


def clean_name(text: str) -> Optional[str]:
    """Extract a person's name from a spoken answer. Returns None when it does not look like a name."""
    t = (text or "").strip().strip(".,!?।")
    t = _NAME_PREFIX.sub("", t)
    t = _NAME_SUFFIX.sub("", t).strip().strip(".,!?।")
    if len(t) < 2 or len(t) > 60 or len(extract_digits(t)) >= 3 or len(t.split()) > 5:
        return None
    return t.title() if t.isascii() else t
