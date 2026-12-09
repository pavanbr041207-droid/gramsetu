"""Voice/text conversation orchestrator.

States: LISTENING -> (audio) -> ASKING_CLARIFICATION | CONFIRMATION | TRANSCRIPTION_FAILED -> SUCCESS | CANCELLED
The AI proposes; this service validates. A complaint is created ONLY by an explicit citizen confirmation
(confirm button, or a spoken yes while in CONFIRMATION). Original audio is linked, never altered.
"""
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.entities import (
    ConversationSession, ConversationMessage, Village, AudioRecording, ComplaintCategory, Department, RoutingRule,
)
from app.schemas.schemas import ConversationSessionOut, ComplaintCreate, _norm_phone
from app.services.audio_service import audio_service
from app.services.complaint_service import complaint_service
from app.services.messages import msg, multi, PENDING_REVIEW_LABEL, NAME_NOT_GIVEN
from app.services.numbers import clean_name, is_skip, parse_mobile, spoken_digits
from app.services.input_quality import assess_input
from app.services.edit_fields import detect_field
from app.services.finish_words import strip_finish_words, is_cancel_intent
from app.services import session_photos
from app.services.understanding import (
    keyword_categories, LEXICON, understand, tokens, resolve_village, load_context, phrase_in_text, Understood,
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
                             gram_panchayat_id: Optional[str] = None, language_hint: Optional[str] = None,
                             lock_language: bool = False) -> ConversationSession:
        mode = "manual"
        if language == "auto":   # identify the spoken language; prompts use the phone's language until then
            mode = "auto"
            language = language_hint if language_hint in settings.SUPPORTED_LANGUAGES else settings.AUTO_LANGUAGE_DEFAULT
        elif language not in settings.SUPPORTED_LANGUAGES:
            language = settings.DEFAULT_LANGUAGE
        elif settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS and not lock_language:
            # S-13: a page opened in English must still understand a Kannada complaint. The page language is only the starting
            # language of the prompts; the language actually spoken is identified from the audio on every utterance.
            mode = "auto"
        locked_id, v = None, None
        if village_code:
            v = (await db.execute(select(Village).where(Village.code == village_code, Village.is_active == True))).scalars().first()
            if not v:
                raise HTTPException(status_code=404, detail="Unknown village")
            locked_id, gram_panchayat_id = v.id, v.gram_panchayat_id or gram_panchayat_id
        else:   # exactly one configured village: nobody has to be asked (never a guess between several)
            q = select(Village).where(Village.is_active == True)
            if gram_panchayat_id:
                q = q.where(Village.gram_panchayat_id == gram_panchayat_id)
            only = (await db.execute(q)).scalars().all()
            if len(only) == 1:
                v = only[0]
                locked_id, gram_panchayat_id = v.id, v.gram_panchayat_id or gram_panchayat_id
        session = ConversationSession(
            session_token=secrets.token_urlsafe(24), channel=channel, caller_phone=caller_phone,
            current_state="LISTENING", language=language, gram_panchayat_id=gram_panchayat_id,
            locked_village_id=locked_id, missing_fields=[],
            collected_data={"language": language, "intent": "REPORT_COMPLAINT", "language_mode": mode,
                            "language_detected": mode == "manual", "language_hint": language})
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
        if s.current_state not in ("SUCCESS", "CANCELLED") and s.updated_at:
            ts = s.updated_at if s.updated_at.tzinfo else s.updated_at.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - ts > timedelta(minutes=settings.SESSION_IDLE_MINUTES):
                raise HTTPException(status_code=410, detail="Session expired. Please start again.")   # paused too long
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
        turns = await ConversationService._turns(db, session)
        return ConversationSessionOut(
            id=session.id, session_token=session.session_token, channel=session.channel,
            current_state=session.current_state, language=session.language or "en", collected_data=data,
            missing_fields=session.missing_fields or [], clarification_prompt=session.clarification_prompt,
            confidence_score=session.confidence_score or 0.0, complaint_id=session.complaint_id, ticket_id=ticket,
            system_response=system_response or session.clarification_prompt, audio_id=session.audio_id,
            transcription_status=rec.transcription_status if rec else None,
            transcript=(rec.transcript_original if rec else None), needs_review=bool(data.get("needs_review")),
            allowed_actions=ConversationService._actions(session, data),
            language_mode=data.get("language_mode", "manual"), language_detected=bool(data.get("language_detected", True)),
            speech_segments=getattr(session, "_segments", []) or [], turns=turns, photo_count=len(session_photos.photos_of(session)))

    @staticmethod
    async def _turns(db, session) -> List[Dict[str, Any]]:
        """CR#2: the stored conversation as ordered turns (oldest first, last 50). A silent or failed recording adds no citizen turn."""
        rows = (await db.execute(select(ConversationMessage).where(ConversationMessage.session_id == session.id)
                                 .order_by(ConversationMessage.created_at, ConversationMessage.id))).scalars().all()
        rows = [m for m in rows if m.text and m.text not in ("[voice recording]", "(empty)")]
        # `seq` is the position in the WHOLE conversation (1, 2, 3 ...), so it never changes when older turns drop out of the 50-turn window
        numbered = list(enumerate(rows, start=1))[-50:]
        return [{"seq": i, "role": "assistant" if m.sender in ("SYSTEM", "ASSISTANT") else "citizen", "text": m.text,
                 "language": m.language or session.language or "en",
                 "created_at": (m.created_at if m.created_at.tzinfo else m.created_at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if m.created_at else None}
                for i, m in numbered]

    @staticmethod
    async def _say(db, session, text: str, segments=None):
        session._segments = segments or []     # transient: spoken one after another by the client
        session.clarification_prompt = text
        if segments:   # one assistant turn per language, in the spoken order (CR#2)
            for seg in segments:
                db.add(ConversationMessage(session_id=session.id, sender="SYSTEM", text=seg["text"], language=seg.get("language")))
        else:
            db.add(ConversationMessage(session_id=session.id, sender="SYSTEM", text=text, language=session.language))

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
    async def _department_name(db, category: Optional[str], lang: str) -> Optional[str]:
        """Department the configured routing rule sends this category to, in the citizen's language."""
        if not category:
            return None
        row = (await db.execute(select(Department).join(RoutingRule, RoutingRule.department_id == Department.id)
                                .where(RoutingRule.category == category, RoutingRule.is_active == True,
                                       Department.is_active == True))).scalars().first()
        if not row:
            return None
        return {"kn": row.name_kn, "hi": row.name_hi}.get(lang) or row.name

    @staticmethod
    async def _fallback_category(db, session: ConversationSession):
        """The AI could not decide the department: never ask an illiterate citizen to pick one. File it under the
        configured 'OTHER' category and flag it for an officer; if there is no OTHER category, the old question remains."""
        data = dict(session.collected_data or {})
        if data.get("category"):
            return
        other = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == "OTHER", ComplaintCategory.is_active == True))).scalars().first()
        if other:
            data["category"], data["needs_review"] = "OTHER", True
            data["review_reason"] = "Department could not be determined automatically - officer should verify"
            session.collected_data = data

    @staticmethod
    async def _advance(db, session: ConversationSession):
        """Decide the next question or move to the read-back. Asks only for what is genuinely missing, in this order:
        problem -> village -> landmark -> (one AI follow-up) -> name -> mobile (read back digit by digit) -> read-back."""
        data = dict(session.collected_data or {})
        lang = session.language or "en"
        session.missing_fields = []
        if session.caller_phone and not data.get("citizen_phone"):      # telephone callers: number already known
            try:
                data["citizen_phone"], data["phone_confirmed"] = _norm_phone(session.caller_phone), True
            except ValueError:
                pass
        ask = ConversationService._say
        if not data.get("cleaned_description"):
            session.current_state = "LISTENING"
            await ask(db, session, msg("ask_problem_again" if data.get("editing") == "description" else "greeting_voice", lang))
        elif not data.get("village_id"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["village"]
            await ask(db, session, msg("ask_village", lang))
        elif not data.get("category"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["category"]
            await ask(db, session, msg("ask_category", lang))
        elif not data.get("landmark") and not data.get("asked_landmark"):
            data["asked_landmark"] = True
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["landmark"]
            await ask(db, session, msg("ask_landmark", lang))
        elif data.get("pending_follow_up"):
            q = data.pop("pending_follow_up")
            data["asked_extra"] = True
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["detail"]
            await ask(db, session, q)
        elif not data.get("citizen_name"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["name"]
            await ask(db, session, msg("ask_name", lang))
        elif not data.get("citizen_phone") and not data.get("phone_skipped"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["phone"]
            await ask(db, session, msg("ask_phone", lang))
        elif data.get("citizen_phone") and not data.get("phone_confirmed"):
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["phone_confirm"]
            await ask(db, session, msg("confirm_phone", lang, digits=spoken_digits(data["citizen_phone"])))
        else:
            session.current_state = "CONFIRMATION"
            data.pop("editing", None)
            dept = await ConversationService._department_name(db, data.get("category"), lang)
            data["department_name"] = dept
            text = msg("readback", lang, summary=data["cleaned_description"], village=data.get("village_name", ""),
                       landmark=msg("readback_landmark", lang, landmark=data["landmark"]) if data.get("landmark") else "",
                       dept=msg("dept_announce", lang, department=dept) if dept else "")
            if data.get("needs_review"):
                text += msg("readback_review", lang)
            if data.get("other_issues"):
                text += msg("other_issues", lang)
            text += msg("register_question", lang)
            await ask(db, session, text)
        session.collected_data = data
        session.confidence_score = float(data.get("confidence") or 0.0)

    @staticmethod
    def _merge(session: ConversationSession, u: Understood, transcript: str, source: str):
        data = dict(session.collected_data or {})
        prev = data.get("original_transcript")
        data["original_transcript"] = f"{prev} | {transcript}" if prev else transcript
        data["transcript_source"] = source
        data.pop("awaiting_correction", None)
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

    # ------------------------------------------------------------ automatic language identification
    @staticmethod
    def stt_language(session: ConversationSession) -> str:
        """'auto' makes the speech engine identify the language on every utterance (needed to notice a switch)."""
        return "auto" if (session.collected_data or {}).get("language_mode") == "auto" else (session.language or "en")

    @staticmethod
    def _script_language(text: str) -> Optional[str]:
        """Typed text: Kannada / Devanagari script identify the language; Latin letters mean English."""
        kn = sum(1 for ch in text if "\u0c80" <= ch <= "\u0cff")
        hi = sum(1 for ch in text if "\u0900" <= ch <= "\u097f")
        la = sum(1 for ch in text if ch.isascii() and ch.isalpha())
        best = max((kn, "kn"), (hi, "hi"), (la, "en"))
        return best[1] if best[0] >= 2 else None

    @staticmethod
    def _apply_detection(session: ConversationSession, code: Optional[str], prob: Optional[float]) -> str:
        """Returns 'ok' or 'unclear'. Never silently assumes a language: an unidentified first utterance is asked again by voice."""
        data = dict(session.collected_data or {})
        if data.get("language_mode") != "auto":
            return "ok"
        good = code in settings.SUPPORTED_LANGUAGES and (prob is None or prob >= settings.LANGUAGE_MIN_PROBABILITY)
        if not data.get("language_detected"):
            if good:
                session.language = code
                data.update({"language_detected": True, "language_check_pending": True, "lang_streak": None, "language": code})
                session.collected_data = data
                return "ok"
            data["language_unclear"] = data.get("language_unclear", 0) + 1
            if data["language_unclear"] >= 2:      # do not loop: carry on in the phone's language
                data["language_detected"] = True
                session.collected_data = data
                return "ok"
            session.collected_data = data
            return "unclear"
        if good and code != session.language:      # switch only after two consecutive turns in the other language
            streak = data.get("lang_streak") or {}
            count = streak.get("count", 0) + 1 if streak.get("code") == code else 1
            if count >= 2:
                session.language, data["lang_streak"], data["language"] = code, None, code
            else:
                data["lang_streak"] = {"code": code, "count": count}
        else:
            data["lang_streak"] = None
        session.collected_data = data
        return "ok"

    @staticmethod
    async def _ask_language_again(db, session):
        session.current_state, session.missing_fields = "LISTENING", []
        first = (session.collected_data or {}).get("language_hint", "kn")
        segs = multi("language_unclear", first)
        await ConversationService._say(db, session, " ".join(x["text"] for x in segs), segments=segs)
        await db.commit()
        return await ConversationService._out(db, session)

    # ------------------------------------------------------------ inputs
    @staticmethod
    async def handle_transcript(db: AsyncSession, session: ConversationSession, text: str, source: str) -> ConversationSessionOut:
        text = (text or "").strip()
        if source == "typed" and (session.collected_data or {}).get("language_mode") == "auto" and not (session.collected_data or {}).get("language_detected"):
            guessed = ConversationService._script_language(text)
            if guessed:
                ConversationService._apply_detection(session, guessed, None)
        lang = session.language or "en"
        db.add(ConversationMessage(session_id=session.id, sender="USER", text=text or "(empty)", language=lang))
        if not text:
            await ConversationService._say(db, session, msg("empty_speech", lang))
            await db.commit()
            return await ConversationService._out(db, session)

        if is_cancel_intent(text) and session.current_state not in ("SUCCESS", "CANCELLED") and not session.complaint_id:
            return await ConversationService.discard(db, session)   # S-13: explicit intent to cancel = delete the recording and details now

        data = dict(session.collected_data or {})
        m = TICKET_RE.search(text)
        if m:  # status lookup by voice: public-safe info only
            c = await complaint_service.get_complaint_by_id(db, m.group(0).upper())
            reply = (f"Complaint {c.ticket_id}: status {c.status}." if c else "Complaint number not found.")
            await ConversationService._say(db, session, reply)
            await db.commit()
            return await ConversationService._out(db, session)

        state, missing = session.current_state, (session.missing_fields or [])

        async def finish(prefix: str = ""):
            session.collected_data = data
            await ConversationService._advance(db, session)
            if prefix:
                session.clarification_prompt = f"{prefix} {session.clarification_prompt or ''}".strip()
            await db.commit()
            return await ConversationService._out(db, session)

        async def reprompt(key: str):
            session.collected_data = data
            await ConversationService._say(db, session, msg(key, lang))
            await db.commit()
            return await ConversationService._out(db, session)

        # --- which answer would the citizen like to change?
        if state == "CONFIRMATION" and data.get("awaiting_field"):
            field = detect_field(text) if len(tokens(text)) <= 5 else None
            if field is None and classify_confirmation(text, lang) == "confirm":
                field = "none"                                   # "ok / yes" after "which one?" means nothing to change
            if field == "none":
                data.pop("awaiting_field", None)
                return await finish(msg("edit_nothing", lang))
            if field:
                return await ConversationService._begin_edit(db, session, data, field)
            if len(tokens(text)) >= 4:                           # the citizen simply told us the correction
                data.pop("awaiting_field", None)
                data["awaiting_correction"] = True
                session.collected_data = data                    # saved before the AI re-reads the correction
            else:
                data["field_attempts"] = data.get("field_attempts", 0) + 1
                if data["field_attempts"] >= 2:
                    data.pop("awaiting_field", None)
                    data["awaiting_correction"] = True
                    return await reprompt("correction_prompt")
                return await reprompt("edit_unclear")
        # --- spoken yes / no while listening to the read-back
        elif state == "CONFIRMATION":
            intent = classify_confirmation(text, lang)
            if intent == "confirm":
                return await ConversationService.confirm(db, session.session_token, via_voice=True)
            if intent == "reject":   # "no": ask WHICH answer to change; every other answer is kept
                data["awaiting_field"], data["field_attempts"] = True, 0
                return await reprompt("edit_which")
        # --- deterministic spoken answers to a single pending question (work without any AI)
        if state == "ASKING_CLARIFICATION":
            if missing == ["landmark"]:
                if is_skip(text, lang):
                    data["asked_landmark"] = True
                else:
                    data["landmark"] = text[:120]
                return await finish()
            if missing == ["village"]:
                cats, villages = await load_context(db, session.gram_panchayat_id)
                v = resolve_village(None, villages, tokens(text))
                if v:
                    data["village_id"], data["village_name"] = v.id, v.name
                    return await finish()
            if missing == ["name"]:
                nm = clean_name(text)
                if nm:
                    data["citizen_name"] = nm
                else:
                    data["name_attempts"] = data.get("name_attempts", 0) + 1
                    if data["name_attempts"] < 2:
                        return await reprompt("name_retry")
                    data["citizen_name"] = NAME_NOT_GIVEN.get(lang, NAME_NOT_GIVEN["en"])   # honest label, not an invented name
                return await finish()
            if missing == ["phone"]:
                if is_skip(text, lang):
                    data["phone_skipped"] = True
                    return await finish(msg("phone_skipped", lang))
                ph = parse_mobile(text)
                if ph:
                    data["citizen_phone"], data["phone_confirmed"] = ph, False
                    return await finish()
                data["phone_attempts"] = data.get("phone_attempts", 0) + 1
                if data["phone_attempts"] >= 2:
                    data["phone_skipped"] = True
                    return await finish(msg("phone_skipped", lang))
                return await reprompt("phone_retry")
            if missing == ["phone_confirm"]:
                intent = classify_confirmation(text, lang)
                if intent == "confirm":
                    data["phone_confirmed"] = True
                    return await finish()
                ph = parse_mobile(text)
                if ph:                                   # the citizen simply said the number again
                    data["citizen_phone"], data["phone_confirmed"] = ph, False
                    return await finish()
                if intent == "reject":
                    data.pop("citizen_phone", None)
                    data["phone_attempts"] = data.get("phone_attempts", 0) + 1
                    if data["phone_attempts"] >= 2:
                        data["phone_skipped"] = True
                        return await finish(msg("phone_skipped", lang))
                return await finish()                    # re-asks the right question

        # --- is this a real attempt to describe a problem? Silence, noise, filler and gibberish never become complaints
        async def unclear():
            data["junk_attempts"] = data.get("junk_attempts", 0) + 1
            if data["junk_attempts"] < settings.MAX_UNCLEAR_ATTEMPTS:
                return await reprompt("retry_unclear" if data["junk_attempts"] % 2 else "retry_example")
            data["junk_attempts"] = 0
            if source == "audio" and await ConversationService._has_real_speech(db, session):
                session.collected_data = data
                return await ConversationService.submit_for_review(db, session.session_token, None, None, auto=True)   # an officer will listen
            return await reprompt("paused_resume")

        if not data.get("cleaned_description"):
            if not assess_input(text, lang).genuine:
                return await unclear()
        keep = None
        if data.get("editing") == "description":   # only the problem changes; every other answer is retained
            keep = {k: data.get(k) for k in ("village_id", "village_name", "ward_id", "ward_name", "landmark", "asked_landmark",
                                             "citizen_name", "citizen_phone", "phone_confirmed", "phone_skipped")}
        # --- AI understanding (recommendation only)
        u = await understand(db, text, lang, data, session.gram_panchayat_id, session.locked_village_id,
                             is_correction=(state == "CONFIRMATION"))
        # second opinion on the language: the speech engine and the AI must agree, else ask again by voice (once)
        if data.pop("language_check_pending", None) and source == "audio" and u.language and u.language != session.language \
                and not data.get("language_cross_checked"):
            data["language_cross_checked"], data["language_detected"] = True, False
            data["language_unclear"] = data.get("language_unclear", 0) + 1
            session.language = data.get("language_hint", session.language)
            session.collected_data = data
            return await ConversationService._ask_language_again(db, session)
        has_desc = bool(data.get("cleaned_description"))
        if not has_desc and (u.intent in ("question", "status_check", "other")
                             or (u.intent == "unclear" and len(text.split()) < 3)):
            await ConversationService._say(db, session, msg("not_a_complaint", lang))
            await db.commit()
            return await ConversationService._out(db, session)
        if not data.get("cleaned_description") and len(tokens(text)) <= 5 and u.category in (None, "OTHER") \
                and not keyword_categories(tokens(text), set(LEXICON)):
            return await unclear()          # a few words that name no problem ("like and") are not a complaint
        data["junk_attempts"] = 0
        ConversationService._merge(session, u, text, source)
        await ConversationService._fallback_category(db, session)
        if keep is not None:
            restored = dict(session.collected_data or {})
            restored.update(keep)
            session.collected_data = restored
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
        session.audio_id = rec.id
        db.add(ConversationMessage(session_id=session.id, sender="USER", text="[voice recording]", audio_url=rec.id))
        data = dict(session.collected_data or {})
        rec.purpose = ConversationService._clip_purpose(session, data)
        lang = session.language or "en"
        speech = rec.speech_detected is True or (rec.speech_detected is None and (rec.duration_seconds or 0) >= 2.0)
        in_progress = bool(data.get("cleaned_description"))   # a complaint is already being collected: keep its place
        if rec.transcription_status == "FAILED" and speech and not in_progress:
            # the speech service itself failed (key, network, decoder) and the citizen did speak: asking them to repeat
            # cannot help. File the recording for an officer now; nothing the citizen said is lost.
            return await ConversationService.submit_for_review(db, session.session_token, None, None, auto=True, service_error=True)
        if rec.transcription_status != "SUCCEEDED":      # nothing usable heard (silence, accidental recording, or a fault mid-conversation)
            data["voice_failures"] = data.get("voice_failures", 0) + 1
            paused = data["voice_failures"] >= 3
            if paused:
                data["voice_failures"] = 0
            if not in_progress:
                session.current_state, session.missing_fields = "TRANSCRIPTION_FAILED", []
                if paused:
                    session.current_state = "LISTENING"      # paused, kept; silence is never registered or filed
            lead = msg("paused_resume" if paused else "speak_again", lang)
            again = msg("speak_again", lang)
            pending = session.clarification_prompt or ""
            base = pending[len(again):].lstrip() if pending.startswith(again) else pending
            if in_progress and base.startswith(msg("paused_resume", lang)):
                base = base[len(msg("paused_resume", lang)):].lstrip()
            session.collected_data = data
            await ConversationService._say(db, session, f"{lead} {base}".strip() if in_progress else lead)   # mid-conversation: the same question again
            await db.commit()
            return await ConversationService._out(db, session)
        data["voice_failures"] = 0
        session.collected_data = data
        if ConversationService._apply_detection(session, rec.detected_language, rec.transcript_confidence) == "unclear":
            return await ConversationService._ask_language_again(db, session)
        spoken, finished = strip_finish_words(rec.transcript_original or "")
        if finished:   # S-13: "finish" ends the recording; it is not part of the complaint (the audio file itself is untouched)
            session.collected_data = {**(session.collected_data or {}), "finish_requested": True}
            if not spoken.strip():     # nothing but the finish word: nothing new to add
                if (session.collected_data or {}).get("cleaned_description"):
                    await ConversationService._advance(db, session)
                else:
                    await ConversationService._say(db, session, msg("speak_again", session.language or "en"))
                await db.commit()
                return await ConversationService._out(db, session)
        return await ConversationService.handle_transcript(db, session, spoken if finished else rec.transcript_original, "audio")

    @staticmethod
    def _clip_purpose(session: ConversationSession, data: Dict[str, Any]) -> str:
        """What this recording is, from where the conversation stands when it arrives (shown to officers)."""
        state = session.current_state
        if not data.get("cleaned_description"):
            return "problem_corrected" if data.get("editing") == "description" else "problem"
        if state == "ASKING_CLARIFICATION" and (session.missing_fields or []):
            return (session.missing_fields or ["answer"])[0]
        if state == "CONFIRMATION":
            return "edit_choice" if data.get("awaiting_field") else ("correction" if data.get("awaiting_correction") else "confirmation")
        return "answer"

    # ------------------------------------------------------------ editing one answer
    @staticmethod
    async def _has_real_speech(db, session) -> bool:
        clips = (await db.execute(select(AudioRecording).where(AudioRecording.session_token == session.session_token,
                                                               AudioRecording.deleted_at.is_(None)))).scalars().all()
        return any(c.speech_detected is True or (c.voiced_ms or 0) >= 1500 or (c.speech_detected is None and (c.duration_seconds or 0) >= 2.0) for c in clips)

    @staticmethod
    async def _begin_edit(db, session: ConversationSession, data: Dict[str, Any], field: str) -> ConversationSessionOut:
        """Clear exactly one answer and let the normal question order ask for it again; all other answers stay."""
        lang = session.language or "en"
        data.pop("awaiting_field", None)
        data["field_attempts"] = 0
        prefix = ""
        if field == "village" and session.locked_village_id:
            prefix = msg("village_fixed", lang, village=data.get("village_name", ""))
            field = None
        if field:
            data["editing"] = field
            if field == "description":
                history = list(data.get("previous_descriptions") or [])
                if data.get("cleaned_description"):
                    history.append(data["cleaned_description"])
                data["previous_descriptions"] = history
                data["cleaned_description"], data["junk_attempts"] = None, 0
            elif field == "village":
                for k in ("village_id", "village_name", "ward_id", "ward_name"):
                    data.pop(k, None)
            elif field == "landmark":
                data["landmark"], data["asked_landmark"] = None, False
            elif field == "name":
                data["citizen_name"], data["name_attempts"] = None, 0
            elif field == "phone":
                data["citizen_phone"], data["phone_confirmed"], data["phone_skipped"], data["phone_attempts"] = None, False, False, 0
        session.collected_data = data
        await ConversationService._advance(db, session)
        if prefix:
            session.clarification_prompt = f"{prefix} {session.clarification_prompt or ''}".strip()
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def edit_field(db, token: str, field: str) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        if session.current_state != "CONFIRMATION" or session.complaint_id:
            raise HTTPException(status_code=409, detail="Nothing to change yet")
        if field not in ("description", "village", "landmark", "name", "phone"):
            raise HTTPException(status_code=422, detail="Unknown field")
        return await ConversationService._begin_edit(db, session, dict(session.collected_data or {}), field)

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
        elif field == "name":
            nm = value.strip()[:100]
            if len(nm) < 2:
                await ConversationService._say(db, session, msg("invalid_field", lang))
                await db.commit()
                return await ConversationService._out(db, session)
            data["citizen_name"] = nm
        elif field == "phone":
            if value == "__skip__":
                data["phone_skipped"] = True
            else:
                try:
                    data["citizen_phone"], data["phone_confirmed"] = _norm_phone(value), True
                except ValueError:
                    await ConversationService._say(db, session, msg("invalid_field", lang))
                    await db.commit()
                    return await ConversationService._out(db, session)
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
        session.collected_data = {**(session.collected_data or {}), "language_mode": "manual", "language_detected": True, "language": language}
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
    async def discard(db, session: ConversationSession) -> ConversationSessionOut:
        """S-13: the citizen cancelled before a complaint was registered. Delete everything collected: the recordings (files and transcripts),
        the photos, the saved conversation text and the answers so far. Nothing is registered."""
        await db.flush()   # autoflush is off: write the citizen's own cancel sentence first, so it is deleted with the rest
        for rec in (await db.execute(select(AudioRecording).where(
                AudioRecording.session_token == session.session_token, AudioRecording.complaint_id.is_(None),
                AudioRecording.deleted_at.is_(None)))).scalars().all():
            await audio_service.delete_recording(db, rec, {"user_id": None, "role": "CITIZEN"}, None)
            rec.transcript_original = rec.transcript_verified = None
        await session_photos.purge_photos(session)
        for m in (await db.execute(select(ConversationMessage).where(ConversationMessage.session_id == session.id))).scalars().all():
            await db.delete(m)
        data = session.collected_data or {}
        keep = {k: v for k, v in data.items() if k in ("language", "language_mode", "language_hint", "language_detected", "village_id", "village_name") and (k not in ("village_id", "village_name") or session.locked_village_id)}
        keep["intent"] = "REPORT_COMPLAINT"
        session.collected_data, session.audio_id, session.missing_fields = keep, None, []
        session.current_state = "CANCELLED"
        await ConversationService._say(db, session, msg("discarded", session.language or "en"))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def cancel(db, token: str) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        if session.complaint_id or session.current_state == "SUCCESS":    # already registered: nothing to discard (track it with the ticket)
            await ConversationService._say(db, session, msg("cancelled", session.language or "en"))
            await db.commit()
            return await ConversationService._out(db, session)
        return await ConversationService.discard(db, session)

    @staticmethod
    def _contact(session, data, name, phone):
        """(name, phone, ok). The phone may be None only if the citizen declined/failed to give one by voice."""
        name = (name or data.get("citizen_name") or ("Phone caller" if session.channel != "WEB_VOICE" else "")).strip()
        raw = phone or data.get("citizen_phone") or session.caller_phone
        number = None
        if raw:
            try:
                number = _norm_phone(raw)
            except ValueError:
                number = None
        if len(name) < 2 or (number is None and not data.get("phone_skipped")):
            return None, None, False
        return name, number, True

    @staticmethod
    async def confirm(db, token: str, citizen_name: Optional[str] = None, citizen_phone: Optional[str] = None,
                      via_voice: bool = False) -> ConversationSessionOut:
        session = await ConversationService.get_session(db, token)
        lang, data = session.language or "en", dict(session.collected_data or {})
        if session.complaint_id:   # idempotent: double tap / retry never creates two complaints
            return await ConversationService._out(db, session)
        if session.current_state != "CONFIRMATION":
            raise HTTPException(status_code=409, detail="Nothing to confirm yet")
        name, phone, ok = ConversationService._contact(session, data, citizen_name, citizen_phone)
        if not ok:
            await ConversationService._say(db, session, msg("need_contact", lang))
            await db.commit()
            out = await ConversationService._out(db, session)
            out.missing_fields = ["contact"]
            return out
        if not data.get("village_id") or not data.get("category") or not data.get("cleaned_description"):
            raise HTTPException(status_code=422, detail=msg("cannot_register", lang))
        data["citizen_name"], data["citizen_phone"] = name, phone
        session.current_state = "SUBMITTING"
        primary = await audio_service.pick_primary(db, session.session_token)
        primary_id = primary.id if primary else session.audio_id
        payload = ComplaintCreate(
            citizen_name=name, citizen_phone=phone, category=data["category"], clean_description=data["cleaned_description"],
            original_transcript=data.get("original_transcript"), language=lang, village_id=data["village_id"],
            ward_id=data.get("ward_id"), landmark=data.get("landmark"), priority={"low": "LOW", "normal": "MEDIUM", "high": "HIGH", "critical": "CRITICAL"}.get(data.get("urgency", "normal"), "MEDIUM"),
            channel=session.channel, audio_id=primary_id, ai_summary=data.get("ai_summary"), ai_confidence=data.get("confidence"),
            summary_translation_en=data.get("description_en"),
            needs_review=bool(data.get("needs_review")) and not data.get("category_chosen_by_citizen"),
            review_reason=data.get("review_reason"))
        complaint = await complaint_service.create_complaint(db, payload)
        await audio_service.link_session_recordings(db, session.session_token, complaint.id)   # every clip, not only the last
        await session_photos.attach_to_complaint(db, session, complaint.id)
        session.complaint_id, session.current_state, session.missing_fields = complaint.id, "SUCCESS", []
        data["ticket_id"] = complaint.ticket_id
        session.collected_data = data
        await ConversationService._say(db, session, msg("registered_success", lang, ticket_id=complaint.ticket_id))
        await db.commit()
        return await ConversationService._out(db, session)

    @staticmethod
    async def submit_for_review(db, token: str, citizen_name: Optional[str], citizen_phone: Optional[str],
                                auto: bool = False, service_error: bool = False) -> ConversationSessionOut:
        """Recording could not be understood: register it as PENDING_VERIFICATION so an officer listens to it.
        No description is invented; a neutral system label is stored and flagged as such. With auto=True (voice failed
        twice) the complaint is filed even without a village or mobile number: the officer completes them from the
        audio, so what the citizen said is never lost."""
        session = await ConversationService.get_session(db, token)
        lang, data = session.language or "en", dict(session.collected_data or {})
        if session.complaint_id:
            return await ConversationService._out(db, session)
        if not session.audio_id:
            raise HTTPException(status_code=409, detail="No recording to submit")
        if not data.get("village_id") and not auto:
            session.current_state, session.missing_fields = "ASKING_CLARIFICATION", ["village"]
            await ConversationService._say(db, session, msg("ask_village", lang))
            await db.commit()
            return await ConversationService._out(db, session)
        if auto:
            name = (citizen_name or data.get("citizen_name") or "").strip()
            if len(name) < 2:
                name = NAME_NOT_GIVEN.get(lang, NAME_NOT_GIVEN["en"])
            raw = citizen_phone or data.get("citizen_phone") or session.caller_phone
            try:
                phone = _norm_phone(raw) if raw else None
            except ValueError:
                phone = None
        else:
            name, phone, ok = ConversationService._contact(session, data, citizen_name, citizen_phone)
            if not ok or not phone:
                await ConversationService._say(db, session, msg("need_contact", lang))
                await db.commit()
                out = await ConversationService._out(db, session)
                out.missing_fields = ["contact"]
                return out
        cat = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == "OTHER", ComplaintCategory.is_active == True))).scalars().first()
        if not cat:
            raise HTTPException(status_code=422, detail="An 'OTHER' category must be configured for manual review")
        primary = await audio_service.pick_primary(db, session.session_token)
        primary_id = primary.id if primary else session.audio_id
        payload = ComplaintCreate(
            citizen_name=name, citizen_phone=phone, category="OTHER", clean_description=PENDING_REVIEW_LABEL.get(lang, PENDING_REVIEW_LABEL["en"]),
            original_transcript=data.get("original_transcript"), language=lang, village_id=data.get("village_id"), ward_id=data.get("ward_id"),
            landmark=data.get("landmark"), channel=session.channel, audio_id=primary_id,
            needs_review=True, hold_for_verification=True, review_reason="Recording not transcribed - officer must listen and classify")
        complaint = await complaint_service.create_complaint(db, payload, confirmed_by_citizen=False)
        await audio_service.link_session_recordings(db, session.session_token, complaint.id)
        await session_photos.attach_to_complaint(db, session, complaint.id)
        session.complaint_id, session.current_state, session.missing_fields = complaint.id, "SUCCESS", []
        data.update({"ticket_id": complaint.ticket_id, "needs_review": True, "citizen_name": name, "citizen_phone": phone})
        session.collected_data = data
        await ConversationService._say(db, session, msg("service_unavailable" if service_error else "review_submitted", lang, ticket_id=complaint.ticket_id))
        await db.commit()
        return await ConversationService._out(db, session)

    # compatibility alias used by the IVR endpoints
    @staticmethod
    async def supply_clarification_field(db, session_token: str, field_name: str, value: str):
        return await ConversationService.clarify(db, session_token, field_name, value)


conversation_service = ConversationService()
