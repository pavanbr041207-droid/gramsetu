import os
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.models.entities import GramPanchayat, Village, ComplaintCategory

router = APIRouter(prefix="/panchayat", tags=["Panchayat identity (public)"])


class PublicWard(BaseModel):
    id: str
    ward_number: int
    ward_name: str


class PublicVillage(BaseModel):
    id: str
    code: str
    name: str
    name_kn: Optional[str] = None
    name_hi: Optional[str] = None
    wards: List[PublicWard] = []


class PublicCategory(BaseModel):
    code: str
    name_en: str
    name_kn: Optional[str] = None
    name_hi: Optional[str] = None


class PublicPanchayat(BaseModel):
    configured: bool
    id: Optional[str] = None
    name: Optional[str] = None
    name_kn: Optional[str] = None
    name_hi: Optional[str] = None
    district: Optional[str] = None
    taluk: Optional[str] = None
    state: Optional[str] = None
    leader_name: Optional[str] = None
    leader_designation: Optional[str] = None
    has_leader_photo: bool = False
    has_logo: bool = False
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    office_address: Optional[str] = None
    languages: List[str] = ["kn", "hi", "en"]
    selected_village: Optional[PublicVillage] = None
    villages: List[PublicVillage] = []
    categories: List[PublicCategory] = []
    stt_available: bool = False
    ai_available: bool = False
    theme: Optional[Dict[str, Any]] = None      # CR#1: the admin-controlled appearance (same object as GET /theme/public)


@router.get("/public", response_model=PublicPanchayat)
async def public_panchayat(village_code: Optional[str] = Query(None, max_length=20), db: AsyncSession = Depends(get_db)):
    """Everything the citizen homepage shows. Contains no personal data."""
    from app.providers.ai import get_stt_chain, get_llm
    gp = None
    if village_code:
        v = (await db.execute(select(Village).where(Village.code == village_code, Village.is_active == True))).scalars().first()
        if v and v.gram_panchayat_id:
            gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == v.gram_panchayat_id, GramPanchayat.is_active == True))).scalars().first()
    if not gp:
        gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True).order_by(GramPanchayat.created_at))).scalars().first()
    cats = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.is_active == True).order_by(ComplaintCategory.sort_order))).scalars().all()
    stt_ok = any(p.name != "none" for p in get_stt_chain())
    base = dict(categories=[PublicCategory(code=c.code, name_en=c.name_en, name_kn=c.name_kn, name_hi=c.name_hi) for c in cats],
                stt_available=stt_ok, ai_available=bool(get_llm().available))
    from app.api.v1.endpoints.theme import public_view, _row
    if not gp:
        return PublicPanchayat(configured=False, theme=public_view(None), **base)
    vq = select(Village).where(Village.gram_panchayat_id == gp.id, Village.is_active == True).options(selectinload(Village.wards)).order_by(Village.name)
    villages = [PublicVillage(id=v.id, code=v.code, name=v.name, name_kn=v.name_kn, name_hi=v.name_hi,
                              wards=[PublicWard(id=w.id, ward_number=w.ward_number, ward_name=w.ward_name) for w in sorted(v.wards, key=lambda w: w.ward_number)])
                for v in (await db.execute(vq)).scalars().all()]
    selected = next((v for v in villages if v.code == village_code), None) if village_code else None
    return PublicPanchayat(
        configured=True, id=gp.id, name=gp.name, name_kn=gp.name_kn, name_hi=gp.name_hi, district=gp.district, taluk=gp.taluk,
        state=gp.state, leader_name=gp.leader_name, leader_designation=gp.leader_designation,
        has_leader_photo=bool(gp.leader_photo_file), has_logo=bool(gp.logo_file), contact_phone=gp.contact_phone,
        contact_email=gp.contact_email, office_address=gp.office_address,
        languages=[l for l in (gp.available_languages or ["kn", "hi", "en"]) if l in settings.SUPPORTED_LANGUAGES],
        selected_village=selected, villages=villages, theme=public_view(await _row(db, gp.id)), **base)


def _serve(gp_file: Optional[str]):
    if not gp_file:
        raise HTTPException(status_code=404, detail="Not configured")
    path = os.path.abspath(os.path.join(settings.LOCAL_STORAGE_DIR, "panchayat", gp_file))
    root = os.path.abspath(os.path.join(settings.LOCAL_STORAGE_DIR, "panchayat"))
    if not path.startswith(root + os.sep) or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"})


@router.get("/{gp_id}/leader-photo")
async def leader_photo(gp_id: str, db: AsyncSession = Depends(get_db)):
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == gp_id))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="Not found")
    return _serve(gp.leader_photo_file)


@router.get("/{gp_id}/logo")
async def logo(gp_id: str, db: AsyncSession = Depends(get_db)):
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == gp_id))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="Not found")
    return _serve(gp.logo_file)


class HierarchyLevel(BaseModel):
    level: str                     # STATE | DISTRICT | TALUK | GRAM_PANCHAYAT | GRAM_SETU
    name: Optional[str] = None
    name_kn: Optional[str] = None
    name_hi: Optional[str] = None


@router.get("/hierarchy", response_model=List[HierarchyLevel])
async def hierarchy(db: AsyncSession = Depends(get_db)):
    """CIT-11: State > District > Taluk > Gram Panchayat > GramSetu, for the chart on the citizen page. Names only, no personal data."""
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True).order_by(GramPanchayat.created_at))).scalars().first()
    if not gp:
        return [HierarchyLevel(level="GRAM_SETU", name="GramSetu")]
    return [HierarchyLevel(level="STATE", name=gp.state), HierarchyLevel(level="DISTRICT", name=gp.district),
            HierarchyLevel(level="TALUK", name=gp.taluk),
            HierarchyLevel(level="GRAM_PANCHAYAT", name=gp.name, name_kn=gp.name_kn, name_hi=gp.name_hi),
            HierarchyLevel(level="GRAM_SETU", name="GramSetu")]
