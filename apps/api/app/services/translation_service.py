"""S-06: translate a complaint for an official (Kannada, Hindi or English) on demand.

- The original description and transcript are NEVER replaced; a translation is stored beside them and cached.
- An AI model is required. Without one the caller gets a clear 503 (nothing is invented).
- Safeguards: the translation must not be empty and every number of the source must still be present.
"""
import json
import re
from typing import Optional, Dict, Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Complaint, ComplaintTranslation
from app.providers.ai import get_llm
from app.services.profanity import _loads_json

LANG_NAMES = {"kn": "Kannada", "hi": "Hindi", "en": "English"}

SYSTEM = (
    "You translate a citizen's complaint for a village-office official. Translate faithfully into the TARGET language.\n"
    "Keep every fact, name, place, number and date. Do not add, summarise, explain or soften anything. "
    "Keep place names and personal names recognisable (transliterate them if the script differs).\n"
    "Return ONLY JSON: {\"description\": \"...\", \"transcript\": \"...\"}. "
    "If the input 'transcript' is empty, return an empty string for it."
)


def _numbers_kept(source: str, target: str) -> bool:
    return all(n in target for n in re.findall(r"\d+", source or ""))


def _out(c: Complaint, lang: str, row: Optional[ComplaintTranslation], cached: bool, same_language: bool = False) -> Dict[str, Any]:
    return {
        "complaint_id": c.id, "ticket_id": c.ticket_id, "target_language": lang, "source_language": c.language,
        "original_description": c.clean_description, "original_transcript": c.original_transcript,
        "description": c.clean_description if same_language else (row.description if row else None),
        "transcript": c.original_transcript if same_language else (row.transcript if row else None),
        "provider": None if same_language else (row.provider if row else None), "cached": cached, "same_language": same_language,
    }


async def translate_complaint(db: AsyncSession, c: Complaint, lang: str) -> Dict[str, Any]:
    if lang not in LANG_NAMES:
        raise HTTPException(status_code=422, detail="Language must be kn, hi or en")
    if (c.language or "en") == lang:
        return _out(c, lang, None, cached=False, same_language=True)   # nothing to translate
    row = (await db.execute(select(ComplaintTranslation).where(ComplaintTranslation.complaint_id == c.id,
                                                              ComplaintTranslation.target_language == lang))).scalars().first()
    if row:
        return _out(c, lang, row, cached=True)
    llm = get_llm()
    if not llm.available:
        raise HTTPException(status_code=503, detail="Translation needs an AI provider (set LLM_PROVIDER and its key in apps/api/.env)")
    payload = json.dumps({"source_language": LANG_NAMES.get(c.language or "en", c.language), "target_language": LANG_NAMES[lang],
                          "description": c.clean_description or "", "transcript": c.original_transcript or ""}, ensure_ascii=False)
    data = _loads_json(await llm.complete_json(SYSTEM, payload))
    desc = (data or {}).get("description") if data else None
    trans = (data or {}).get("transcript") if data else None
    if not isinstance(desc, str) or not desc.strip():
        raise HTTPException(status_code=502, detail="The translation service gave no usable answer. Try again.")
    if not _numbers_kept(c.clean_description, desc):
        raise HTTPException(status_code=502, detail="The translation lost a number from the complaint and was rejected. Try again.")
    trans = trans.strip() if isinstance(trans, str) and c.original_transcript else None
    if trans and not _numbers_kept(c.original_transcript, trans):
        trans = None   # a bad transcript translation is dropped; the original transcript is still shown
    row = ComplaintTranslation(complaint_id=c.id, target_language=lang, description=desc.strip(), transcript=trans, provider=llm.name)
    db.add(row)
    await db.commit()
    return _out(c, lang, row, cached=False)
