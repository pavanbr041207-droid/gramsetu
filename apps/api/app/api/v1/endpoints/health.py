from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import get_db
from app.providers.audio_prep import ffmpeg_available

router = APIRouter(tags=["Health & Metadata"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    from app.providers.ai import get_stt_chain, get_llm
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "healthy" if db_ok else "degraded", "database": "connected" if db_ok else "error",
            "service": "GramSetu Core API", "version": settings.VERSION,
            "speech_recognition": [p.name for p in get_stt_chain()], "llm": get_llm().name,
            "llm_configured": bool(get_llm().available),
            "stt_key_present": {"sarvam": bool(settings.SARVAM_API_KEY), "openai": bool(settings.OPENAI_API_KEY)},
            "ffmpeg_available": ffmpeg_available(), "stt_model": settings.SARVAM_STT_MODEL,
            "tts_provider": settings.TTS_PROVIDER}


@router.get("/ready")
async def readiness_check():
    return {"ready": True}
