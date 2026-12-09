"""Is this utterance a real attempt at describing a problem? Used before a complaint description is accepted.
Hard reasons mean the text is meaningless (filler only, repetition, keyboard-mash/gibberish, no letters).
Soft reason `very_short` means a single unexplained word. Genuine slow or brief speech ("water not coming",
"ನೀರು ಬರುತ್ತಿಲ್ಲ") is never rejected: two or more content words, or one clear problem word, pass."""
import re
from dataclasses import dataclass, field
from typing import List

from app.services.understanding import tokens, strip_fillers, keyword_categories, LEXICON

_KEYBOARD = ("qwer", "asdf", "zxcv", "hjkl", "uiop", "qwe", "asd", "zxc", "sdf", "dfg", "fgh", "wer", "ert")
_VOWELS = set("aeiouy")


@dataclass
class Assessment:
    hard: List[str] = field(default_factory=list)
    soft: List[str] = field(default_factory=list)

    @property
    def genuine(self) -> bool:
        return not self.hard and not self.soft


def assess_input(text: str, lang: str = "en") -> Assessment:
    a = Assessment()
    raw = (text or "").strip()
    stripped = strip_fillers(raw, lang)
    toks = tokens(stripped)
    if not toks:
        a.hard.append("filler_only")
        return a
    glyphs = [ch for ch in stripped if not ch.isspace()]
    if glyphs and sum(1 for ch in glyphs if ch.isalpha()) / len(glyphs) < 0.5:
        a.hard.append("no_letters")
        return a
    if len(toks) >= 4 and len(set(toks)) / len(toks) <= 0.34:
        a.hard.append("repetitive")
    latin = [t for t in toks if t.isascii() and t.isalpha()]
    if len(latin) >= 3:
        bad = [t for t in latin if (len(t) >= 3 and not (set(t) & _VOWELS)) or any(k in t for k in _KEYBOARD)]
        if len(bad) / len(latin) >= 0.6:
            a.hard.append("gibberish")
    if not a.hard and len(toks) <= 1 and not keyword_categories(toks, set(LEXICON.keys())):
        a.soft.append("very_short")
    return a
