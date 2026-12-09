"""Camera (owner request S-13): a citizen can add up to MAX_SESSION_PHOTOS photos of the problem while the complaint is being recorded.

The photos belong to the conversation until the complaint is registered; then they become attachments of that complaint
(private: officials only, deleted automatically after CITIZEN_PHOTO_RETENTION_DAYS). If the citizen cancels, the photos are deleted at once.
"""
import os
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.attachments import _store, _evidence_dir
from app.core.config import settings
from app.models.entities import Attachment, ConversationSession


def photos_of(session: ConversationSession) -> list:
    return list((session.collected_data or {}).get("photos") or [])


async def add_photo(db: AsyncSession, session: ConversationSession, file: UploadFile, consent: bool) -> dict:
    if session.current_state in ("SUCCESS", "CANCELLED") or session.complaint_id:
        raise HTTPException(status_code=409, detail="This conversation is already finished")
    if not consent:
        raise HTTPException(status_code=400, detail="Consent is required to store a photo")
    items = photos_of(session)
    if len(items) >= settings.MAX_SESSION_PHOTOS:
        raise HTTPException(status_code=409, detail=f"At most {settings.MAX_SESSION_PHOTOS} photos")
    saved = await _store(file)     # size + JPEG/PNG/WebP check, random file name
    item = {"id": uuid.uuid4().hex[:12], "file_url": saved["file_url"], "file_size": saved["file_size"], "content_type": saved["content_type"]}
    session.collected_data = {**(session.collected_data or {}), "photos": items + [item]}
    await db.commit()
    return {"id": item["id"], "file_size": item["file_size"], "count": len(items) + 1}


def _delete_file(file_url: str):
    path = os.path.join(_evidence_dir(), os.path.basename(file_url))
    if os.path.exists(path):
        os.remove(path)


async def remove_photo(db: AsyncSession, session: ConversationSession, photo_id: str) -> int:
    items = photos_of(session)
    keep = [p for p in items if p["id"] != photo_id]
    if len(keep) == len(items):
        raise HTTPException(status_code=404, detail="Photo not found")
    for p in items:
        if p["id"] == photo_id:
            _delete_file(p["file_url"])
    session.collected_data = {**(session.collected_data or {}), "photos": keep}
    await db.commit()
    return len(keep)


async def purge_photos(session: ConversationSession):
    """Cancel: delete the files now. (The caller clears collected_data.)"""
    for p in photos_of(session):
        _delete_file(p["file_url"])


async def attach_to_complaint(db: AsyncSession, session: ConversationSession, complaint_id: str) -> int:
    n = 0
    until = datetime.now(timezone.utc) + timedelta(days=settings.CITIZEN_PHOTO_RETENTION_DAYS)
    for p in photos_of(session):
        db.add(Attachment(complaint_id=complaint_id, file_name=os.path.basename(p["file_url"]), file_url=p["file_url"], file_type=p["content_type"],
                          file_size=p["file_size"], attachment_type="CITIZEN_PHOTO", uploaded_by_role="CITIZEN", retention_until=until))
        n += 1
    return n
