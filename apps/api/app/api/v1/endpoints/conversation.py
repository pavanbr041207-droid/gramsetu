import json
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import rate_limit_audio, rate_limit_conversation
from app.models.entities import AudioRecording
from app.providers.ai import synthesize_speech
from app.schemas.schemas import (
    StartSessionRequest, ConversationTurnRequest, ClarificationSubmitRequest, ConversationSessionOut,
    SessionTokenRequest, LanguageRequest, EditDescriptionRequest, ConfirmRequest,
)
from app.services.audio_service import audio_service
from app.services.conversation_service import conversation_service
from app.services.messages import msg

router = APIRouter(prefix="/conversation", tags=["Conversation & Voice"], dependencies=[Depends(rate_limit_conversation)])


@router.post("/session", response_model=ConversationSessionOut)
async def start_session(req: StartSessionRequest, db: AsyncSession = Depends(get_db)):
    s = await conversation_service.create_session(db, req.channel, req.caller_phone, req.language, req.village_code, req.gram_panchayat_id)
    out = await conversation_service._out(db, s, system_response=msg("greeting", s.language))
    return out


@router.post("/audio", response_model=ConversationSessionOut, dependencies=[Depends(rate_limit_audio)])
async def upload_audio(
    session_token: str = Form(...), consent: bool = Form(False), duration_seconds: Optional[float] = Form(None),
    client_upload_id: Optional[str] = Form(None, max_length=64), file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Stores the ORIGINAL recording first (committed), then transcribes. Transcription failure never loses audio.
    Re-sending the same client_upload_id after a network drop returns the existing recording."""
    session = await conversation_service.get_session(db, session_token)
    data = await file.read()
    rec = await audio_service.save_original(db, session_token, data, file.filename, duration_seconds, session.language, consent, client_upload_id)
    if rec.transcription_status in ("PENDING", "FAILED", "EMPTY"):
        rec = await audio_service.transcribe(db, rec, session.language)
    return await conversation_service.handle_audio(db, session, rec)


@router.post("/audio/retry", response_model=ConversationSessionOut, dependencies=[Depends(rate_limit_audio)])
async def retry_transcription(req: SessionTokenRequest, db: AsyncSession = Depends(get_db)):
    session = await conversation_service.get_session(db, req.session_token)
    if not session.audio_id:
        raise HTTPException(status_code=409, detail="No recording in this session")
    rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == session.audio_id))).scalars().first()
    if (rec.transcription_attempts or 0) >= 5:
        raise HTTPException(status_code=429, detail="Retry limit reached. Send the recording for officer review instead.")
    rec = await audio_service.transcribe(db, rec, session.language)
    return await conversation_service.handle_audio(db, session, rec)


@router.post("/message", response_model=ConversationSessionOut)
async def process_turn(req: ConversationTurnRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.process_speech_turn(db, req.session_token, req.user_speech_text)


@router.post("/clarify", response_model=ConversationSessionOut)
async def submit_clarification(req: ClarificationSubmitRequest, db: AsyncSession = Depends(get_db)):
    return await conversation_service.clarify(db, req.session_token, req.field_name, req.value)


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
async def text_to_speech(req: ConversationTurnRequest, db: AsyncSession = Depends(get_db)):
    """Server TTS when configured; otherwise the browser speaks (provider='browser')."""
    session = await conversation_service.get_session(db, req.session_token)
    res = await synthesize_speech(req.user_speech_text, session.language or "en")
    return res or {"provider": "browser", "language": session.language}
