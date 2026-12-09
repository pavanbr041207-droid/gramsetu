import json
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import rate_limit_audio, rate_limit_conversation
from app.core.config import settings
from app.models.entities import AudioRecording, ConversationMessage, GramPanchayat
from app.providers.ai import synthesize_speech, transcribe_with_fallback
from app.services import session_photos
from app.services.finish_words import finish_words_by_language, strip_finish_words
from app.services.audio_service import sniff_audio_type
from app.schemas.schemas import (
    StartSessionRequest, TtsRequest, EditFieldRequest, ConversationTurnRequest, ClarificationSubmitRequest, ConversationSessionOut,
    SessionTokenRequest, LanguageRequest, EditDescriptionRequest, ConfirmRequest,
)
from app.services.audio_service import audio_service
from app.services.conversation_service import conversation_service
from app.services.messages import msg, multi

router = APIRouter(prefix="/conversation", tags=["Conversation & Voice"], dependencies=[Depends(rate_limit_conversation)])


@router.post("/session", response_model=ConversationSessionOut)
async def start_session(req: StartSessionRequest, db: AsyncSession = Depends(get_db)):
    s = await conversation_service.create_session(db, req.channel, req.caller_phone, req.language, req.village_code,
                                                   req.gram_panchayat_id, req.language_hint, req.lock_language)
    data = s.collected_data or {}
    if data.get("language_mode") == "auto":   # language unknown yet: greet in all three, phone language first
        segs = multi("greeting_voice", s.language)
        s._segments = segs
        greeting = " ".join(x["text"] for x in segs)
    else:
        greeting = msg("greeting_voice", s.language)
    # S-07: the greeting is part of the saved conversation, so the chat text starts with it (Namaste in all three languages)
    for seg in (getattr(s, "_segments", None) or [{"language": s.language, "text": greeting}]):   # one assistant turn per language (CR#2)
        db.add(ConversationMessage(session_id=s.id, sender="SYSTEM", text=seg["text"], language=seg["language"]))
    await db.commit()
    return await conversation_service._out(db, s, system_response=greeting)


@router.get("/session/{session_token}/messages")
async def session_messages(session_token: str, db: AsyncSession = Depends(get_db)):
    """S-07: the whole conversation as chat text, oldest first. SYSTEM = what the assistant said, USER = what the citizen said
    (the transcript of each recording). `has_audio` marks the placeholder row stored when a recording arrives."""
    s = await conversation_service.get_session(db, session_token)
    rows = (await db.execute(select(ConversationMessage).where(ConversationMessage.session_id == s.id)
                             .order_by(ConversationMessage.created_at, ConversationMessage.id))).scalars().all()
    return [{"id": m.id, "sender": "ASSISTANT" if m.sender == "SYSTEM" else m.sender, "text": m.text,
             "has_audio": bool(m.audio_url), "created_at": m.created_at.isoformat() if m.created_at else None}
            for m in rows if m.text != "[voice recording]"]


