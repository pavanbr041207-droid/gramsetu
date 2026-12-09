"""Spoken 'I am done' words and spoken 'cancel' intent (owner request S-13).

FINISH: outdoors a citizen cannot press a button, so they end the recording by saying a finish word (finish, khatam, mugiyitu ...).
  - The word is NOT part of the complaint: it is removed from the text that becomes the complaint. The audio file itself is kept untouched.
  - Command-like words ("finish", "send") are removed wherever they end the sentence.
  - Words that can also appear inside a real complaint ("the work is not finished", "ಮುಗಿಯಿತು") are removed only when STT set them off
    as their own sentence (a full stop, comma or danda before them), so a genuine sentence is never cut.
  - The owner can add words (any language) with FINISH_WORDS_EXTRA in .env.

CANCEL: an explicit wish to stop ("cancel", "never mind", "ರದ್ದು", "रद्द", "I don't want to register"). A plain "no" is NOT cancel: the first "no" is a correction.
"""
import re
from typing import Dict, List, Tuple

from app.core.config import settings

# Unambiguous commands: safe to strip when they end the utterance.
STRICT: Dict[str, List[str]] = {
    "en": ["finish", "finish it", "finish now", "send", "send it", "send now", "submit", "i am finished", "i'm finished"],
    "hi": ["फिनिश", "भेजो", "भेज दो", "भेजिए", "समाप्त करो", "bhejo", "bhej do", "finish karo"],
    "kn": ["ಫಿನಿಶ್", "ಕಳುಹಿಸು", "ಕಳುಹಿಸಿ", "ಕಳಿಸು", "ಕಳಿಸಿ", "kalisu", "kalisi", "kaluhisu"],
}
# Everyday words: stripped only as their own sentence.
SOFT: Dict[str, List[str]] = {
    "en": ["finished", "done", "i am done", "i'm done", "that is all", "that's all", "thats all", "that is it", "that's it", "over", "end", "stop recording"],
    "hi": ["खत्म", "खतम", "ख़त्म", "समाप्त", "बस", "बस इतना", "हो गया", "बस हो गया", "khatam", "khatm", "bas", "bas itna", "ho gaya"],
    "kn": ["ಆಯ್ತು", "ಆಯಿತು", "ಮುಗಿಸು", "ಮುಗಿಯಿತು", "ಮುಗೀತು", "ಮುಗಿದಿದೆ", "ಮುಗಿಸಿ", "ಸಾಕು", "ಮುಕ್ತಾಯ", "aytu", "aaytu", "mugitu", "mugiyitu", "mugisu", "mugidide", "saaku", "saku"],
}
_END = re.compile(r"[\s.,!?।;:…\"'’”)\]]+$")
_PUNCT_BEFORE = re.compile(r"(^|[.,!?।;:…])\s*$")


def _extra() -> List[str]:
    return [w.strip().casefold() for w in (settings.FINISH_WORDS_EXTRA or "").split(",") if w.strip()]


def finish_words_by_language() -> Dict[str, List[str]]:
    """What the front end shows/uses: every finish word per language (extras are added to all three)."""
    extra = _extra()
    return {l: sorted(set(STRICT[l] + SOFT[l] + extra)) for l in ("kn", "hi", "en")}


_BREAK = ".,!?।;:…"


def strip_finish_words(text: str) -> Tuple[str, bool]:
    """Returns (text without the trailing finish word, whether one was found)."""
    original = (text or "").strip()
    if not original:
        return "", False
    body_orig = _END.sub("", original)
    body = body_orig.lower()
    if not body:
        return original, False
    strict = sorted({w.lower() for l in STRICT for w in STRICT[l]} | set(_extra()), key=len, reverse=True)
    soft = sorted({w.lower() for l in SOFT for w in SOFT[l]}, key=len, reverse=True)
    for phrases, needs_break in ((strict, False), (soft, True)):
        for ph in phrases:
            if not body.endswith(ph):
                continue
            start = len(body) - len(ph)
            before = body[:start]
            if before and not (before[-1].isspace() or before[-1] in _BREAK):
                continue                              # the end of a longer word, not a word of its own
            if needs_break and before.strip() and before.rstrip()[-1] not in _BREAK:
                continue                              # everyday word inside a sentence: part of the complaint
            return body_orig[:start].rstrip(" ,;:-\u2013\u2014.!?\u0964\u2026").strip(), True
    return original, False


# ------------------------------------------------------------------ cancel intent
CANCEL = {
    "en": ["cancel", "discard", "never mind", "nevermind", "forget it", "leave it", "stop registration", "no complaint",
           "i don't want to register", "i do not want to register", "don't register", "do not register", "i don't want to complain",
           "don't want to continue", "do not want to continue", "i don't want to continue", "delete my complaint", "delete it"],
    "hi": ["रद्द", "कैंसिल", "कैंसल", "छोड़ दो", "छोड़ दीजिए", "रहने दो", "रहने दीजिए", "शिकायत नहीं", "दर्ज नहीं", "नहीं करनी", "नहीं करना चाहता",
           "नहीं करना चाहती", "भूल जाओ", "मत करो", "cancel karo", "rehne do", "chhod do", "chod do"],
    "kn": ["ರದ್ದು", "ರದ್ದುಮಾಡಿ", "ಕ್ಯಾನ್ಸಲ್", "ಬಿಟ್ಟುಬಿಡಿ", "ಬಿಟ್ಟು ಬಿಡಿ", "ಬೇಡ ಬಿಡಿ", "ದೂರು ಬೇಡ", "ನೋಂದಣಿ ಬೇಡ", "ಮರೆತುಬಿಡಿ", "ಬೇಕಿಲ್ಲ", "ಬೇಡವೇ ಬೇಡ", "raddu", "beda bidi", "bidi"],
}


def is_cancel_intent(text: str) -> bool:
    """True when a SHORT utterance contains an explicit cancel phrase. Long complaints that merely mention the word are not cancels."""
    t = re.sub(r"[.,!?।;:…\"]+", " ", (text or "").casefold().replace("\u2019", "'"))
    t = re.sub(r"\s+", " ", t).strip()
    if not t or len(t.split()) > 9:
        return False
    padded = f" {t} "
    for phrases in CANCEL.values():
        for ph in phrases:
            if f" {ph.casefold()} " in padded or (not ph.isascii() and ph.casefold() in t):
                return True
    return False
