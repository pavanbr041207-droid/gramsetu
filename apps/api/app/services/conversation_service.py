"""Voice/text conversation orchestrator.

States: LISTENING -> (audio) -> ASKING_CLARIFICATION | CONFIRMATION | TRANSCRIPTION_FAILED -> SUCCESS | CANCELLED
The AI proposes; this service validates. A complaint is created ONLY by an explicit citizen confirmation
(confirm button, or a spoken yes while in CONFIRMATION). Original audio is linked, never altered.
"""
import re
import secrets
from typing import Optional, Dict, Any, List

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.entities import (
    ConversationSession, ConversationMessage, Village, AudioRecording, ComplaintCategory,
)
from app.schemas.schemas import ConversationSessionOut, ComplaintCreate, _norm_phone
from app.services.complaint_service import complaint_service
from app.services.messages import msg, PENDING_REVIEW_LABEL
from app.services.understanding import (
    understand, tokens, resolve_village, load_context, phrase_in_text, Understood,
)

CONFIRM_WORDS = {
    "en": {"yes", "yeah", "yep", "confirm", "confirmed", "correct", "right", "ok", "okay", "register", "submit", "proceed"},
    "hi": {"हाँ", "हां", "जी", "ठीक", "सही", "पुष्टि", "दर्ज", "haan", "han", "theek", "sahi"},
    "kn": {"ಹೌದು", "ಹಾ", "ಹೂಂ", "ಸರಿ", "ಖಚಿತ", "ನೋಂದಾಯಿಸಿ", "ಒಪ್ಪಿಗೆ", "houdu", "sari"},
}
REJECT_WORDS = {
    "en": {"no", "nope", "wrong", "incorrect", "cancel", "change", "again", "redo", "not"},
    "hi": {"नहीं", "ग़लत", "गलत", "रद्द", "बदलो", "फिर", "दोबारा", "nahi", "nahin", "galat"},
    "kn": {"ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು", "ರದ್ದು", "ಬದಲಾಯಿಸಿ", "ಮತ್ತೆ", "illa", "beda", "thappu"},
}
TICKET_RE = re.compile(r"GS-\d{4}-\d{4,6}", re.IGNORECASE)


def classify_confirmation(text: str, lang: str) -> str:
    """confirm | reject | unknown. Whole-token matching; rejection wins; long statements are never a 'yes'."""
    toks = tokens(text)
    if not toks or len(toks) > 6:
        return "unknown"
    langs = {lang, "en"}
    if any(t in REJECT_WORDS[l] for l in langs for t in toks):
        return "reject"
    if any(t in CONFIRM_WORDS[l] for l in langs for t in toks):
        return "confirm"
    return "unknown"


