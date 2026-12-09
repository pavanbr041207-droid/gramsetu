"""Suggests (never applies) duplicate links. A human decides.

KI-16: similarity is now about MEANING, not only shared words. A pair is scored by the best of:
  1. shared words (as before)
  2. shared character triples (so Kannada/Hindi spelling and suffix variants still match)
  3. shared CIVIC CONCEPTS (a small synonym map: 'clogged' = 'blocked', 'gutter' = 'drain', 'lamp' = 'light', ...)
     on the English version of the complaint (its stored English summary, or the text itself when it is English),
     so a Kannada complaint and an English complaint about the same drain can match.
Optionally (DUPLICATE_LLM_JUDGE=true) the AI model decides borderline pairs. Landmark and ward still add to the score.
"""
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Optional, Set

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import Complaint, ComplaintDuplicateLink
from app.providers.ai import get_llm
from app.services.profanity import _loads_json
from app.services.understanding import tokens, token_matches

WINDOW_DAYS = 14
THRESHOLD = 0.45   # default; settings.DUPLICATE_THRESHOLD overrides

# word -> concept. Small on purpose: easy to read, extend and test. Words not listed still match by shared words / triples.
CONCEPTS = {
    "block": "block", "blocked": "block", "blocking": "block", "clog": "block", "clogged": "block", "choke": "block", "choked": "block",
    "jam": "block", "jammed": "block", "stuck": "block", "overflow": "overflow", "overflowing": "overflow", "overflows": "overflow", "flooded": "overflow", "flooding": "overflow",
    "drain": "drain", "drains": "drain", "drainage": "drain", "gutter": "drain", "sewer": "drain", "sewage": "drain", "sewerage": "drain", "canal": "drain",
    "light": "light", "lights": "light", "lamp": "light", "lamps": "light", "bulb": "light", "streetlight": "light", "streetlights": "light", "dark": "light",
    "road": "road", "roads": "road", "street": "road", "lane": "road", "pothole": "pothole", "potholes": "pothole", "crater": "pothole", "hole": "pothole", "holes": "pothole",
    "garbage": "waste", "trash": "waste", "waste": "waste", "rubbish": "waste", "litter": "waste", "dump": "waste", "dumped": "waste", "dustbin": "waste",
    "water": "water", "tap": "water", "taps": "water", "pipe": "water", "pipeline": "water", "supply": "water", "borewell": "water", "leak": "leak", "leaking": "leak", "leakage": "leak",
    "broken": "broken", "damaged": "broken", "damage": "broken", "defective": "broken", "faulty": "broken", "failed": "broken", "collapsed": "broken", "cracked": "broken",
    "smell": "smell", "stink": "smell", "stench": "smell", "odour": "smell", "odor": "smell", "mosquito": "mosquito", "mosquitoes": "mosquito", "stagnant": "stagnant",
    "school": "school", "temple": "temple", "hospital": "hospital", "toilet": "toilet", "toilets": "toilet", "latrine": "toilet",
}
STOP = {"the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "of", "to", "and", "near", "since", "for", "it", "this", "that", "has", "have", "been",
        "not", "no", "there", "with", "from", "by", "my", "our", "please", "very", "from", "days", "day", "week", "weeks"}
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def _clean(text: Optional[str]) -> str:
    return re.sub(r"[\s.,;:!?()\"'“”‘’।|/\\\-–—_]+", "", (text or "").casefold())   # keeps Indic vowel signs; drops spaces and punctuation


def _cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[k] * b[k] for k in a if k in b)
    na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def ngram_similarity(a: Optional[str], b: Optional[str], n: int = 3) -> float:
    ca, cb = _clean(a), _clean(b)
    if len(ca) < n or len(cb) < n:
        return 0.0
    return _cosine(Counter(ca[i:i + n] for i in range(len(ca) - n + 1)), Counter(cb[i:i + n] for i in range(len(cb) - n + 1)))


