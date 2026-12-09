from typing import Optional, Dict, Any
import hashlib
import hmac
import ipaddress
import socket
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, Response, UploadFile
from app.core.config import settings
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.entities import ConversationSession
from app.providers.telephony import telephony_provider
from app.services.audio_service import audio_service
from app.services.messages import multi
from app.core.config import settings as _settings
from app.services.conversation_service import conversation_service
from app.schemas.schemas import (
    TelephonyInboundRequest, TelephonyEventRequest,
    TelephonyRecordingRequest, TelephonyTranscriptRequest
)

async def verify_webhook(x_webhook_secret: Optional[str] = Header(None)):
    """Telephony webhooks need the shared secret. Without one configured they only run in development
    (the browser IVR simulator); in production they stay disabled."""
    secret = settings.TELEPHONY_WEBHOOK_SECRET
    if not secret:
        if settings.is_production:
            raise HTTPException(status_code=503, detail="Telephony is not configured")
        return
    if not x_webhook_secret or not hmac.compare_digest(x_webhook_secret, secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

router = APIRouter(prefix="/telephony", tags=["Telephony & IVR Channel"], dependencies=[Depends(verify_webhook)])

# Active Call Sessions Map (Call SID -> Session Token)
CALL_SESSION_MAP: Dict[str, str] = {}

@router.post("/inbound")
async def handle_inbound_call(
    req: TelephonyInboundRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Inbound Call Webhook:
    Called when a citizen dials the GramSetu helpline.
    """
    session = await conversation_service.create_session(
        db,
        channel="IVR_TELEPHONE",
        caller_phone=req.caller_number,
        language="auto"      # S-13: the caller's language is identified from their voice, like on the web page
    )
    CALL_SESSION_MAP[req.call_sid] = session.session_token

    segs = _helpline_segments(session.language)
    greeting = " ".join(x["text"] for x in segs)

    ivr_response = telephony_provider.generate_ivr_response(
        prompt=greeting,
        gather_speech=True,
        action_url="/api/v1/telephony/recording",
        segments=segs, timeout_seconds=int(_settings.CAPTURE_SILENCE_SECONDS)
    )

    return {
        "call_sid": req.call_sid,
        "session_token": session.session_token,
        "greeting": greeting,
        "speech_segments": segs,
        "recording_notice": RECORDING_NOTICE,   # play this after the greeting: it is the caller's consent to the recording
        "ivr_instructions": ivr_response["instructions"],
        "twiml_xml": ivr_response["twiml_xml"]
    }

@router.post("/events")
async def handle_telephony_events(req: TelephonyEventRequest):
    """
    Telephony Call Progress Events (ringing, answered, completed, hung_up).
    """
    return {
        "call_sid": req.call_sid,
        "event": req.event,
        "status": "acknowledged"
    }

RECORDING_NOTICE = "This call is recorded so that an officer can listen to your complaint."


def _helpline_segments(first: str):
    """Greeting + recording notice in Kannada, Hindi and English (the caller's likely language first)."""
    intro, notice = multi("helpline_intro", first), multi("recording_notice", first)
    return [{"language": a["language"], "text": f"{a['text']} {b['text']}"} for a, b in zip(intro, notice)]


async def _call_token(db: AsyncSession, call_sid: str, caller: Optional[str] = None) -> str:
    token = CALL_SESSION_MAP.get(call_sid)
    if token:
        try:
            await conversation_service.get_session(db, token)   # the remembered session may be gone or expired (server restart, long pause)
        except HTTPException:
            token = None
    if not token:
        session = await conversation_service.create_session(db, channel="IVR_TELEPHONE", caller_phone=caller, language="auto")
        token = session.session_token
        CALL_SESSION_MAP[call_sid] = token
    return token


async def _ingest_call_audio(db: AsyncSession, call_sid: str, data: bytes, duration: Optional[float], caller: Optional[str] = None):
    """KI-26: a phone caller's recording goes through exactly the same path as a web recording:
    original saved first (private, immutable), then transcribed, then fed to the same conversation. The caller was told
    'this call is recorded' at the start of the call, which is the consent for storing it."""
    token = await _call_token(db, call_sid, caller)
    session = await conversation_service.get_session(db, token)
    upload_id = f"{call_sid}-{hashlib.sha256(data).hexdigest()[:16]}"[:64]   # a retried webhook never stores the clip twice
    rec = await audio_service.save_original(db, token, data, f"{call_sid}.audio", duration, session.language, True, upload_id)
    if rec.transcription_status in ("PENDING", "FAILED"):
        rec = await audio_service.transcribe(db, rec, conversation_service.stt_language(session))
    return await conversation_service.handle_audio(db, session, rec)


def _ivr_reply(call_sid: str, turn) -> dict:
    prompt = turn.clarification_prompt or "Thank you."
    finish_call = turn.current_state in ["SUCCESS", "IDLE", "CANCELLED"]
    ivr = telephony_provider.generate_ivr_response(prompt=prompt, gather_speech=not finish_call, finish_call=finish_call, language=turn.language,
                                                   segments=turn.speech_segments or None, timeout_seconds=int(_settings.CAPTURE_SILENCE_SECONDS))
    return {"call_sid": call_sid, "turn_result": turn, "ivr_instructions": ivr["instructions"], "twiml_xml": ivr["twiml_xml"]}


def _is_public_host(host: str) -> bool:
    """SSRF guard: never download from a private, loopback or link-local address."""
    try:
        for info in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


@router.post("/recording")
async def handle_recording(
    req: TelephonyRecordingRequest,
    db: AsyncSession = Depends(get_db)
):
    """Provider webhook: the caller finished speaking and the provider gives a recording URL.
    The server downloads it only from hosts listed in TELEPHONY_RECORDING_HOSTS (https, no redirects, size-limited).
    Without that setting use /telephony/recording-upload (the provider or the simulator posts the audio file itself)."""
    hosts = settings.telephony_recording_hosts
    if not hosts:
        raise HTTPException(status_code=501, detail="Set TELEPHONY_RECORDING_HOSTS in apps/api/.env to the provider's recording host, "
                                                     "or post the audio file to /telephony/recording-upload.")
    u = urlparse(req.recording_url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or host not in hosts:
        raise HTTPException(status_code=403, detail="Recording host is not allowed")
    if not _is_public_host(host):
        raise HTTPException(status_code=403, detail="Recording host is not reachable")
    url = req.recording_url
    if host.endswith("twilio.com") and not urlparse(url).path.rsplit("/", 1)[-1].count("."):
        url += ".wav"   # Twilio serves the audio when the recording resource URL ends in .wav / .mp3
    auth = (settings.TELEPHONY_PROVIDER_USER, settings.TELEPHONY_PROVIDER_PASSWORD) if settings.TELEPHONY_PROVIDER_USER else None   # Twilio: SID/token, Exotel: key/token
    try:
        async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS, follow_redirects=False) as client:
            r = await client.get(url, auth=auth)
    except Exception:
        raise HTTPException(status_code=502, detail="Could not download the recording")
    if r.status_code != 200 or not r.content:
        raise HTTPException(status_code=502, detail=f"Provider returned HTTP {r.status_code} for the recording")
    if len(r.content) > settings.TELEPHONY_MAX_RECORDING_BYTES:
        raise HTTPException(status_code=413, detail="Recording too large")
    turn = await _ingest_call_audio(db, req.call_sid, r.content, float(req.duration_seconds))
    return _ivr_reply(req.call_sid, turn)


@router.post("/recording-upload")
async def handle_recording_upload(
    call_sid: str = Form(..., max_length=64), duration_seconds: Optional[float] = Form(None),
    caller_phone: Optional[str] = Form(None, max_length=20), file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """The call recording posted directly (provider that pushes audio, or the browser IVR simulator)."""
    data = await file.read()
    if len(data) > settings.TELEPHONY_MAX_RECORDING_BYTES:
        raise HTTPException(status_code=413, detail="Recording too large")
    turn = await _ingest_call_audio(db, call_sid, data, duration_seconds, caller_phone)
    return _ivr_reply(call_sid, turn)

@router.post("/transcript")
async def handle_transcript(
    req: TelephonyTranscriptRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Direct Telephony Speech-to-Text streaming webhook.
    """
    session_token = CALL_SESSION_MAP.get(req.call_sid)
    if not session_token:
        session = await conversation_service.create_session(db, channel="IVR_TELEPHONE")
        session_token = session.session_token
        CALL_SESSION_MAP[req.call_sid] = session_token

    turn_result = await conversation_service.process_speech_turn(
        db=db,
        session_token=session_token,
        user_text=req.transcript
    )

    prompt = turn_result.clarification_prompt or "Thank you."
    finish_call = turn_result.current_state in ["SUCCESS", "IDLE"]

    ivr = telephony_provider.generate_ivr_response(
        prompt=prompt,
        gather_speech=not finish_call,
        finish_call=finish_call
    )

    return {
        "call_sid": req.call_sid,
        "turn_result": turn_result,
        "ivr_instructions": ivr["instructions"],
        "twiml_xml": ivr["twiml_xml"]
    }

class IVRSimulationStep(BaseModel):
    call_sid: str
    caller_phone: str = "9876543210"
    user_speech_input: Optional[str] = None
    action: str = "DIAL" # DIAL, SPEAK, CONFIRM, HANGUP

@router.post("/simulate-call")
async def simulate_ivr_call(
    step: IVRSimulationStep,
    db: AsyncSession = Depends(get_db)
):
    """
    Interactive IVR Simulator endpoint for testing telephony flow end-to-end.
    """
    if step.action == "DIAL":
        session = await conversation_service.create_session(
            db, channel="IVR_TELEPHONE", caller_phone=step.caller_phone, language="auto"
        )
        CALL_SESSION_MAP[step.call_sid] = session.session_token
        segs = _helpline_segments(session.language)
        greeting = " ".join(x["text"] for x in segs)
        ivr = telephony_provider.generate_ivr_response(prompt=greeting, gather_speech=True, segments=segs,
                                                       timeout_seconds=int(_settings.CAPTURE_SILENCE_SECONDS))
        return {
            "step": "GREETING",
            "system_speech": greeting,
            "speech_segments": segs,
            "recording_notice": RECORDING_NOTICE,
            "session_token": session.session_token,
            "twiml_xml": ivr["twiml_xml"]
        }

    session_token = CALL_SESSION_MAP.get(step.call_sid)
    if not session_token:
        session = await conversation_service.create_session(
            db, channel="IVR_TELEPHONE", caller_phone=step.caller_phone, language="auto"
        )
        session_token = session.session_token
        CALL_SESSION_MAP[step.call_sid] = session_token

    text = step.user_speech_input or ("Register it" if step.action == "CONFIRM" else "Cancel")
    turn = await conversation_service.process_speech_turn(db, session_token=session_token, user_text=text)

    prompt = turn.clarification_prompt or "Thank you for contacting GramSetu."
    finish = turn.current_state in ["SUCCESS", "IDLE"]
    ivr = telephony_provider.generate_ivr_response(prompt=prompt, gather_speech=not finish, finish_call=finish)

    return {
        "step": turn.current_state,
        "system_speech": prompt,
        "ticket_id": turn.ticket_id,
        "session_token": session_token,
        "collected_data": turn.collected_data,
        "missing_fields": turn.missing_fields,
        "twiml_xml": ivr["twiml_xml"]
    }
