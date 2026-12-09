"""Abusive-language handling for the text that is spoken back and stored as the complaint description.

S-06 change: abusive words are no longer only deleted one by one (that broke sentences). The order is now:

  1. No listed word found            -> text is returned unchanged (method "none").
  2. An AI model is available        -> the AI rewrites ONLY the abusive part and keeps the meaning.
                                        The rewrite is accepted only if every safeguard below passes.
  3. AI missing, failed, or rejected -> the old word removal is used (method "word_removal").

Safeguards on an AI rewrite (any failure = rewrite rejected, nothing from it is used):
  - not empty, not much longer or much shorter than the original
  - contains none of the listed abusive words
  - every number of the original is still there
  - every capitalised name of the original is still there
  - at least 60 % of the other meaningful words of the original are still there (nothing dropped or invented wholesale)

The original transcript and the audio are never altered. The word list lives in the `blocked_words` table (admin editable).
"""
import json
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import BlockedWord

_PUNCT = ".,;:!?()\"'“”‘’।|"


@dataclass
class RewriteResult:
    text: Optional[str]
    method: str = "none"      # none | ai_rewrite | word_removal
    removed: int = 0          # abusive words found in the original
    rejected_reason: Optional[str] = None   # why an AI rewrite was not used (for logs / tests)


async def load_blocked_words(db: AsyncSession) -> set:
    rows = (await db.execute(select(BlockedWord.word).where(BlockedWord.is_active == True))).scalars().all()
    return {w.strip().casefold() for w in rows if w and w.strip()}


def _is_blocked(core: str, blocked: set) -> bool:
    """One word against the list (Indic suffixes tolerated: a Kannada/Hindi word that starts with a listed word counts)."""
    return core in blocked or (not core.isascii() and any(len(b) >= 3 and core.startswith(b) for b in blocked))


def find_hits(text: Optional[str], words: Iterable[str]) -> List[str]:
    """The listed abusive words that occur in the text (as written)."""
    blocked = {w.casefold() for w in words}
    if not text or not blocked:
        return []
    return [raw.strip(_PUNCT) for raw in text.split() if _is_blocked(raw.strip(_PUNCT).casefold(), blocked)]


def filter_text(text: Optional[str], words: Iterable[str]) -> Tuple[Optional[str], int]:
    """Drop whole words that match the list. Returns (clean text, removed count). Last-resort method."""
    if not text:
        return text, 0
    blocked = {w.casefold() for w in words}
    if not blocked:
        return text, 0
    kept, removed = [], 0
    for raw in text.split():
        core = raw.strip(_PUNCT).casefold()
        if _is_blocked(core, blocked):
            removed += 1
        else:
            kept.append(raw)
    clean = re.sub(r"\s+", " ", " ".join(kept)).strip()
    return clean, removed


# --------------------------------------------------------------------------- AI rewrite
REWRITE_SYSTEM = (
    "You clean up a citizen's complaint for a village office. The text may be Kannada, Hindi or English.\n"
    "Rewrite it so that abusive words, insults and swearing are gone. RULES:\n"
    "1. Keep the SAME language and script as the input.\n"
    "2. Keep every fact: the problem, places, village, ward, landmark, names, numbers, dates, who did what.\n"
    "3. Keep genuine allegations against a person or office (for example 'the officer did not come'), but state them politely and plainly.\n"
    "4. Do not add anything, do not guess, do not soften the problem itself, do not summarise.\n"
    "5. If nothing meaningful remains after removing abuse, return an empty string.\n"
    "Return ONLY JSON: {\"rewritten\": \"...\"}"
)


def _loads_json(raw: Optional[str]) -> Optional[dict]:
    if not raw:
        return None
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                data = json.loads(m.group(0))
                return data if isinstance(data, dict) else None
            except Exception:
                return None
    return None


def _words(text: str) -> List[str]:
    return [w.strip(_PUNCT) for w in text.split() if w.strip(_PUNCT)]


def _same_word(a: str, b: str) -> bool:
    a, b = a.casefold(), b.casefold()
    if a == b:
        return True
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= max(3, min(len(a), len(b)) - 2)   # inflected forms (suffix changes) still match


def check_rewrite(original: str, rewritten: str, blocked: set) -> Optional[str]:
    """Return None when the rewrite is safe, otherwise the reason it is rejected."""
    if not rewritten or not rewritten.strip():
        return "empty"
    r = rewritten.strip()
    if len(r) > 1.6 * len(original) + 20:
        return "much longer than the original"
    if len(r) < 0.25 * len(original):
        return "much shorter than the original"
    if find_hits(r, blocked):
        return "still contains a listed word"
    for num in re.findall(r"\d+", original):
        if num not in r:
            return "a number was lost"
    hits = {h.casefold() for h in find_hits(original, blocked)}
    rw = _words(r)
    kept_original = [w for w in _words(original) if w.casefold() not in hits and not _is_blocked(w.casefold(), blocked)]
    names = [w for w in kept_original if w[:1].isupper() and len(w) >= 3]
    for n in names:
        if not any(_same_word(n, x) for x in rw):
            return f"name lost: {n}"
    content = [w for w in kept_original if len(w) >= (4 if w.isascii() else 3)]
    if content:
        present = sum(1 for w in content if any(_same_word(w, x) for x in rw))
        if present / len(content) < 0.6:
            return "too many meaningful words lost"
    return None


async def rewrite_abusive(text: Optional[str], blocked: set, language: str = "en", llm=None) -> RewriteResult:
    """Clean abusive language out of `text` (see the module note for the order of methods)."""
    if not text:
        return RewriteResult(text)
    hits = find_hits(text, blocked)
    if not hits:
        return RewriteResult(text, "none", 0)
    rejected = None
    if llm is not None and getattr(llm, "available", False):
        payload = json.dumps({"language": language, "abusive_words_found": hits[:12], "text": text}, ensure_ascii=False)
        data = _loads_json(await llm.complete_json(REWRITE_SYSTEM, payload))
        candidate = (data or {}).get("rewritten") if data else None
        if isinstance(candidate, str):
            rejected = check_rewrite(text, candidate, blocked)
            if rejected is None:
                return RewriteResult(re.sub(r"\s+", " ", candidate).strip(), "ai_rewrite", len(hits))
        else:
            rejected = "no usable AI answer"
    clean, removed = filter_text(text, blocked)
    return RewriteResult(clean, "word_removal", removed or len(hits), rejected)
