from typing import Optional, Dict, Any
import hmac
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from app.core.config import settings
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.entities import ConversationSession
from app.providers.telephony import telephony_provider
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
        language="en"
    )
    CALL_SESSION_MAP[req.call_sid] = session.session_token

    greeting = (
        "Namaste. Welcome to GramSetu Gram Panchayat Helpline. "
        "Please describe your civic complaint after the beep. Mention the problem and your village name."
    )

    ivr_response = telephony_provider.generate_ivr_response(
        prompt=greeting,
        gather_speech=True,
        action_url="/api/v1/telephony/recording"
    )

    return {
        "call_sid": req.call_sid,
        "session_token": session.session_token,
        "greeting": greeting,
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

@router.post("/recording")
async def handle_recording(
    req: TelephonyRecordingRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Telephony Recording Webhook:
    Called when caller finishes speaking their complaint.
    """
    session_token = CALL_SESSION_MAP.get(req.call_sid)
    if not session_token:
        # Fallback to creating a new session
        session = await conversation_service.create_session(db, channel="IVR_TELEPHONE")
        session_token = session.session_token
        CALL_SESSION_MAP[req.call_sid] = session_token

    # Fetching the provider's recording and transcribing it is provider specific (Exotel/Twilio) and not integrated.
    # We never substitute a fake transcript: the caller is told the recording step is unavailable.
    raise HTTPException(status_code=501, detail="Recording download/transcription is not integrated for this telephony provider. "
                                                 "Use /telephony/transcript with provider speech-to-text output.")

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
            db, channel="IVR_TELEPHONE", caller_phone=step.caller_phone
        )
        CALL_SESSION_MAP[step.call_sid] = session.session_token
        greeting = (
            "Namaste! GramSetu Panchayat Helpline. Please describe your complaint, "
            "including your village name and landmark."
        )
        ivr = telephony_provider.generate_ivr_response(prompt=greeting, gather_speech=True)
        return {
            "step": "GREETING",
            "system_speech": greeting,
            "session_token": session.session_token,
            "twiml_xml": ivr["twiml_xml"]
        }

    session_token = CALL_SESSION_MAP.get(step.call_sid)
    if not session_token:
        session = await conversation_service.create_session(
            db, channel="IVR_TELEPHONE", caller_phone=step.caller_phone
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
