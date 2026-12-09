"""Original citizen audio: private storage, immutability, transcription, access audit, retention."""
import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import AudioRecording, AudioAccessLog, Village, Ward, Department, Complaint
import logging
from app.providers.ai import transcribe_with_fallback
from app.providers.audio_prep import analyze_audio

logger = logging.getLogger("GramSetu.Audio")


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
        speech_detected: Optional[bool] = None,
        voiced_ms: Optional[int] = None,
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
        seq = ((await db.execute(select(func.count()).select_from(AudioRecording).where(AudioRecording.session_token == session_token))).scalar() or 0) + 1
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
            sequence=seq, speech_detected=speech_detected, voiced_ms=voiced_ms,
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
    async def build_hints(db: AsyncSession) -> list:
        """Names the citizen is likely to say (villages, wards, departments, recent landmarks) to bias recognition."""
        out = []
        for v in (await db.execute(select(Village).where(Village.is_active == True))).scalars().all():
            out += [x for x in [v.name, v.name_kn, v.name_hi] if x] + list(v.aliases or [])
        out += [w for (w,) in (await db.execute(select(Ward.ward_name))).all() if w]
        for d in (await db.execute(select(Department).where(Department.is_active == True))).scalars().all():
            out += [x for x in [d.name_kn, d.name_hi] if x]
        recent = (await db.execute(select(Complaint.landmark).where(Complaint.landmark.is_not(None)).order_by(Complaint.created_at.desc()).limit(25))).scalars().all()
        out += [l for l in recent if l]
        seen, uniq = set(), []
        for t in out:
            t = " ".join(str(t).split())                                   # one line, single spaces, no control characters
            k = t.casefold()
            if (2 <= len(t) <= 40 and len(t.split()) <= 4 and k not in seen and not any(ch in t for ch in '"\\{}[]')
                    and not t.replace(" ", "").isdigit() and k not in ("no landmark", "skip", "none", "nothing", "no")):
                seen.add(k)
                uniq.append(t)
        return uniq

    @staticmethod
    async def transcribe(db: AsyncSession, rec: AudioRecording, language: Optional[str] = None) -> AudioRecording:
        """Failure here never touches the stored audio; status + error are recorded."""
        rec.transcription_status = "PROCESSING"
        rec.transcription_attempts = (rec.transcription_attempts or 0) + 1
        await db.commit()
        stats = None
        try:
            data = AudioService.read_bytes(rec)
            stats = await analyze_audio(data)
            if stats:
                logger.info("audio clip %s: %.1f s, mean %.0f dB, peak %.0f dB", rec.id[:8], stats["duration"], stats["mean_db"], stats["max_db"])
                if stats["max_db"] < settings.STT_MIN_PEAK_DB:          # nothing but silence: do not pay for or trust a transcript
                    rec.transcription_status = "EMPTY"
                    rec.transcript_error = f"Recording is silent or too quiet (peak {stats['max_db']:.0f} dB, {stats['duration']:.1f} s)"
                    await db.commit()
                    return rec
            hints = await AudioService.build_hints(db)
            res = await transcribe_with_fallback(data, rec.mime_type, language or rec.language or "en", hints)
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
            rec.transcript_confidence = res.language_probability if res.language_probability is not None else res.confidence   # language-identification probability
            rec.transcript_error = None
        elif res.error == "EMPTY" or (res.ok and not res.text.strip()):
            detail = f" ({stats['duration']:.1f} s, mean {stats['mean_db']:.0f} dB, peak {stats['max_db']:.0f} dB)" if stats else ""
            rec.transcription_status, rec.transcript_error = "EMPTY", f"The speech service found no speech{detail}"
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
    async def pick_primary(db: AsyncSession, session_token: str) -> Optional[AudioRecording]:
        """The original complaint recording: the first clip of the conversation that contains speech (with a transcript if possible)."""
        clips = (await db.execute(select(AudioRecording).where(
            AudioRecording.session_token == session_token, AudioRecording.deleted_at.is_(None),
            AudioRecording.transcription_status != "EMPTY").order_by(AudioRecording.sequence, AudioRecording.created_at))).scalars().all()
        clips = [c for c in clips if c.speech_detected is not False]
        return next((c for c in clips if c.transcription_status == "SUCCEEDED"), clips[0] if clips else None)

    @staticmethod
    async def link_session_recordings(db: AsyncSession, session_token: str, complaint_id: str) -> int:
        """Every clip that contains speech belongs to the complaint (answers, corrections), not only the last one.
        Silent/empty clips stay unlinked drafts. Returns the number linked."""
        clips = (await db.execute(select(AudioRecording).where(
            AudioRecording.session_token == session_token, AudioRecording.deleted_at.is_(None),
            AudioRecording.transcription_status != "EMPTY"))).scalars().all()
        n = 0
        for c in clips:
            if c.speech_detected is False:
                continue
            if c.complaint_id in (None, complaint_id):
                await AudioService.link_to_complaint(db, c, complaint_id)
                n += 1
        await db.flush()
        return n

    @staticmethod
    async def link_to_complaint(db: AsyncSession, rec: AudioRecording, complaint_id: str):
        rec.complaint_id = complaint_id
        rec.retention_until = datetime.now(timezone.utc) + timedelta(days=settings.AUDIO_RETENTION_DAYS)  # long policy once linked


audio_service = AudioService()