_PHRASES = [(re.compile(r"street\s*(?:light|lights|lamp|lamps)"), "streetlight"),
            (re.compile(r"(?:not|n't|never)\s+(?:working|work|works|functioning)|out of order|stopped working|doesn't work|does not work"), "broken")]


def concepts(text: Optional[str]) -> Set[str]:
    text = (text or "").casefold()
    for rx, rep in _PHRASES:   # multi-word expressions first, so 'street lamp' is a light (not a road) and 'not working' means broken
        text = rx.sub(f" {rep} ", text)
    out = set()
    for w in _WORD.findall(text):
        if w in STOP:
            continue
        out.add(CONCEPTS.get(w, w[:6] if len(w) > 6 else w))   # unknown words: a short stem, so 'blockage'/'blocked' style variants still meet
    return out


def concept_similarity(a: Optional[str], b: Optional[str]) -> float:
    ca, cb = concepts(a), concepts(b)
    return len(ca & cb) / len(ca | cb) if ca and cb else 0.0


def _english(c: Complaint) -> Optional[str]:
    if c.summary_translation_en:
        return c.summary_translation_en
    return c.clean_description if (c.language or "en") == "en" else None


def _similarity(a: Complaint, b: Complaint) -> float:
    ta = set(tokens(a.clean_description)); tb = set(tokens(b.clean_description))
    jac = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    text = max(jac, ngram_similarity(a.clean_description, b.clean_description))
    ea, eb = _english(a), _english(b)
    meaning = concept_similarity(ea, eb) if (ea and eb) else 0.0
    lm = 0.0
    if a.landmark and b.landmark:
        la, lb = tokens(a.landmark), tokens(b.landmark)
        if la and lb:
            lm = sum(1 for x in la if any(token_matches(x, y) for y in lb)) / max(len(la), len(lb))
    ward = 1.0 if (a.ward_id and a.ward_id == b.ward_id) else 0.0
    return round(0.5 * max(text, meaning) + 0.35 * lm + 0.15 * ward, 3)


JUDGE_SYSTEM = ("Two citizen complaints from the same village are given. Decide if they describe the SAME physical problem at the SAME place "
                "(so one visit by an officer would fix both). Different problems or different places are NOT the same. "
                'Return ONLY JSON: {"same_problem": true|false}')


async def _llm_says_same(a: Complaint, b: Complaint) -> bool:
    llm = get_llm()
    if not llm.available:
        return False
    payload = json.dumps({"a": {"text": a.clean_description, "landmark": a.landmark}, "b": {"text": b.clean_description, "landmark": b.landmark}}, ensure_ascii=False)
    data = _loads_json(await llm.complete_json(JUDGE_SYSTEM, payload))
    return bool(data and data.get("same_problem") is True)


async def suggest_duplicates(db: AsyncSession, complaint: Complaint) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)
    rows = (await db.execute(select(Complaint).where(
        Complaint.id != complaint.id, Complaint.village_id == complaint.village_id,
        Complaint.category == complaint.category, Complaint.status.notin_(["CLOSED"]),
        Complaint.created_at >= since))).scalars().all()
    threshold = settings.DUPLICATE_THRESHOLD
    n = 0
    for other in rows:
        score = _similarity(complaint, other)
        if score < threshold and settings.DUPLICATE_LLM_JUDGE and score >= threshold * 0.6 and await _llm_says_same(complaint, other):
            score = max(score, threshold)   # the model judged a borderline pair to be the same problem
        if score < threshold:
            continue
        exists = (await db.execute(select(ComplaintDuplicateLink).where(or_(
            and_(ComplaintDuplicateLink.complaint_id == complaint.id, ComplaintDuplicateLink.candidate_id == other.id),
            and_(ComplaintDuplicateLink.complaint_id == other.id, ComplaintDuplicateLink.candidate_id == complaint.id))))).scalars().first()
        if not exists:
            db.add(ComplaintDuplicateLink(complaint_id=complaint.id, candidate_id=other.id, score=score))
            n += 1
    await db.flush()
    return n