class ConversationService:
    # ------------------------------------------------------------ session
    @staticmethod
    async def create_session(db: AsyncSession, channel: str = "WEB_VOICE", caller_phone: Optional[str] = None,
                             language: str = "en", village_code: Optional[str] = None,
                             gram_panchayat_id: Optional[str] = None) -> ConversationSession:
        if language not in settings.SUPPORTED_LANGUAGES:
            language = settings.DEFAULT_LANGUAGE
        locked_id = None
        if village_code:
            v = (await db.execute(select(Village).where(Village.code == village_code, Village.is_active == True))).scalars().first()
            if not v:
                raise HTTPException(status_code=404, detail="Unknown village")
            locked_id, gram_panchayat_id = v.id, v.gram_panchayat_id or gram_panchayat_id
        session = ConversationSession(
            session_token=secrets.token_urlsafe(24), channel=channel, caller_phone=caller_phone,
            current_state="LISTENING", language=language, gram_panchayat_id=gram_panchayat_id,
            locked_village_id=locked_id, collected_data={"language": language, "intent": "REPORT_COMPLAINT"}, missing_fields=[])
        if locked_id:
            session.collected_data = {**session.collected_data, "village_id": locked_id, "village_name": v.name}
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def get_session(db: AsyncSession, token: str) -> ConversationSession:
        s = (await db.execute(select(ConversationSession).where(ConversationSession.session_token == token))).scalars().first()
        if not s:
            raise HTTPException(status_code=404, detail="Session not found")  # never auto-create from unknown token
        return s

    @staticmethod
    async def _audio(db, session) -> Optional[AudioRecording]:
        if not session.audio_id:
            return None
        return (await db.execute(select(AudioRecording).where(AudioRecording.id == session.audio_id))).scalars().first()

    @staticmethod
    def _actions(session: ConversationSession, data: Dict[str, Any]) -> List[str]:
        st = session.current_state
        if st == "LISTENING":
            return ["record", "type_text", "cancel"]
        if st == "ASKING_CLARIFICATION":
            mf = (session.missing_fields or [""])[0]
            return {"village": ["choose_village", "record", "type_text", "cancel"],
                    "category": ["choose_category", "cancel"],
                    "landmark": ["answer", "skip", "record", "cancel"]}.get(mf, ["answer", "record", "type_text", "cancel"])
        if st == "CONFIRMATION":
            return ["confirm", "edit", "repeat", "rerecord", "cancel"]
        if st == "TRANSCRIPTION_FAILED":
            return ["retry", "type_text", "rerecord", "submit_for_review", "cancel"]
        return []

    @staticmethod
    async def _out(db, session, system_response: Optional[str] = None) -> ConversationSessionOut:
        data = dict(session.collected_data or {})
        rec = await ConversationService._audio(db, session)
        ticket = data.get("ticket_id")
        return ConversationSessionOut(
            id=session.id, session_token=session.session_token, channel=session.channel,
            current_state=session.current_state, language=session.language or "en", collected_data=data,
            missing_fields=session.missing_fields or [], clarification_prompt=session.clarification_prompt,
            confidence_score=session.confidence_score or 0.0, complaint_id=session.complaint_id, ticket_id=ticket,
            system_response=system_response or session.clarification_prompt, audio_id=session.audio_id,
            transcription_status=rec.transcription_status if rec else None,
            transcript=(rec.transcript_original if rec else None), needs_review=bool(data.get("needs_review")),
            allowed_actions=ConversationService._actions(session, data))

    @staticmethod
    async def _say(db, session, text: str):
        session.clarification_prompt = text
        db.add(ConversationMessage(session_id=session.id, sender="SYSTEM", text=text))

    # ------------------------------------------------------------ flow control
    @staticmethod
    async def _category_name(db, code: Optional[str], lang: str) -> str:
        if not code:
            return ""
        c = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == code))).scalars().first()
        if not c:
            return code
        return {"kn": c.name_kn, "hi": c.name_hi}.get(lang) or c.name_en

    @staticmethod
    async def _advance(db, session: ConversationSession):
        """Decide the next question or move to confirmation. Asks only for what is genuinely missing."""
        data = dict(session.collected_data or {})
        lang = session.language or "en"
        session.missing_fields = []
        if not data.get("cleaned_description"):
            session.current_state = "LISTENING"
            await ConversationService._say(db, session, msg("greeting", lang))
        elif not data.get("village_id"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["village"]
            await ConversationService._say(db, session, msg("ask_village", lang))
        elif not data.get("category"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["category"]
            await ConversationService._say(db, session, msg("ask_category", lang))
        elif not data.get("landmark") and not data.get("asked_landmark"):
            data["asked_landmark"] = True
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["landmark"]
            await ConversationService._say(db, session, msg("ask_landmark", lang))
        elif data.get("pending_follow_up"):
            q = data.pop("pending_follow_up")
            data["asked_extra"] = True
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["detail"]
            await ConversationService._say(db, session, q)
        else:
            session.current_state = "CONFIRMATION"
            cat_name = await ConversationService._category_name(db, data.get("category"), lang)
            text = msg("readback", lang, summary=data["cleaned_description"], village=data.get("village_name", ""),
                       ctype=msg("readback_type", lang, category=cat_name),
                       landmark=msg("readback_landmark", lang, landmark=data["landmark"]) if data.get("landmark") else "")
            if data.get("needs_review"):
                text += msg("readback_review", lang)
            if data.get("other_issues"):
                text += msg("other_issues", lang)
            await ConversationService._say(db, session, text)
        session.collected_data = data
        session.confidence_score = float(data.get("confidence") or 0.0)

    @staticmethod
    def _merge(session: ConversationSession, u: Understood, transcript: str, source: str):
        data = dict(session.collected_data or {})
        prev = data.get("original_transcript")
        data["original_transcript"] = f"{prev} | {transcript}" if prev else transcript
        data["transcript_source"] = source
        if u.cleaned_description:
            data["ai_summary"] = u.cleaned_description          # AI proposal, kept separate
            if not data.get("citizen_edited"):
                data["cleaned_description"] = u.cleaned_description
        if u.description_en: data["description_en"] = u.description_en
        if u.category: data["category"] = u.category
        if u.village_id: data["village_id"], data["village_name"] = u.village_id, u.village_name
        if u.ward_id: data["ward_id"], data["ward_name"] = u.ward_id, u.ward_name
        if u.landmark: data["landmark"] = u.landmark
        data["urgency"] = u.urgency
        data["confidence"] = round(u.confidence, 2)
        data["degraded"] = u.degraded
        data["needs_review"] = bool(u.degraded) or bool(data.get("needs_review"))
        data["review_reason"] = ("Low AI confidence or AI unavailable - officer should verify category and description"
                                 if data["needs_review"] else None)
        if u.multiple_issues and len(u.multiple_issues) > 1:
            data["other_issues"] = u.multiple_issues[1:]
        if u.follow_up_question and not data.get("asked_extra") and not u.degraded:
            data["pending_follow_up"] = u.follow_up_question
        session.collected_data = data

    # ------------------------------------------------------------ inputs
    @staticmethod
    async def handle_transcript(db: AsyncSession, session: ConversationSession, text: str, source: str) -> ConversationSessionOut:
        lang = session.language or "en"
        text = (text or "").strip()
        db.add(ConversationMessage(session_id=session.id, sender="USER", text=text or "(empty)"))
        if not text:
            await ConversationService._say(db, session, msg("empty_speech", lang))
            await db.commit()
            return await ConversationService._out(db, session)

        data = dict(session.collected_data or {})
        m = TICKET_RE.search(text)
        if m:  # status lookup by voice: public-safe info only
            c = await complaint_service.get_complaint_by_id(db, m.group(0).upper())
            reply = (f"Complaint {c.ticket_id}: status {c.status}." if c else "Complaint number not found.")
            await ConversationService._say(db, session, reply)
            await db.commit()
            return await ConversationService._out(db, session)

        state, missing = session.current_state, (session.missing_fields or [])
        # --- spoken confirmation / rejection while reviewing the read-back
        if state == "CONFIRMATION":
            intent = classify_confirmation(text, lang)
            if intent == "confirm":
                return await ConversationService.confirm(db, session.session_token, via_voice=True)
            if intent == "reject":
                return await ConversationService.rerecord(db, session.session_token)
        # --- deterministic answers to a pending single question (works without any AI)
        if state == "ASKING_CLARIFICATION" and missing == ["landmark"]:
            data["landmark"] = text[:120]
            session.collected_data = data
            await ConversationService._advance(db, session)
            await db.commit()
            return await ConversationService._out(db, session)
        if state == "ASKING_CLARIFICATION" and missing == ["village"]:
            cats, villages = await load_context(db, session.gram_panchayat_id)
            v = resolve_village(None, villages, tokens(text))
            if v:
                data["village_id"], data["village_name"] = v.id, v.name
                session.collected_data = data
                await ConversationService._advance(db, session)
                await db.commit()
                return await ConversationService._out(db, session)

        # --- AI understanding (recommendation only)
        u = await understand(db, text, lang, data, session.gram_panchayat_id, session.locked_village_id,
                             is_correction=(state == "CONFIRMATION"))
        has_desc = bool(data.get("cleaned_description"))
        if not has_desc and (u.intent in ("question", "status_check", "other")
                             or (u.intent == "unclear" and len(text.split()) < 3)):
            await ConversationService._say(db, session, msg("not_a_complaint", lang))
            await db.commit()
            return await ConversationService._out(db, session)
        ConversationService._merge(session, u, text, source)
        await ConversationService._advance(db, session)
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def process_speech_turn(db: AsyncSession, session_token: str, user_text: str,
                                  audio_url: Optional[str] = None) -> ConversationSessionOut:
        """Typed text or telephony transcript."""
        session = await ConversationService.get_session(db, session_token)
        return await ConversationService.handle_transcript(db, session, user_text, "typed")

    @staticmethod
    async def handle_audio(db: AsyncSession, session: ConversationSession, rec: AudioRecording) -> ConversationSessionOut:
        lang = session.language or "en"
        session.audio_id = rec.id
        db.add(ConversationMessage(session_id=session.id, sender="USER", text="[voice recording]", audio_url=rec.id))
        if rec.transcription_status != "SUCCEEDED":
            session.current_state, session.missing_fields = "TRANSCRIPTION_FAILED", []
            await ConversationService._say(db, session, msg("transcription_failed" if rec.transcription_status != "EMPTY" else "empty_speech", lang))
            await db.commit()
            return await ConversationService._out(db, session)
        return await ConversationService.handle_transcript(db, session, rec.transcript_original, "audio")

    # ------------------------------------------------------------ explicit actions
    @staticmethod
    async def clarify(db, token: str, field: str, value: str) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        lang, data = session.language or "en", dict(session.collected_data or {})
        cats, villages = await load_context(db, session.gram_panchayat_id)
        if field == "village":
            v = next((x for x in villages if x.id == value or value.casefold() in [n.casefold() for n in [x.name, x.code, x.name_kn or "", x.name_hi or ""] if n]), None)
            if not v or (session.locked_village_id and v.id != session.locked_village_id):
                await ConversationService._say(db, session, msg("invalid_village", lang))
                await db.commit()
                return await ConversationService._out(db, session)
            data["village_id"], data["village_name"] = v.id, v.name
            data.pop("ward_id", None); data.pop("ward_name", None)
        elif field == "ward":
            v = next((x for x in villages if x.id == data.get("village_id")), None)
            w = next((w for w in (v.wards if v else []) if w.id == value or str(w.ward_number) == value), None)
            if not w:
                await ConversationService._say(db, session, msg("invalid_field", lang))
                await db.commit()
                return await ConversationService._out(db, session)
            data["ward_id"], data["ward_name"] = w.id, w.ward_name
        elif field == "category":
            if value not in {c.code for c in cats}:
                await ConversationService._say(db, session, msg("invalid_field", lang))
                await db.commit()
                return await ConversationService._out(db, session)
            data["category"] = value
            data["category_chosen_by_citizen"] = True
        elif field == "landmark":
            data["asked_landmark"] = True
            if value != "__skip__":
                data["landmark"] = value.strip()[:120]
        else:
            raise HTTPException(status_code=422, detail="Unknown field")
        session.collected_data = data
        await ConversationService._advance(db, session)
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def edit_description(db, token: str, description: str) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        data = dict(session.collected_data or {})
        data["cleaned_description"], data["citizen_edited"] = description.strip(), True   # citizen-authored; ai_summary untouched
        session.collected_data = data
        await ConversationService._advance(db, session)
        await ConversationService._say(db, session, msg("edited", session.language or "en") + " " + (session.clarification_prompt or ""))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def set_language(db, token: str, language: str) -> ConversationSessionOut:
        if language not in settings.SUPPORTED_LANGUAGES:
            raise HTTPException(status_code=422, detail="Unsupported language")
        session = await ConversationService.get_session(db, token)
        session.language = language
        if session.current_state not in ("SUCCESS", "CANCELLED"):
            await ConversationService._advance(db, session)
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def rerecord(db, token: str) -> ConversationSessionOut:
        """Start over. Earlier audio stays stored (never silently discarded); it just isn't linked."""
        session = await ConversationService.get_session(db, token)
        keep = {k: v for k, v in (session.collected_data or {}).items() if k in ("language", "village_id", "village_name") and session.locked_village_id}
        keep.update({"language": session.language, "intent": "REPORT_COMPLAINT"})
        session.collected_data, session.audio_id, session.missing_fields = keep, None, []
        session.current_state = "LISTENING"
        await ConversationService._say(db, session, msg("rerecord", session.language or "en"))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def cancel(db, token: str) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        session.current_state, session.missing_fields = "CANCELLED", []
        await ConversationService._say(db, session, msg("cancelled", session.language or "en"))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    def _contact(session, data, name, phone):
        name = (name or data.get("citizen_name") or ("Phone caller" if session.channel != "WEB_VOICE" else "")).strip()
        phone = phone or data.get("citizen_phone") or session.caller_phone
        if len(name) < 2 or not phone:
            return None, None
        try:
            return name, _norm_phone(phone)
        except ValueError:
            return None, None

    @staticmethod
    async def confirm(db, token: str, citizen_name: Optional[str] = None, citizen_phone: Optional[str] = None,
                      via_voice: bool = False) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        lang, data = session.language or "en", dict(session.collected_data or {})
        if session.complaint_id:   # idempotent: double tap / retry never creates two complaints
            return await ConversationService._out(db, session)
        if session.current_state != "CONFIRMATION":
            raise HTTPException(status_code=409, detail="Nothing to confirm yet")
        name, phone = ConversationService._contact(session, data, citizen_name, citizen_phone)
        if not name or not phone:
            await ConversationService._say(db, session, msg("need_contact", lang))
            await db.commit()
            out = await ConversationService._out(db, session)
            out.missing_fields = ["contact"]
            return out
        if not data.get("village_id") or not data.get("category") or not data.get("cleaned_description"):
            raise HTTPException(status_code=422, detail=msg("cannot_register", lang))
        data["citizen_name"], data["citizen_phone"] = name, phone
        session.current_state = "SUBMITTING"
        payload = ComplaintCreate(
            citizen_name=name, citizen_phone=phone, category=data["category"], clean_description=data["cleaned_description"],
            original_transcript=data.get("original_transcript"), language=lang, village_id=data["village_id"],
            ward_id=data.get("ward_id"), landmark=data.get("landmark"), priority={"low": "LOW", "normal": "MEDIUM", "high": "HIGH", "critical": "CRITICAL"}.get(data.get("urgency", "normal"), "MEDIUM"),
            channel=session.channel, audio_id=session.audio_id, ai_summary=data.get("ai_summary"), ai_confidence=data.get("confidence"),
            summary_translation_en=data.get("description_en"),
            needs_review=bool(data.get("needs_review")) and not data.get("category_chosen_by_citizen"),
            review_reason=data.get("review_reason"))
        complaint = await complaint_service.create_complaint(db, payload)
        session.complaint_id, session.current_state, session.missing_fields = complaint.id, "SUCCESS", []
        data["ticket_id"] = complaint.ticket_id
        session.collected_data = data
        await ConversationService._say(db, session, msg("registered_success", lang, ticket_id=complaint.ticket_id))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def submit_for_review(db, token: str, citizen_name: Optional[str], citizen_phone: Optional[str]) -> ConversationSessionOut:
        """Recording could not be understood: register it as PENDING_VERIFICATION so an officer listens to it.
        No description is invented; a neutral system label is stored and flagged as such."""
        session = await ConversationService.get_session(db, token)
        lang, data = session.language or "en", dict(session.collected_data or {})
        if session.complaint_id:
            return await ConversationService._out(db, session)
        if not session.audio_id:
            raise HTTPException(status_code=409, detail="No recording to submit")
        if not data.get("village_id"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["village"]
            await ConversationService._say(db, session, msg("ask_village", lang))
            await db.commit()
            return await ConversationService._out(db, session)
        name, phone = ConversationService._contact(session, data, citizen_name, citizen_phone)
        if not name or not phone:
            await ConversationService._say(db, session, msg("need_contact", lang))
            await db.commit()
            out = await ConversationService._out(db, session)
            out.missing_fields = ["contact"]
            return out
        cat = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == "OTHER", ComplaintCategory.is_active == True))).scalars().first()
        if not cat:
            raise HTTPException(status_code=422, detail="An 'OTHER' category must be configured for manual review")
        payload = ComplaintCreate(
            citizen_name=name, citizen_phone=phone, category="OTHER", clean_description=PENDING_REVIEW_LABEL.get(lang, PENDING_REVIEW_LABEL["en"]),
            original_transcript=data.get("original_transcript"), language=lang, village_id=data["village_id"], ward_id=data.get("ward_id"),
            landmark=data.get("landmark"), channel=session.channel, audio_id=session.audio_id,
            needs_review=True, hold_for_verification=True, review_reason="Recording not transcribed - officer must listen and classify")
        complaint = await complaint_service.create_complaint(db, payload, confirmed_by_citizen=False)
        session.complaint_id, session.current_state, session.missing_fields = complaint.id, "SUCCESS", []
        data.update({"ticket_id": complaint.ticket_id, "needs_review": True, "citizen_name": name, "citizen_phone": phone})
        session.collected_data = data
        await ConversationService._say(db, session, msg("review_submitted", lang, ticket_id=complaint.ticket_id))
        await db.commit()
        return await ConversationService._out(db, session)

    # compatibility alias used by the IVR endpoints
    @staticmethod
    async def supply_clarification_field(db, session_token: str, field_name: str, value: str):
        return await ConversationService.clarify(db, session_token, field_name, value)


conversation_service = ConversationService()
