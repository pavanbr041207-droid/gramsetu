"""Complaint understanding: LLM extraction -> strict schema -> backend validation.

The LLM only *recommends*. The backend validates every field against the database and refuses
to keep any location, category or detail it cannot ground in the citizen's words.
Without an LLM, a conservative keyword fallback runs and ALWAYS flags the complaint for review.
"""
import json
import re
import difflib
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.entities import Village, Ward, ComplaintCategory, Department, RoutingRule
from app.services.profanity import load_blocked_words, rewrite_abusive
from app.providers.ai import get_llm


class ComplaintUnderstanding(BaseModel):
    model_config = ConfigDict(extra="ignore")
    language: Literal["kn", "hi", "en", "other"] = "other"
    intent: Literal["register_complaint", "question", "status_check", "unclear", "other"] = "unclear"
    category: Optional[str] = None
    original_transcript: str = ""
    cleaned_description: Optional[str] = None
    description_en: Optional[str] = None
    village: Optional[str] = None
    ward: Optional[int] = None
    landmark: Optional[str] = None
    urgency: Literal["low", "normal", "high", "critical"] = "normal"
    missing_fields: List[str] = Field(default_factory=list)
    needs_clarification: bool = False
    follow_up_question: Optional[str] = None
    multiple_issues: List[str] = Field(default_factory=list)
    contradictions: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


@dataclass
class Understood:
    ok: bool
    degraded: bool
    intent: str = "unclear"
    category: Optional[str] = None
    category_ambiguous: bool = False
    cleaned_description: Optional[str] = None
    description_en: Optional[str] = None
    village_id: Optional[str] = None
    village_name: Optional[str] = None
    ward_id: Optional[str] = None
    ward_name: Optional[str] = None
    landmark: Optional[str] = None
    urgency: str = "normal"
    language: Optional[str] = None
    confidence: float = 0.0
    follow_up_question: Optional[str] = None
    multiple_issues: List[str] = field(default_factory=list)
    contradictions: Optional[str] = None
    notes: List[str] = field(default_factory=list)


# ---------------------------------------------------------------- text helpers
_PUNCT = re.compile(r"[\s,.;:!?()\"'“”‘’।|/\\\-–—]+")
_ZW = re.compile("[\u200b\u200c\u200d]")


def tokens(text: str) -> List[str]:
    return [t for t in _PUNCT.split(_ZW.sub("", (text or "")).casefold()) if t]


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def token_matches(variant_tok: str, text_tok: str) -> bool:
    if variant_tok == text_tok:
        return True
    if len(variant_tok) >= 3 and _common_prefix(variant_tok, text_tok) >= max(3, len(variant_tok) - 1):
        return True
    return len(variant_tok) >= 4 and difflib.SequenceMatcher(None, variant_tok, text_tok).ratio() >= 0.85


def phrase_in_text(phrase: str, text_tokens: List[str]) -> bool:
    ptoks = tokens(phrase)
    if not ptoks:
        return False
    for i in range(len(text_tokens) - len(ptoks) + 1):
        if all(token_matches(p, text_tokens[i + j]) for j, p in enumerate(ptoks)):
            return True
    return False


def landmark_grounded(landmark: str, text_tokens: List[str]) -> bool:
    ltoks = tokens(landmark)
    if not ltoks:
        return False
    hit = sum(1 for lt in ltoks if any(token_matches(lt, tt) for tt in text_tokens))
    return hit / len(ltoks) >= 0.5


def village_variants(v: Village) -> List[str]:
    out = [v.name, v.name_kn, v.name_hi]
    out += list(v.aliases or [])
    return [x for x in out if x]


FILLERS = {
    "en": ["uh", "um", "ah", "you know", "actually", "basically", "i mean", "please sir", "sir", "madam", "arre", "hello"],
    "hi": ["अरे", "मतलब", "यानी", "हम्म", "भाई", "सर", "साहब", "कृपया सुनो"],
    "kn": ["ಅಂದ್ರೆ", "ನೋಡಿ", "ಸರ್", "ರೀ", "ಅಮ್ಮಾ"],
}


