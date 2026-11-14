"""Photo evidence. Stored privately and served only to authenticated officials (never public URLs)."""
import os
import re
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import rate_limit_complaints
from app.core.security import RoleChecker
from app.services.conversation_service import conversation_service

router = APIRouter(prefix="/attachments", tags=["Photo evidence"])
OFFICIALS = ["EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
NAME_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp)$")


def sniff_image(data: bytes):
    if data[:3] == b"\xff\xd8\xff": return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "webp"
    return None


def _evidence_dir() -> str:
    d = os.path.abspath(os.path.join(settings.LOCAL_STORAGE_DIR, "evidence"))
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


async def _store(file: UploadFile) -> dict:
    data = await file.read()
    if len(data) > settings.MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image too large")
    ext = sniff_image(data)
    if not ext:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG or WebP images are allowed")
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(_evidence_dir(), name), "wb") as f:
        f.write(data)
    return {"file_url": f"/api/v1/attachments/files/{name}", "file_size": len(data), "content_type": f"image/{'jpeg' if ext == 'jpg' else ext}"}


@router.post("/evidence")
async def upload_evidence(file: UploadFile = File(...), user: dict = Depends(RoleChecker(OFFICIALS))):
    return await _store(file)


@router.post("/citizen-photo", dependencies=[Depends(rate_limit_complaints)])
async def upload_citizen_photo(session_token: str = Form(...), file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    await conversation_service.get_session(db, session_token)   # must belong to a real conversation
    return await _store(file)


@router.get("/files/{filename}")
async def serve_file(filename: str, user: dict = Depends(RoleChecker(OFFICIALS))):
    if not NAME_RE.match(filename):
        raise HTTPException(status_code=404, detail="File not found")
    path = os.path.join(_evidence_dir(), filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
