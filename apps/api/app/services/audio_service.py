"""Original citizen audio: private storage, immutability, transcription, access audit, retention."""
import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import AudioRecording, AudioAccessLog
from app.providers.ai import transcribe_with_fallback


def sniff_audio_type(data: bytes) -> Optional[Tuple[str, str]]:
    """Return (mime, extension) from magic bytes. Never trust the client-supplied type."""
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm", "webm"
    if data[:4] == b"OggS":
        return "audio/ogg", "ogg"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav", "wav"
    if data[4:8] == b"ftyp":
        return "audio/mp4", "m4a"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "audio/mpeg", "mp3"
    return None


def _root() -> str:
    path = os.path.abspath(settings.PRIVATE_AUDIO_DIR)
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def _full_path(storage_key: str) -> str:
    root = _root()
    full = os.path.abspath(os.path.join(root, storage_key))
    if not full.startswith(root + os.sep):  # path traversal guard
        raise HTTPException(status_code=400, detail="Invalid storage key")
    return full


class AudioService:
    @staticmethod
    async def save_original(
        db: AsyncSession,
        session_token: str,
        data: bytes,
        original_filename: Optional[str],
        duration_seconds: Optional[float],
        language: str,
        consent: bool,
        client_upload_id: Optional[str],
    ) -> AudioRecording:
        if not consent:
            raise HTTPException(status_code=400, detail="Recording consent is required")
        if client_upload_id:  # idempotent retry after network failure
            existing = (await db.execute(select(AudioRecording).where(
                AudioRecording.session_token == session_token,
                AudioRecording.client_upload_id == client_upload_id))).scalars().first()
            if existing:
                return existing
        if not data:
            raise HTTPException(status_code=400, detail="Empty recording")
        if len(data) > settings.MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Recording too large")
        kind = sniff_audio_type(data)
        if not kind:
            raise HTTPException(status_code=415, detail="Unsupported audio format")
        if duration_seconds and duration_seconds > settings.MAX_AUDIO_SECONDS:
            raise HTTPException(status_code=413, detail="Recording too long")
        mime, ext = kind

        now = datetime.now(timezone.utc)
        key = f"{now:%Y/%m}/{uuid.uuid4().hex}.{ext}"
        full = _full_path(key)
        os.makedirs(os.path.dirname(full), mode=0o700, exist_ok=True)
        fd = os.open(full, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)

        rec = AudioRecording(
            session_token=session_token, client_upload_id=client_upload_id, storage_key=key,
            original_filename=(os.path.basename(original_filename)[:120] if original_filename else None),
            mime_type=mime, size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
            duration_seconds=duration_seconds, language=language, consent_given=True, consent_at=now,
            recorded_at=now, transcription_status="PENDING", processing_status="NEW",
            retention_until=now + timedelta(days=settings.DRAFT_AUDIO_RETENTION_DAYS),
        )
        db.add(rec)
        await db.commit()  # committed BEFORE transcription: audio survives any later failure
        await db.refresh(rec)
        return rec

    @staticmethod
    def read_bytes(rec: AudioRecording) -> bytes:
        if rec.deleted_at:
            raise HTTPException(status_code=410, detail="Recording deleted under retention policy")
        full = _full_path(rec.storage_key)
        if not os.path.exists(full):
            raise HTTPException(status_code=404, detail="Recording file missing")
        with open(full, "rb") as f:
            data = f.read()
        if hashlib.sha256(data).hexdigest() != rec.sha256:
            raise HTTPException(status_code=500, detail="Recording integrity check failed")
        return data

    @staticmethod
    async def transcribe(db: AsyncSession, rec: AudioRecording, language: Optional[str] = None) -> AudioRecording:
        """Failure here never touches the stored audio; status + error are recorded."""
        rec.transcription_status = "PROCESSING"
        rec.transcription_attempts = (rec.transcription_attempts or 0) + 1
        await db.commit()
        try:
            data = AudioService.read_bytes(rec)
            res = await transcribe_with_fallback(data, rec.mime_type, language or rec.language or "en")
        except HTTPException as e:
            rec.transcription_status, rec.transcript_error = "FAILED", str(e.detail)[:250]
            await db.commit()
            return rec
        except Exception as e:  # defensive: any provider bug becomes FAILED, never a lost recording
            rec.transcription_status, rec.transcript_error = "FAILED", type(e).__name__
            await db.commit()
            return rec

        rec.transcript_provider = res.provider
        if res.ok and res.text.strip():
            rec.transcription_status = "SUCCEEDED"
            rec.transcript_original = res.text.strip()   # raw provider output, kept as-is
            rec.detected_language = res.language
            rec.transcript_confidence = res.confidence
            rec.transcript_error = None
        elif res.error == "EMPTY" or (res.ok and not res.text.strip()):
            rec.transcription_status, rec.transcript_error = "EMPTY", "No speech detected"
        else:
            rec.transcription_status, rec.transcript_error = "FAILED", (res.error or "Unknown")[:250]
        await db.commit()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def log_access(db: AsyncSession, audio_id: str, user: Optional[dict], action: str, ip: Optional[str]):
        db.add(AudioAccessLog(audio_id=audio_id, user_id=(user or {}).get("user_id"), role=(user or {}).get("role"),
                              action=action, ip_address=ip))
        await db.commit()

    @staticmethod
    def secure_delete_file(storage_key: str) -> bool:
        full = _full_path(storage_key)
        if not os.path.exists(full):
            return False
        size = os.path.getsize(full)
        with open(full, "r+b") as f:  # overwrite before unlink (best effort; SSD/journaling caveats apply)
            f.write(b"\x00" * size)
            f.flush()
            os.fsync(f.fileno())
        os.remove(full)
        return True

    @staticmethod
    async def delete_recording(db: AsyncSession, rec: AudioRecording, actor: Optional[dict], ip: Optional[str]):
        AudioService.secure_delete_file(rec.storage_key)
        rec.deleted_at = datetime.now(timezone.utc)
        await db.commit()
        await AudioService.log_access(db, rec.id, actor, "DELETE", ip)

    @staticmethod
    async def purge_expired(db: AsyncSession) -> int:
        """Retention job: deletes files past retention_until. Linked recordings get the long policy."""
        now = datetime.now(timezone.utc)
        rows = (await db.execute(select(AudioRecording).where(
            AudioRecording.deleted_at.is_(None), AudioRecording.retention_until.is_not(None)))).scalars().all()
        n = 0
        for r in rows:
            ru = r.retention_until if r.retention_until.tzinfo else r.retention_until.replace(tzinfo=timezone.utc)
            if ru < now:
                await AudioService.delete_recording(db, r, {"user_id": None, "role": "SYSTEM"}, None)
                n += 1
        return n

    @staticmethod
    async def link_to_complaint(db: AsyncSession, rec: AudioRecording, complaint_id: str):
        rec.complaint_id = complaint_id
        rec.retention_until = datetime.now(timezone.utc) + timedelta(days=settings.AUDIO_RETENTION_DAYS)  # long policy once linked


audio_service = AudioService()