def strip_fillers(text: str, lang: str) -> str:
    out = " " + (text or "").strip() + " "
    for f in sorted(FILLERS.get(lang, []) + FILLERS["en"], key=len, reverse=True):
        out = re.sub(rf"(?<!\S){re.escape(f)}(?!\S)", " ", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", out, flags=re.IGNORECASE)  # repeated words
    return re.sub(r"\s+", " ", out).strip(" ,.")


# ---------------------------------------------------------------- fallback lexicon (word-start match)
LEXICON = {
    "DRAINAGE_SEWAGE": ["drain", "drainage", "sewage", "gutter", "sewer", "नाली", "सीवेज", "गटर", "ಚರಂಡಿ", "ಗಟಾರ", "ಒಳಚರಂಡಿ"],
    "WATER_SUPPLY": ["drinking water", "water supply", "water pipe", "pipeline", "tap", "borewell", "no water",
                     "पीने का पानी", "नल", "पानी नहीं", "पाइपलाइन", "ಕುಡಿಯುವ ನೀರು", "ನೀರು ಬರ", "ನಲ್ಲಿ", "ಪೈಪ್"],
    "ROADS": ["road", "pothole", "pavement", "सड़क", "गड्ढा", "ರಸ್ತೆ", "ಗುಂಡಿ"],
    "STREET_LIGHTING": ["street light", "streetlight", "street lights", "streetlights", "lamp", "bulb", "स्ट्रीट लाइट", "बत्ती", "ಬೀದಿ ದೀಪ", "ದೀಪ"],
    "WASTE_MANAGEMENT": ["garbage", "trash", "dustbin", "waste", "कचरा", "कूड़ा", "ಕಸ", "ತ್ಯಾಜ್ಯ"],
    "PUBLIC_HEALTH_SANITATION": ["mosquito", "dengue", "toilet", "sanitation", "foul smell", "मच्छर", "शौचालय", "ಸೊಳ್ಳೆ", "ಶೌಚಾಲಯ", "ದುರ್ವಾಸನೆ"],
    "PUBLIC_ASSETS": ["community hall", "anganwadi", "handpump", "park", "fence", "panchayat building", "आंगनवाड़ी", "हैंडपंप", "पंचायत भवन", "ಅಂಗನವಾಡಿ", "ಸಮುದಾಯ ಭವನ"],
    "CERTIFICATES_SERVICES": ["birth certificate", "death certificate", "caste certificate", "income certificate", "ration card", "certificate", "pension",
                              "जन्म प्रमाण", "मृत्यु प्रमाण", "जाति प्रमाण", "आय प्रमाण", "राशन कार्ड", "पेंशन", "प्रमाण पत्र",
                              "ಜನನ ಪ್ರಮಾಣ", "ಮರಣ ಪ್ರಮಾಣ", "ಜಾತಿ ಪ್ರಮಾಣ", "ಆದಾಯ ಪ್ರಮಾಣ", "ಪಡಿತರ", "ಪಿಂಚಣಿ", "ಪ್ರಮಾಣ ಪತ್ರ"],
}


def keyword_categories(text_tokens: List[str], active_codes: set) -> List[str]:
    hits = []
    for code, kws in LEXICON.items():
        if code in active_codes and any(phrase_in_text(k, text_tokens) for k in kws):
            hits.append(code)
    return hits


# ---------------------------------------------------------------- resolution against DB
async def load_context(db: AsyncSession, gram_panchayat_id: Optional[str] = None):
    cq = await db.execute(select(ComplaintCategory).where(ComplaintCategory.is_active == True).order_by(ComplaintCategory.sort_order))
    cats = cq.scalars().all()
    vq = select(Village).where(Village.is_active == True).options(selectinload(Village.wards))
    if gram_panchayat_id:
        vq = vq.where(Village.gram_panchayat_id == gram_panchayat_id)
    villages = (await db.execute(vq)).scalars().all()
    return cats, villages


async def department_map(db: AsyncSession) -> Dict[str, Dict[str, str]]:
    """category code -> department that the administrator's routing rule sends it to (name + what it handles)."""
    rows = (await db.execute(select(RoutingRule.category, Department.name, Department.responsibilities, Department.description)
                             .join(Department, Department.id == RoutingRule.department_id)
                             .where(RoutingRule.is_active == True, Department.is_active == True))).all()
    return {c: {"department": n, "responsibilities": (r or d or "")} for c, n, r, d in rows}


def resolve_village(candidate: Optional[str], villages: List[Village], transcript_tokens: List[str],
                    require_in_transcript: bool = True) -> Optional[Village]:
    """Match against configured villages (any script/alias). Never guesses; never picks a default."""
    matches = []
    for v in villages:
        variants = village_variants(v)
        by_candidate = bool(candidate) and any(tokens(candidate) == tokens(x) or phrase_in_text(x, tokens(candidate)) for x in variants)
        in_text = any(phrase_in_text(x, transcript_tokens) for x in variants)
        if (by_candidate and (in_text or not require_in_transcript)) or (candidate is None and in_text):
            matches.append(v)
    return matches[0] if len(matches) == 1 else None  # ambiguous -> ask


# ---------------------------------------------------------------- prompt
SYSTEM_PROMPT = """You extract structured data from a rural citizen's spoken civic complaint to a Gram Panchayat in Karnataka, India.
The citizen speaks Kannada, Hindi or English (often mixed, with local expressions). The transcript may contain speech-recognition errors.

RULES:
- Output ONLY one JSON object. No prose, no markdown.
- NEVER invent facts, places, villages, ward numbers or details that are not in the transcript or previous data. Use null when unknown.
- Keep names of villages and landmarks exactly in the language/script the citizen used.
- cleaned_description: ONE or TWO short factual sentences in the SAME language as the citizen, removing fillers, keeping meaning, locations and key details. Do not add severity or causes the citizen did not say.
- description_en: same meaning in English (for officials). Do not change names.
- category: choose exactly one code from the provided list, or null if unclear. If the citizen reports a service request (certificate, pension, ration card) use the matching code if provided.
- intent: register_complaint | question | status_check | unclear | other.
- multiple_issues: if several separate problems are reported, list each in short form (cleaned_description covers the main one).
- If the citizen corrects earlier details, apply the correction using previous_data.
- follow_up_question: only if something important is genuinely missing (e.g. is it continuous or only in rain?), written in the citizen's language, one short question. Never ask for something already given.
- Each category lists the department that handles it (handled_by) and what that department is responsible for. Choose the category whose department would actually fix the problem described, using its responsibilities, not just matching words.
- Never repeat abusive words, slurs or insults in cleaned_description or description_en; keep only the factual complaint.
- Never ask the citizen to pick a category or department. If you cannot tell, set category to null.
- confidence: 0..1 for how sure you are that category and description match what was said.
JSON keys: language, intent, category, original_transcript, cleaned_description, description_en, village, ward, landmark, urgency(low|normal|high|critical), missing_fields[], needs_clarification, follow_up_question, multiple_issues[], contradictions, confidence."""


def _extract_json(raw: str) -> Optional[dict]:
    if not raw:
        return None
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None


async def understand(
    db: AsyncSession,
    transcript: str,
    language: str,
    previous: Dict[str, Any],
    gram_panchayat_id: Optional[str] = None,
    locked_village_id: Optional[str] = None,
    is_correction: bool = False,
) -> Understood:
    cats, villages = await load_context(db, gram_panchayat_id)
    active_codes = {c.code for c in cats}
    full_text = " ".join(x for x in [previous.get("original_transcript"), transcript] if x)
    ttoks = tokens(full_text)

    dept_info = await department_map(db)
    blocked = await load_blocked_words(db)
    llm = get_llm()
    parsed: Optional[ComplaintUnderstanding] = None
    if llm.available:
        payload = {
            "transcript": transcript,
            "selected_language": language,
            "previous_data": {k: previous.get(k) for k in ("category", "cleaned_description", "village_name", "ward_name", "landmark") if previous.get(k)},
            "is_correction": is_correction,
            "categories": [{"code": c.code, "meaning": c.description or c.name_en,
                            "handled_by": dept_info.get(c.code, {}).get("department"),
                            "department_responsibilities": dept_info.get(c.code, {}).get("responsibilities")} for c in cats],
            "villages": [v.name for v in villages],
        }
        for _attempt in range(2):
            raw = await llm.complete_json(SYSTEM_PROMPT, json.dumps(payload, ensure_ascii=False))
            data = _extract_json(raw or "")
            if data:
                try:
                    parsed = ComplaintUnderstanding.model_validate(data)
                    break
                except ValidationError:
                    parsed = None

    u = Understood(ok=True, degraded=parsed is None)
    # ------------------------------------------------ village (never guessed, never defaulted)
    locked = next((v for v in villages if v.id == locked_village_id), None) if locked_village_id else None
    village = locked or resolve_village(parsed.village if parsed else None, villages, ttoks)
    if not village and previous.get("village_id"):
        village = next((v for v in villages if v.id == previous["village_id"]), None)
    if village:
        u.village_id, u.village_name = village.id, village.name
        ward_no = parsed.ward if parsed else None
        if ward_no is None:
            m = re.search(r"(?:ward|वार्ड|ವಾರ್ಡ್)\s*(?:no\.?|number|नंबर|ಸಂಖ್ಯೆ)?\s*(\d{1,2})", full_text, re.IGNORECASE)
            ward_no = int(m.group(1)) if m else None
        if ward_no is not None:
            w = next((w for w in village.wards if w.ward_number == ward_no), None)
            if w:
                u.ward_id, u.ward_name = w.id, w.ward_name
            else:
                u.notes.append("ward_not_found")  # never invent a ward

    # ------------------------------------------------ landmark must be grounded in citizen's words
    lm = parsed.landmark if parsed else None
    if lm and landmark_grounded(lm, ttoks):
        u.landmark = lm.strip()
    elif lm:
        u.notes.append("landmark_dropped_ungrounded")
    if not u.landmark and previous.get("landmark"):
        u.landmark = previous["landmark"]

    if parsed:
        u.intent = parsed.intent
        u.language = parsed.language if parsed.language in ("kn", "hi", "en") else None
        u.urgency = parsed.urgency
        u.confidence = parsed.confidence
        u.contradictions = parsed.contradictions
        u.multiple_issues = [m for m in parsed.multiple_issues if m][:5]
        u.follow_up_question = (parsed.follow_up_question or "").strip() or None
        # category validated against configured list
        if parsed.category in active_codes:
            u.category = parsed.category
        elif parsed.category:
            u.notes.append("category_rejected_not_configured")
        u.cleaned_description = (parsed.cleaned_description or "").strip() or None
        u.description_en = (parsed.description_en or "").strip() or None
    else:
        # ---------------- conservative fallback: flags for review, never invents
        stripped = strip_fillers(transcript, language)
        hits = keyword_categories(tokens(transcript), active_codes)
        u.intent = "register_complaint" if len(stripped.split()) >= 3 else "unclear"
        if len(hits) == 1:
            u.category, u.confidence = hits[0], 0.5
        elif len(hits) > 1:
            u.category_ambiguous, u.confidence = True, 0.3
        else:
            u.confidence = 0.2
        # description = the citizen's own words minus fillers (nothing added)
        u.cleaned_description = stripped or None
        u.notes.append("fallback_no_llm")

    if not u.category and previous.get("category"):
        u.category = previous["category"]
    if previous.get("cleaned_description") and not is_correction and not parsed:
        u.cleaned_description = f"{previous['cleaned_description']} {u.cleaned_description or ''}".strip()
    if u.cleaned_description is None:
        u.cleaned_description = previous.get("cleaned_description")
    # abusive words never reach the spoken read-back or the stored description (original transcript/audio stay untouched)
    # S-06: the AI rewrites only the abusive part and keeps the meaning; word removal is the safe fallback
    rw_lang = u.language or (language if language in ("kn", "hi", "en") else "en")
    rw = await rewrite_abusive(u.cleaned_description, blocked, rw_lang, llm)
    u.cleaned_description = rw.text
    if rw.method != "none":
        u.notes.append("abuse_rewritten_by_ai" if rw.method == "ai_rewrite" else "abuse_words_removed")
    rw_en = await rewrite_abusive(u.description_en, blocked, "en", llm)
    u.description_en = rw_en.text
    if u.confidence < settings.LLM_MIN_CONFIDENCE:
        u.degraded = True
    return u
