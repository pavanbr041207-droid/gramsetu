from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import client_ip
from app.core.security import RoleChecker, get_current_user_payload
from app.models.entities import AudioRecording, Complaint, AudioAccessLog
from app.services.audio_service import audio_service
from app.services.complaint_service import assert_can_access

router = APIRouter(prefix="/audio", tags=["Original audio evidence (officials only)"])
OFFICIALS = ["EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
ADMINS = ["PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]


async def _authorised(db: AsyncSession, audio_id: str, user: dict, request: Request) -> AudioRecording:
    rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == audio_id))).scalars().first()
    if not rec or not rec.complaint_id:   # unlinked drafts are not accessible through the API at all
        raise HTTPException(status_code=404, detail="Recording not found")
    complaint = (await db.execute(select(Complaint).where(Complaint.id == rec.complaint_id))).scalars().first()
    try:
        await assert_can_access(db, complaint, user)
    except HTTPException:
        await audio_service.log_access(db, rec.id, user, "DENIED", client_ip(request))
        raise
    return rec


@router.get("/{audio_id}/stream")
async def stream_audio(audio_id: str, request: Request, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    """Authenticated playback. Never a public file URL. Every play is logged."""
    rec = await _authorised(db, audio_id, user, request)
    data = audio_service.read_bytes(rec)
    await audio_service.log_access(db, rec.id, user, "PLAY", client_ip(request))
    return Response(content=data, media_type=rec.mime_type,
                    headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"})


class VerifyTranscript(BaseModel):
    transcript_verified: str = Field(..., min_length=2, max_length=4000)


@router.put("/{audio_id}/verified-transcript")
async def set_verified_transcript(audio_id: str, body: VerifyTranscript, request: Request,
                                  user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    """Officer-corrected transcript. Stored separately; the original STT output and the audio stay untouched."""
    rec = await _authorised(db, audio_id, user, request)
    rec.transcript_verified, rec.processing_status = body.transcript_verified.strip(), "REVIEWED"
    await db.commit()
    return {"ok": True}


@router.post("/{audio_id}/retranscribe")
async def retranscribe(audio_id: str, request: Request, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    rec = await _authorised(db, audio_id, user, request)
    rec = await audio_service.transcribe(db, rec)
    return {"transcription_status": rec.transcription_status, "transcript_original": rec.transcript_original, "error": rec.transcript_error}


@router.get("/{audio_id}/access-log")
async def access_log(audio_id: str, user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(AudioAccessLog).where(AudioAccessLog.audio_id == audio_id).order_by(AudioAccessLog.created_at.desc()).limit(200))).scalars().all()
    return [{"action": r.action, "role": r.role, "user_id": r.user_id, "at": r.created_at, "ip": r.ip_address} for r in rows]


@router.delete("/{audio_id}", status_code=204)
async def delete_audio(audio_id: str, request: Request, user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    """Retention / erasure request. Overwrites then removes the file; metadata and an audit row remain."""
    rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == audio_id))).scalars().first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recording not found")
    await audio_service.delete_recording(db, rec, user, client_ip(request))