@router.post("/audio", response_model=ConversationSessionOut, dependencies=[Depends(rate_limit_audio)])
async def upload_audio(
    session_token: str = Form(...), consent: bool = Form(False), duration_seconds: Optional[float] = Form(None),
    client_upload_id: Optional[str] = Form(None, max_length=64), file: UploadFile = File(...),
    speech_detected: Optional[bool] = Form(None), voiced_ms: Optional[int] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Stores the ORIGINAL recording first (committed), then transcribes. Transcription failure never loses audio.
    Re-sending the same client_upload_id after a network drop returns the existing recording."""
    session = await conversation_service.get_session(db, session_token)
    data = await file.read()
    rec = await audio_service.save_original(db, session_token, data, file.filename, duration_seconds, session.language, consent, client_upload_id,
                                            speech_detected, voiced_ms)
    silent = speech_detected is False or (speech_detected is None and duration_seconds is not None and duration_seconds < 0.8)
    if silent and rec.transcription_status == "PENDING":   # the browser heard no speech: do not pay for / trust a transcription
        rec.transcription_status, rec.transcript_error = "EMPTY", "No speech detected"
        await db.commit()
    if rec.transcription_status in ("PENDING", "FAILED"):
        rec = await audio_service.transcribe(db, rec, conversation_service.stt_language(session))
        if rec.transcription_status == "FAILED" and any(k in (rec.transcript_error or "") for k in ("Timeout", "Connect", "HTTP 429", "HTTP 5")):
            rec = await audio_service.transcribe(db, rec, conversation_service.stt_language(session))   # one automatic retry for temporary faults
    return await conversation_service.handle_audio(db, session, rec)


@router.post("/audio/retry", response_model=ConversationSessionOut, dependencies=[Depends(rate_limit_audio)])
async def retry_transcription(req: SessionTokenRequest, db: AsyncSession = Depends(get_db)):
    session = await conversation_service.get_session(db, req.session_token)
    if not session.audio_id:
        raise HTTPException(status_code=409, detail="No recording in this session")
    rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == session.audio_id))).scalars().first()
    if (rec.transcription_attempts or 0) >= 5:
        raise HTTPException(status_code=429, detail="Retry limit reached. Send the recording for officer review instead.")
    rec = await audio_service.transcribe(db, rec, conversation_service.stt_language(session))
    return await conversation_service.handle_audio(db, session, rec)


@router.post("/message", response_model=ConversationSessionOut)
async def process_turn(req: ConversationTurnRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.process_speech_turn(db, req.session_token, req.user_speech_text)


@router.post("/clarify", response_model=ConversationSessionOut)
async def submit_clarification(req: ClarificationSubmitRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.clarify(db, req.session_token, req.field_name, req.value)


@router.post("/edit-field", response_model=ConversationSessionOut)
async def edit_one_answer(req: EditFieldRequest, db: AsyncSession = Depends(get_db)):
    """Change exactly one earlier answer (problem, village, landmark, name, phone); every other answer is kept."""
    return await conversation_service.edit_field(db, req.session_token, req.field)


@router.post("/edit", response_model=ConversationSessionOut)
async def edit_description(req: EditDescriptionRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.edit_description(db, req.session_token, req.description)


@router.post("/language", response_model=ConversationSessionOut)
async def change_language(req: LanguageRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.set_language(db, req.session_token, req.language)


@router.post("/confirm", response_model=ConversationSessionOut)
async def confirm_submission(req: ConfirmRequest, db: AsyncSession = Depends(get_db)):
    """The ONLY way a complaint is created from a conversation: explicit citizen confirmation."""
    return await conversation_service.confirm(db, req.session_token, req.citizen_name, req.citizen_phone)


@router.post("/submit-for-review", response_model=ConversationSessionOut)
async def submit_for_review(req: ConfirmRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.submit_for_review(db, req.session_token, req.citizen_name, req.citizen_phone)


@router.post("/rerecord", response_model=ConversationSessionOut)
async def rerecord(req: SessionTokenRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.rerecord(db, req.session_token)


@router.post("/cancel", response_model=ConversationSessionOut)
async def cancel(req: SessionTokenRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.cancel(db, req.session_token)


@router.post("/tts")
async def text_to_speech(req: TtsRequest, db: AsyncSession = Depends(get_db)):
    """Server TTS when configured; otherwise the browser speaks (provider='browser'). `language` lets one prompt be spoken per language."""
    session = await conversation_service.get_session(db, req.session_token)
    lang = req.language if req.language in ("kn", "hi", "en") else (session.language or "en")
    voice = None
    if session.gram_panchayat_id:   # S-13: the voice the admin chose for this Panchayat
        gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == session.gram_panchayat_id))).scalars().first()
        voice = gp.tts_voice if gp else None
    else:
        gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True))).scalars().first()
        voice = gp.tts_voice if gp else None
    res = await synthesize_speech(req.text, lang, voice)
    return res or {"provider": "browser", "language": lang}


# ------------------------------------------------------------------ S-13 capture settings, finish word check, camera
@router.get("/capture-config")
async def capture_config():
    """What the recorder should do outdoors. Public, no personal data. `silence_stop_seconds` of quiet (only background noise) stops and
    sends the recording; the citizen can also say a finish word. Use POST /conversation/finish-check to hear a finish word while recording."""
    return {"silence_stop_seconds": settings.CAPTURE_SILENCE_SECONDS, "max_recording_seconds": settings.CAPTURE_MAX_SECONDS,
            "finish_words": finish_words_by_language(), "finish_check_max_bytes": settings.FINISH_CHECK_MAX_BYTES,
            "detect_language": settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS, "max_photos": settings.MAX_SESSION_PHOTOS}


@router.post("/finish-check", dependencies=[Depends(rate_limit_audio)])
async def finish_check(session_token: str = Form(...), file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Send the last few seconds of the running recording (e.g. after a 1.5 s pause). Answers whether the citizen just said a finish word.
    The clip is NOT stored and the text is not returned: it exists only to decide 'stop and send now'."""
    s = await conversation_service.get_session(db, session_token)
    data = await file.read()
    if len(data) > settings.FINISH_CHECK_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Clip too large: send only the last few seconds")
    kind = sniff_audio_type(data)
    if not kind:
        raise HTTPException(status_code=415, detail="Unsupported audio format")
    try:
        res = await transcribe_with_fallback(data, kind[1], conversation_service.stt_language(s), [])
    except HTTPException:
        return {"finish": False, "checked": False}
    if not (res.ok and (res.text or "").strip()):
        return {"finish": False, "checked": True}
    _, finished = strip_finish_words(res.text)
    return {"finish": finished, "checked": True}


@router.post("/photo", dependencies=[Depends(rate_limit_conversation)])
async def add_session_photo(session_token: str = Form(...), consent: bool = Form(False), file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Camera: add a photo of the problem to the running conversation. Needs consent. It joins the complaint when it is registered."""
    s = await conversation_service.get_session(db, session_token)
    return await session_photos.add_photo(db, s, file, consent)


@router.delete("/photo/{photo_id}")
async def remove_session_photo(photo_id: str, session_token: str, db: AsyncSession = Depends(get_db)):
    s = await conversation_service.get_session(db, session_token)
    return {"count": await session_photos.remove_photo(db, s, photo_id)}
