"""CR#1: appearance settings. Public read (cached), admin read/save/reset/history."""
import hashlib
import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request, Response
from datetime import datetime, timezone
from sqlalchemy import select, desc, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import CodedHTTPException
from app.core.security import RoleChecker
from app.models.entities import GramPanchayat, PanchayatTheme, ThemeHistory
from app.services.theme_service import ThemeIn, build_theme, changed_fields, default_theme

router = APIRouter(tags=["Theme"])
ADMINS = ["PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]


async def _gp(db: AsyncSession) -> GramPanchayat:
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True).order_by(GramPanchayat.created_at))).scalars().first()
    if not gp:
        raise CodedHTTPException(404, "No Panchayat configured", "NOT_FOUND")
    return gp


async def _row(db: AsyncSession, gp_id: str):
    return (await db.execute(select(PanchayatTheme).where(PanchayatTheme.panchayat_id == gp_id))).scalars().first()


def _iso(dt):
    if not dt:
        return None
    from datetime import timezone
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def public_view(row) -> Dict[str, Any]:
    """The public object: the stored fields + version + updated_at. Never `updated_by`."""
    data = {**default_theme(), **(row.data if row else {})}
    return {**data, "version": row.version if row else 0, "updated_at": _iso(row.updated_at) if row else None}


async def public_theme(db: AsyncSession) -> Dict[str, Any]:
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True).order_by(GramPanchayat.created_at))).scalars().first()
    return public_view(await _row(db, gp.id) if gp else None)


def etag_of(obj: Dict[str, Any]) -> str:
    return 'W/"' + hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16] + '"'


@router.get("/theme/public")
async def theme_public(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    obj = await public_theme(db)
    tag = etag_of(obj)
    headers = {"ETag": tag, "Cache-Control": f"public, max-age={settings.THEME_CACHE_SECONDS}" if settings.THEME_CACHE_SECONDS > 0 else "no-cache"}
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return obj


def _admin_view(row) -> Dict[str, Any]:
    return {**public_view(row), "updated_by": row.updated_by if row else None}


@router.get("/admin/theme")
async def theme_admin(user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    gp = await _gp(db)
    return _admin_view(await _row(db, gp.id))


async def _conflict(db: AsyncSession, gp_id: str):
    await db.rollback()          # (rollback expires loaded objects, so only plain values are used after it)
    row = await _row(db, gp_id)
    return CodedHTTPException(409, "The appearance was changed by someone else. Reload and try again.", "THEME_VERSION_CONFLICT",
                              {"current_version": row.version if row else 0})


async def _save(db: AsyncSession, gp: GramPanchayat, row, expected: int, data: Dict[str, Any], user: dict, action: str):
    """Atomic compare-and-swap: the write succeeds only if the stored version is still `expected`.
    Two admins saving at the same moment (even the very first save, when there is no row yet) can never both win and never give a 500:
    the loser gets 409 THEME_VERSION_CONFLICT."""
    gp_id = gp.id
    old = dict(row.data) if row else default_theme()
    changed = changed_fields(old, data)
    who, now = user.get("username"), datetime.now(timezone.utc)
    if expected == 0:
        db.add(PanchayatTheme(panchayat_id=gp_id, data=data, version=1, updated_by=who, updated_at=now))
        try:
            await db.flush()      # the unique key on panchayat_id decides who is first
        except IntegrityError:
            raise await _conflict(db, gp_id)
    else:
        res = await db.execute(update(PanchayatTheme).where(PanchayatTheme.panchayat_id == gp_id, PanchayatTheme.version == expected)
                               .values(data=data, version=expected + 1, updated_by=who, updated_at=now))
        if res.rowcount != 1:
            raise await _conflict(db, gp_id)
    db.add(ThemeHistory(panchayat_id=gp_id, version=expected + 1, updated_by=who, changed_fields=changed, action=action))   # audit: who, when, which fields
    await db.commit()
    return await _row(db, gp_id)


@router.put("/admin/theme")
async def theme_save(body: ThemeIn, user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    gp = await _gp(db)
    row = await _row(db, gp.id)
    current = row.version if row else 0
    if body.version != current:   # two admins editing at once
        raise CodedHTTPException(409, "The appearance was changed by someone else. Reload and try again.", "THEME_VERSION_CONFLICT", {"current_version": current})
    data = build_theme(body)
    return _admin_view(await _save(db, gp, row, current, data, user, "SAVE"))


@router.post("/admin/theme/reset")
async def theme_reset(user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    gp = await _gp(db)
    row = await _row(db, gp.id)
    return _admin_view(await _save(db, gp, row, row.version if row else 0, default_theme(), user, "RESET"))


@router.get("/admin/theme/history")
async def theme_history(user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    gp = await _gp(db)
    rows = (await db.execute(select(ThemeHistory).where(ThemeHistory.panchayat_id == gp.id).order_by(desc(ThemeHistory.created_at), desc(ThemeHistory.version)).limit(20))).scalars().all()
    return [{"version": h.version, "updated_at": _iso(h.created_at), "updated_by": h.updated_by, "action": h.action, "changed_fields": h.changed_fields} for h in rows]
