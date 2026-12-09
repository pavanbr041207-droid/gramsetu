import os
import shutil
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.security import RoleChecker, hash_password, validate_password_strength
from app.models.entities import (Department, Employee, Village, Ward, RoutingRule, User, GramPanchayat, ComplaintCategory, Complaint, BlockedWord,
                                 AudioRecording, Attachment, Notification)
from app.schemas.schemas import (AdminAnalyticsOut, DepartmentOut, EmployeeOut, VillageOut, RoutingRuleOut, RoutingRuleUpdate)
from app.services.analytics_service import analytics_service, PENDING
from app.services.complaint_service import complaint_service, to_out
from app.services.sla_service import sla_service
from app.providers.ai import voice_catalogue, synthesize_speech
from app.services.messages import msg
from app.services.audio_service import audio_service
from app.services.escalation_service import run_sla_cycle
from app.services.routing_service import OPEN_STATUSES
from app.api.v1.endpoints.attachments import sniff_image

SENIOR = ["SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
ADMINS = ["PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
router = APIRouter(prefix="/admin", tags=["Administration & Configuration"], dependencies=[Depends(RoleChecker(SENIOR))])
admin_only = Depends(RoleChecker(ADMINS))


# ------------------------------------------------------------------ read
@router.get("/analytics", response_model=AdminAnalyticsOut)
async def get_analytics(db: AsyncSession = Depends(get_db)):
    return await analytics_service.get_dashboard_metrics(db)


@router.get("/departments")
async def list_departments(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Department))).scalars().all()
    return [{"id": d.id, "name": d.name, "code": d.code, "description": d.description, "contact_email": d.contact_email,
             "is_active": d.is_active, "name_kn": d.name_kn, "name_hi": d.name_hi, "responsibilities": d.responsibilities} for d in rows]


@router.get("/employees")
async def list_employees(db: AsyncSession = Depends(get_db)):
    load = dict((await db.execute(select(Complaint.assigned_employee_id, func.count()).where(Complaint.status.in_(OPEN_STATUSES)).group_by(Complaint.assigned_employee_id))).all())
    emps = (await db.execute(select(Employee).options(selectinload(Employee.user), selectinload(Employee.department)))).scalars().all()
    return [{**EmployeeOut(id=e.id, user_id=e.user_id, department_id=e.department_id, village_id=e.village_id, designation=e.designation,
                           employee_code=e.employee_code, is_available=e.is_available, full_name=e.user.full_name if e.user else None,
                           department_name=e.department.name if e.department else None).model_dump(), "open_complaints": load.get(e.id, 0)} for e in emps]


@router.get("/villages", response_model=List[VillageOut])
async def list_villages(db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Village).options(selectinload(Village.wards)))).scalars().all()


@router.get("/categories")
async def list_categories(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ComplaintCategory).order_by(ComplaintCategory.sort_order))).scalars().all()
    return [{"id": c.id, "code": c.code, "name_en": c.name_en, "name_kn": c.name_kn, "name_hi": c.name_hi, "description": c.description,
             "sort_order": c.sort_order, "is_active": c.is_active} for c in rows]


@router.get("/panchayats")
async def list_panchayats(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(GramPanchayat))).scalars().all()
    return [{"id": g.id, "code": g.code, "name": g.name, "name_kn": g.name_kn, "name_hi": g.name_hi, "district": g.district, "taluk": g.taluk,
             "state": g.state, "leader_name": g.leader_name, "leader_designation": g.leader_designation, "has_leader_photo": bool(g.leader_photo_file),
             "has_logo": bool(g.logo_file), "contact_phone": g.contact_phone, "contact_email": g.contact_email, "office_address": g.office_address,
             "available_languages": g.available_languages or ["kn", "hi", "en"], "is_active": g.is_active} for g in rows]


@router.get("/routing-rules", response_model=List[RoutingRuleOut])
async def list_routing_rules(db: AsyncSession = Depends(get_db)):
    deps = {d.id: d.name for d in (await db.execute(select(Department))).scalars().all()}
    return [RoutingRuleOut(id=r.id, category=r.category, department_id=r.department_id, department_name=deps.get(r.department_id),
                           default_priority=r.default_priority, default_sla_hours=r.default_sla_hours, auto_assign=r.auto_assign,
                           is_active=r.is_active) for r in (await db.execute(select(RoutingRule))).scalars().all()]


# ------------------------------------------------------------------ Panchayat identity (admin only)
class PanchayatIn(BaseModel):
    code: Optional[str] = Field(None, max_length=30)
    name: Optional[str] = Field(None, max_length=150)
    name_kn: Optional[str] = Field(None, max_length=150)
    name_hi: Optional[str] = Field(None, max_length=150)
    district: Optional[str] = Field(None, max_length=100)
    taluk: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)   # S-09 / KI-07: the state can now be edited
    leader_name: Optional[str] = Field(None, max_length=150)
    leader_designation: Optional[str] = Field(None, max_length=150)
    contact_phone: Optional[str] = Field(None, max_length=30)
    contact_email: Optional[str] = Field(None, max_length=120)
    office_address: Optional[str] = Field(None, max_length=255)
    available_languages: Optional[List[str]] = None
    is_active: Optional[bool] = None


@router.post("/panchayats", dependencies=[admin_only])
async def create_panchayat(body: PanchayatIn, db: AsyncSession = Depends(get_db)):
    if not body.name or not body.code:
        raise HTTPException(status_code=422, detail="code and name are required")
    if (await db.execute(select(GramPanchayat).where(GramPanchayat.code == body.code))).scalars().first():
        raise HTTPException(status_code=409, detail="Code already exists")
    gp = GramPanchayat(**body.model_dump(exclude_none=True))
    db.add(gp)
    await db.commit()
    return {"id": gp.id}


@router.put("/panchayats/{gp_id}", dependencies=[admin_only])
async def update_panchayat(gp_id: str, body: PanchayatIn, db: AsyncSession = Depends(get_db)):
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == gp_id))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if "available_languages" in data and data["available_languages"]:
        data["available_languages"] = [l for l in data["available_languages"] if l in settings.SUPPORTED_LANGUAGES]
    for k, v in data.items():
        setattr(gp, k, v)
    await db.commit()
    return {"ok": True}


async def _save_gp_image(gp_id: str, kind: str, file: UploadFile, db: AsyncSession):
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == gp_id))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="Not found")
    data = await file.read()
    if len(data) > settings.MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image too large")
    ext = sniff_image(data)
    if not ext:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG or WebP images are allowed")
    root = os.path.abspath(os.path.join(settings.LOCAL_STORAGE_DIR, "panchayat"))
    os.makedirs(root, exist_ok=True)
    name = f"{kind}-{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(root, name), "wb") as f:
        f.write(data)
    old = getattr(gp, f"{kind}_file" if kind == "logo" else "leader_photo_file")
    setattr(gp, "logo_file" if kind == "logo" else "leader_photo_file", name)
    await db.commit()
    if old and os.path.exists(os.path.join(root, old)):
        os.remove(os.path.join(root, old))
    return {"ok": True}


@router.post("/panchayats/{gp_id}/leader-photo", dependencies=[admin_only])
async def upload_leader_photo(gp_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Only an administrator uploads the approved photograph. Nothing is seeded or invented."""
    return await _save_gp_image(gp_id, "leader", file, db)


@router.post("/panchayats/{gp_id}/logo", dependencies=[admin_only])
async def upload_logo(gp_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    return await _save_gp_image(gp_id, "logo", file, db)


# ------------------------------------------------------------------ Villages / wards
class VillageIn(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = Field(None, max_length=20)
    name_kn: Optional[str] = Field(None, max_length=100)
    name_hi: Optional[str] = Field(None, max_length=100)
    aliases: Optional[List[str]] = None
    taluk: Optional[str] = None
    district: Optional[str] = None
    pin_code: Optional[str] = None
    gram_panchayat_id: Optional[str] = None
    is_active: Optional[bool] = None


@router.post("/villages", dependencies=[admin_only])
async def create_village(body: VillageIn, db: AsyncSession = Depends(get_db)):
    if not body.name or not body.code:
        raise HTTPException(status_code=422, detail="name and code are required")
    if (await db.execute(select(Village).where((Village.name == body.name) | (Village.code == body.code)))).scalars().first():
        raise HTTPException(status_code=409, detail="Village name or code already exists")
    v = Village(**body.model_dump(exclude_none=True))
    db.add(v)
    await db.commit()
    return {"id": v.id}


@router.patch("/villages/{vid}", dependencies=[admin_only])
async def update_village(vid: str, body: VillageIn, db: AsyncSession = Depends(get_db)):
    v = (await db.execute(select(Village).where(Village.id == vid))).scalars().first()
    if not v:
        raise HTTPException(status_code=404, detail="Not found")
    for k, val in body.model_dump(exclude_unset=True).items():
        setattr(v, k, val)
    await db.commit()
    return {"ok": True}


class WardIn(BaseModel):
    ward_number: int = Field(..., ge=1, le=99)
    ward_name: str = Field(..., min_length=1, max_length=100)


@router.post("/villages/{vid}/wards", dependencies=[admin_only])
async def add_ward(vid: str, body: WardIn, db: AsyncSession = Depends(get_db)):
    if not (await db.execute(select(Village).where(Village.id == vid))).scalars().first():
        raise HTTPException(status_code=404, detail="Village not found")
    if (await db.execute(select(Ward).where(Ward.village_id == vid, Ward.ward_number == body.ward_number))).scalars().first():
        raise HTTPException(status_code=409, detail="Ward number already exists")
    w = Ward(village_id=vid, ward_number=body.ward_number, ward_name=body.ward_name)
    db.add(w)
    await db.commit()
    return {"id": w.id}


# ------------------------------------------------------------------ Categories / departments / routing
class CategoryIn(BaseModel):
    code: Optional[str] = Field(None, pattern=r"^[A-Z0-9_]{2,50}$")
    name_en: Optional[str] = Field(None, max_length=100)
    name_kn: Optional[str] = Field(None, max_length=100)
    name_hi: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


@router.post("/categories", dependencies=[admin_only])
async def create_category(body: CategoryIn, db: AsyncSession = Depends(get_db)):
    if not body.code or not body.name_en:
        raise HTTPException(status_code=422, detail="code and name_en are required")
    if (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == body.code))).scalars().first():
        raise HTTPException(status_code=409, detail="Category code exists")
    c = ComplaintCategory(**body.model_dump(exclude_none=True))
    db.add(c)
    await db.commit()
    return {"id": c.id}


@router.patch("/categories/{cid}", dependencies=[admin_only])
async def update_category(cid: str, body: CategoryIn, db: AsyncSession = Depends(get_db)):
    c = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.id == cid))).scalars().first()
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    data.pop("code", None)   # codes are referenced by complaints and routing; never renamed
    for k, v in data.items():
        setattr(c, k, v)
    await db.commit()
    return {"ok": True}


class DepartmentIn(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    name_kn: Optional[str] = Field(None, max_length=100)
    name_hi: Optional[str] = Field(None, max_length=100)
    responsibilities: Optional[str] = Field(None, max_length=1000)
    code: Optional[str] = Field(None, pattern=r"^[A-Z0-9_]{2,30}$")
    description: Optional[str] = None
    contact_email: Optional[str] = None
    is_active: Optional[bool] = None


@router.post("/departments", dependencies=[admin_only])
async def create_department(body: DepartmentIn, db: AsyncSession = Depends(get_db)):
    if not body.name or not body.code:
        raise HTTPException(status_code=422, detail="name and code are required")
    if (await db.execute(select(Department).where((Department.name == body.name) | (Department.code == body.code)))).scalars().first():
        raise HTTPException(status_code=409, detail="Department exists")
    d = Department(**body.model_dump(exclude_none=True))
    db.add(d)
    await db.commit()
    return {"id": d.id}


@router.patch("/departments/{did}", dependencies=[admin_only])
async def update_department(did: str, body: DepartmentIn, db: AsyncSession = Depends(get_db)):
    d = (await db.execute(select(Department).where(Department.id == did))).scalars().first()
    if not d:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True, exclude={"code"}).items():
        setattr(d, k, v)
    await db.commit()
    return {"ok": True}


class RuleIn(RoutingRuleUpdate):
    category: Optional[str] = None


@router.post("/routing-rules", dependencies=[admin_only])
async def create_routing_rule(body: RuleIn, db: AsyncSession = Depends(get_db)):
    if not body.category or not body.department_id:
        raise HTTPException(status_code=422, detail="category and department_id are required")
    if not (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == body.category))).scalars().first():
        raise HTTPException(status_code=422, detail="Unknown category")
    if (await db.execute(select(RoutingRule).where(RoutingRule.category == body.category))).scalars().first():
        raise HTTPException(status_code=409, detail="Rule for this category exists; edit it instead")
    r = RoutingRule(category=body.category, department_id=body.department_id, default_priority=body.default_priority or "MEDIUM",
                    default_sla_hours=body.default_sla_hours or 48, auto_assign=True if body.auto_assign is None else body.auto_assign)
    db.add(r)
    await db.commit()
    return {"id": r.id}


@router.patch("/routing-rules/{id}", response_model=RoutingRuleOut, dependencies=[admin_only])
async def update_routing_rule(id: str, update_data: RoutingRuleUpdate, db: AsyncSession = Depends(get_db)):
    rule = (await db.execute(select(RoutingRule).where(RoutingRule.id == id))).scalars().first()
    if not rule:
        raise HTTPException(status_code=404, detail="Routing rule not found")
    for k, v in update_data.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    await db.commit()
    dep = (await db.execute(select(Department).where(Department.id == rule.department_id))).scalars().first()
    return RoutingRuleOut(id=rule.id, category=rule.category, department_id=rule.department_id, department_name=dep.name if dep else None,
                          default_priority=rule.default_priority, default_sla_hours=rule.default_sla_hours, auto_assign=rule.auto_assign, is_active=rule.is_active)


# ------------------------------------------------------------------ Employees
class EmployeeIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., pattern=r"^[6-9]\d{9}$")
    initial_password: str
    department_id: str
    village_id: Optional[str] = None
    designation: str = Field(..., max_length=100)
    employee_code: str = Field(..., max_length=30)
    role: str = "EMPLOYEE"


@router.post("/employees", dependencies=[admin_only])
async def create_employee(body: EmployeeIn, db: AsyncSession = Depends(get_db)):
    if body.role not in ("EMPLOYEE", "SUPERVISOR"):
        raise HTTPException(status_code=422, detail="role must be EMPLOYEE or SUPERVISOR")
    problem = validate_password_strength(body.initial_password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if (await db.execute(select(User).where((User.username == body.username) | (User.phone == body.phone)))).scalars().first():
        raise HTTPException(status_code=409, detail="Username or mobile already in use")
    if not (await db.execute(select(Department).where(Department.id == body.department_id))).scalars().first():
        raise HTTPException(status_code=422, detail="Department not found")
    u = User(username=body.username, full_name=body.full_name, phone=body.phone, role=body.role,
             hashed_password=hash_password(body.initial_password), must_change_password=True)
    db.add(u)
    await db.flush()
    e = Employee(user_id=u.id, department_id=body.department_id, village_id=body.village_id, designation=body.designation, employee_code=body.employee_code)
    db.add(e)
    await db.commit()
    return {"id": e.id, "user_id": u.id}


class EmployeePatch(BaseModel):
    is_available: Optional[bool] = None
    department_id: Optional[str] = None
    village_id: Optional[str] = None
    designation: Optional[str] = None


@router.patch("/employees/{eid}", dependencies=[admin_only])
async def update_employee(eid: str, body: EmployeePatch, db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Employee).where(Employee.id == eid))).scalars().first()
    if not e:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(e, k, v)
    await db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ operations
@router.post("/sla/run", dependencies=[admin_only])
async def trigger_sla(db: AsyncSession = Depends(get_db)):
    return await run_sla_cycle(db)


@router.post("/audio/purge-expired", dependencies=[admin_only])
async def purge_audio(db: AsyncSession = Depends(get_db)):
    return {"deleted": await audio_service.purge_expired(db)}


# ------------------------------------------------------------------ blocked words (abusive-language filter)
class BlockedWordIn(BaseModel):
    word: str = Field(..., min_length=2, max_length=60)
    language: str = Field("any", pattern=r"^(kn|hi|en|any)$")


@router.get("/blocked-words")
async def list_blocked_words(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(BlockedWord).order_by(BlockedWord.language, BlockedWord.word))).scalars().all()
    return [{"id": w.id, "word": w.word, "language": w.language, "is_active": w.is_active} for w in rows]


@router.post("/blocked-words", dependencies=[admin_only])
async def add_blocked_word(body: BlockedWordIn, db: AsyncSession = Depends(get_db)):
    word = body.word.strip()
    if (await db.execute(select(BlockedWord).where(func.lower(BlockedWord.word) == word.lower()))).scalars().first():
        raise HTTPException(status_code=409, detail="Word already in the list")
    w = BlockedWord(word=word, language=body.language)
    db.add(w)
    await db.commit()
    return {"id": w.id}


@router.delete("/blocked-words/{wid}", status_code=204, dependencies=[admin_only])
async def delete_blocked_word(wid: str, db: AsyncSession = Depends(get_db)):
    w = (await db.execute(select(BlockedWord).where(BlockedWord.id == wid))).scalars().first()
    if not w:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(w)
    await db.commit()


# ====================================================================== S-09 additions
# ------------------------------------------------------------------ photo delete (KI-06): the homepage falls back to its default icon
async def _remove_gp_image(gp_id: str, kind: str, db: AsyncSession):
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.id == gp_id))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="Not found")
    attr = "logo_file" if kind == "logo" else "leader_photo_file"
    name = getattr(gp, attr)
    setattr(gp, attr, None)
    await db.commit()
    root = os.path.abspath(os.path.join(settings.LOCAL_STORAGE_DIR, "panchayat"))
    if name and os.path.exists(os.path.join(root, name)):
        os.remove(os.path.join(root, name))
    return {"ok": True}


@router.delete("/panchayats/{gp_id}/leader-photo", dependencies=[admin_only])
async def delete_leader_photo(gp_id: str, db: AsyncSession = Depends(get_db)):
    """Removes the photograph. `has_leader_photo` becomes false, so the citizen page shows its default icon."""
    return await _remove_gp_image(gp_id, "leader", db)


@router.delete("/panchayats/{gp_id}/logo", dependencies=[admin_only])
async def delete_logo(gp_id: str, db: AsyncSession = Depends(get_db)):
    return await _remove_gp_image(gp_id, "logo", db)


# ------------------------------------------------------------------ clickable analytics cards (ADM-02)
CARDS = {
    "total": "All complaints", "pending": "Pending", "in_progress": "In progress", "resolved": "Resolved", "closed": "Closed",
    "overdue": "Overdue (SLA)", "review": "Needs manual review", "escalated": "Escalated",
}


def _card_filter(key: str) -> dict:
    """The exact complaint filter behind a dashboard card, so the list always matches the number on the card."""
    if key == "total":
        return {}
    if key == "pending":
        return {"statuses": PENDING}
    if key == "in_progress":
        return {"status": "IN_PROGRESS"}
    if key == "resolved":
        return {"status": "RESOLVED"}
    if key == "closed":
        return {"status": "CLOSED"}
    if key == "overdue":
        return {"is_overdue": True}
    if key == "review":
        return {"needs_review": True}
    if key == "escalated":
        return {"escalated": True}
    if ":" in key:
        kind, _, val = key.partition(":")
        mapping = {"category": "category", "village": "village_id", "department": "department_id", "employee": "employee_id"}
        if kind in mapping and val:
            return {mapping[kind]: val}
    raise HTTPException(status_code=404, detail="Unknown card")


async def _card_rows(db: AsyncSession, key: str):
    f = _card_filter(key)
    rows = await complaint_service.list_complaints(db, limit=100000, **f)
    if key == "review":   # the card counts only unfinished complaints
        rows = [c for c in rows if c.status not in ("RESOLVED", "CLOSED")]
    return rows


@router.get("/analytics/cards")
async def analytics_cards(db: AsyncSession = Depends(get_db)):
    """Every card with its count and the key to open it: GET /admin/analytics/cards/{key}.
    Dynamic keys also work: category:<CODE>, village:<id>, department:<id>, employee:<id>."""
    out = []
    for key, label in CARDS.items():
        out.append({"key": key, "label": label, "count": len(await _card_rows(db, key))})
    return out


@router.get("/analytics/cards/{key:path}")
async def analytics_card_list(key: str, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), db: AsyncSession = Depends(get_db)):
    rows = await _card_rows(db, key)
    return {"key": key, "total": len(rows), "items": [await to_out(db, c, include_audio=False) for c in rows[offset:offset + limit]]}


# ------------------------------------------------------------------ department reports (ADM-05)
@router.get("/reports/departments")
async def department_reports(db: AsyncSession = Depends(get_db)):
    deps = (await db.execute(select(Department).where(Department.is_active == True))).scalars().all()
    complaints = (await db.execute(select(Complaint))).scalars().all()
    emps = (await db.execute(select(Employee))).scalars().all()

    def aware(d):
        return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)

    out = []
    for d in deps:
        dc = [c for c in complaints if c.assigned_department_id == d.id]
        done = [c for c in dc if c.status in ("RESOLVED", "CLOSED")]
        hours = [(aware(c.resolved_at) - aware(c.created_at)).total_seconds() / 3600 for c in done if c.resolved_at and c.created_at]
        on_time = [c for c in done if c.resolved_at and c.sla_deadline and aware(c.resolved_at) <= aware(c.sla_deadline)]
        with_deadline = [c for c in done if c.resolved_at and c.sla_deadline]
        by_status, by_cat = {}, {}
        for c in dc:
            by_status[c.status] = by_status.get(c.status, 0) + 1
            by_cat[c.category] = by_cat.get(c.category, 0) + 1
        out.append({
            "department_id": d.id, "department_name": d.name, "employees": sum(1 for e in emps if e.department_id == d.id),
            "total": len(dc), "open": len(dc) - len(done), "resolved_or_closed": len(done),
            "overdue_now": sum(1 for c in dc if sla_service.is_breached(c.sla_deadline, c.status)),
            "average_resolution_hours": round(sum(hours) / len(hours), 1) if hours else None,
            "sla_compliance_percent": round(100 * len(on_time) / len(with_deadline), 1) if with_deadline else None,
            "by_status": by_status, "by_category": by_cat,
        })
    return sorted(out, key=lambda r: r["department_name"])


# ------------------------------------------------------------------ employee form helpers (ADM-04)
@router.get("/employee-form-options")
async def employee_form_options(db: AsyncSession = Depends(get_db)):
    """Everything the 'add employee' form needs in one call."""
    deps = (await db.execute(select(Department).where(Department.is_active == True).order_by(Department.name))).scalars().all()
    vils = (await db.execute(select(Village).where(Village.is_active == True).order_by(Village.name))).scalars().all()
    return {"roles": ["EMPLOYEE", "SUPERVISOR"],
            "departments": [{"id": d.id, "name": d.name, "name_kn": d.name_kn, "name_hi": d.name_hi} for d in deps],
            "villages": [{"id": v.id, "name": v.name, "name_kn": v.name_kn, "name_hi": v.name_hi} for v in vils],
            "password_rules": f"At least {settings.MIN_PASSWORD_LENGTH} characters with upper case, lower case and a digit"}


class ActiveBody(BaseModel):
    is_active: bool


@router.post("/users/{user_id}/active", dependencies=[admin_only])
async def set_user_active(user_id: str, body: ActiveBody, actor: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    """Enable or disable an official's login. Disabling signs them out everywhere immediately."""
    u = (await db.execute(select(User).where(User.id == user_id))).scalars().first()
    if not u or u.role == "CITIZEN":
        raise HTTPException(status_code=404, detail="Not found")
    if u.id == actor["user_id"]:
        raise HTTPException(status_code=409, detail="You cannot disable your own account")
    u.is_active = body.is_active
    if not body.is_active:
        u.token_version = (u.token_version or 0) + 1
    await db.commit()
    return {"ok": True, "is_active": u.is_active}


class ResetPasswordBody(BaseModel):
    new_password: str


@router.post("/users/{user_id}/reset-password", dependencies=[admin_only])
async def reset_password(user_id: str, body: ResetPasswordBody, db: AsyncSession = Depends(get_db)):
    """The administrator sets a temporary password; the official must change it at the next sign-in."""
    problem = validate_password_strength(body.new_password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    u = (await db.execute(select(User).where(User.id == user_id))).scalars().first()
    if not u or u.role == "CITIZEN":
        raise HTTPException(status_code=404, detail="Not found")
    u.hashed_password, u.must_change_password = hash_password(body.new_password), True
    u.token_version, u.failed_attempts, u.locked_until = (u.token_version or 0) + 1, 0, None
    await db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ S-11 taluk officers
class TalukOfficerIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., pattern=r"^[6-9]\d{9}$")
    initial_password: str
    taluk: str = Field(..., min_length=2, max_length=100)


@router.post("/taluk-officers", dependencies=[admin_only])
async def create_taluk_officer(body: TalukOfficerIn, db: AsyncSession = Depends(get_db)):
    """A read-only login that sees every Panchayat complaint inside one taluk."""
    problem = validate_password_strength(body.initial_password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if (await db.execute(select(User).where((User.username == body.username) | (User.phone == body.phone)))).scalars().first():
        raise HTTPException(status_code=409, detail="Username or mobile already in use")
    u = User(username=body.username, full_name=body.full_name, phone=body.phone, role="TALUK_OFFICER", taluk=body.taluk.strip(),
             hashed_password=hash_password(body.initial_password), must_change_password=True)
    db.add(u)
    await db.commit()
    return {"user_id": u.id}


# ------------------------------------------------------------------ S-08 retention of optional citizen photos
@router.post("/photos/purge-expired", dependencies=[admin_only])
async def purge_citizen_photos(db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = (await db.execute(select(Attachment).where(Attachment.attachment_type == "CITIZEN_PHOTO", Attachment.retention_until.isnot(None)))).scalars().all()
    from app.api.v1.endpoints.attachments import _evidence_dir
    n = 0
    for a in rows:
        until = a.retention_until if a.retention_until.tzinfo else a.retention_until.replace(tzinfo=timezone.utc)
        if until <= now:
            path = os.path.join(_evidence_dir(), os.path.basename(a.file_url))
            if os.path.exists(path):
                os.remove(path)
            await db.delete(a)
            n += 1
    await db.commit()
    return {"deleted": n}


# ------------------------------------------------------------------ S-12 diagnostics (what was missing during the audio failure)
@router.get("/diagnostics", dependencies=[admin_only])
async def diagnostics(db: AsyncSession = Depends(get_db)):
    """Why speech may not be working, in plain words. Never returns a key, only whether one is set."""
    from datetime import timedelta
    from sqlalchemy import func as f
    key_set = bool(settings.SARVAM_API_KEY)
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    counts = dict((await db.execute(select(AudioRecording.transcription_status, f.count()).where(AudioRecording.created_at >= since)
                                    .group_by(AudioRecording.transcription_status))).all())
    errors = (await db.execute(select(AudioRecording.transcript_error, f.count()).where(
        AudioRecording.transcript_error.isnot(None), AudioRecording.created_at >= since).group_by(AudioRecording.transcript_error)
        .order_by(f.count().desc()).limit(5))).all()
    hints = []
    if settings.STT_PROVIDER == "sarvam" and not key_set:
        hints.append("STT_PROVIDER is sarvam but SARVAM_API_KEY is empty in apps/api/.env. Add it and restart the backend.")
    if settings.STT_PROVIDER == "none":
        hints.append("STT_PROVIDER is none: no speech recognition. Set STT_PROVIDER=sarvam in apps/api/.env.")
    if settings.TTS_PROVIDER == "sarvam" and not key_set:
        hints.append("TTS_PROVIDER is sarvam but there is no key: the assistant will not speak.")
    if not shutil.which("ffmpeg"):
        hints.append("ffmpeg is not installed: long or unusual recordings cannot be converted for Sarvam. Install it (brew install ffmpeg).")
    text = " ".join(e for e, _ in errors if e)
    if "HTTP 429" in text:
        hints.append("Sarvam answered HTTP 429: the free request limit is used up. Wait for the reset or add credit.")
    if "HTTP 401" in text or "HTTP 403" in text:
        hints.append("Sarvam rejected the key (HTTP 401/403): create a new key and run the key command again.")
    if "HTTP 400" in text or "HTTP 422" in text:
        hints.append("Sarvam rejected the audio itself (HTTP 400/422): run scripts/diagnose_audio.py --last 2 and read its message.")
    if "SARVAM_API_KEY missing" in text:
        hints.append("Recent recordings failed because the key was missing. Add SARVAM_API_KEY and restart.")
    from app.providers.messaging import get_messaging
    msg_ok = get_messaging().available
    if settings.SMS_PROVIDER != "none" and not msg_ok:
        hints.append(f"SMS_PROVIDER is {settings.SMS_PROVIDER} but its credentials are missing in apps/api/.env: citizens get no messages.")
    return {"messaging_provider": settings.SMS_PROVIDER, "messaging_ready": msg_ok, "notify_channels": settings.notify_channels,
            "redis_rate_limit": bool(settings.REDIS_URL), "cookie_login": settings.AUTH_COOKIE_ENABLED,
            "stt_provider": settings.STT_PROVIDER, "tts_provider": settings.TTS_PROVIDER, "llm_provider": settings.LLM_PROVIDER,
            "sarvam_key_set": key_set, "ffmpeg_installed": bool(shutil.which("ffmpeg")),
            "sarvam_stt_model": settings.SARVAM_STT_MODEL, "sarvam_llm_model": settings.SARVAM_LLM_MODEL,
            "last_24h_transcriptions": counts, "last_24h_errors": [{"error": e, "count": n} for e, n in errors], "hints": hints}


# ------------------------------------------------------------------ KI-12 messages sent to citizens
@router.get("/notifications", dependencies=[admin_only])
async def citizen_messages(status: Optional[str] = Query(None), limit: int = Query(50, le=200), db: AsyncSession = Depends(get_db)):
    """Recent SMS/WhatsApp records: SENT, FAILED or NOT_SENT_NO_PROVIDER. Numbers are masked."""
    q = select(Notification).order_by(Notification.sent_at.desc()).limit(limit)
    if status:
        q = q.where(Notification.status == status)
    mask = lambda p: (p[:2] + "******" + p[-2:]) if p and len(p) >= 6 else "***"
    return [{"id": n.id, "channel": n.channel, "to": mask(n.recipient_phone), "template_code": n.template_code,
             "status": n.status, "at": n.sent_at.isoformat() if n.sent_at else None} for n in (await db.execute(q)).scalars().all()]


@router.post("/notifications/retry-failed", dependencies=[admin_only])
async def retry_failed_messages(db: AsyncSession = Depends(get_db)):
    from app.services.notification_service import notification_service
    return await notification_service.retry_failed(db)


# ====================================================================== S-13 talking-assistant voice (admin chooses, with preview)
_PREVIEW_CACHE: dict = {}   # (voice, language) -> audio. Saves Sarvam quota: the same preview is not paid for twice


async def _active_gp(db: AsyncSession) -> GramPanchayat:
    gp = (await db.execute(select(GramPanchayat).where(GramPanchayat.is_active == True).order_by(GramPanchayat.created_at))).scalars().first()
    if not gp:
        raise HTTPException(status_code=404, detail="No Panchayat configured")
    return gp


@router.get("/voices", dependencies=[admin_only])
async def list_voices(db: AsyncSession = Depends(get_db)):
    """The voices the admin can choose from, and which one is active now."""
    gp = await _active_gp(db)
    return {"current": gp.tts_voice or settings.SARVAM_TTS_SPEAKER, "default": settings.SARVAM_TTS_SPEAKER, "voices": voice_catalogue(),
            "tts_provider": settings.TTS_PROVIDER, "server_voice_active": settings.TTS_PROVIDER == "sarvam" and bool(settings.SARVAM_API_KEY),
            "note": None if settings.TTS_PROVIDER == "sarvam" else "TTS_PROVIDER is not sarvam: citizens hear their phone's own voice, so this choice has no effect until it is set to sarvam."}


@router.get("/voices/preview", dependencies=[admin_only])
async def preview_voice(voice: str = Query(..., max_length=40), lang: str = Query("en", pattern=r"^(kn|hi|en)$"), db: AsyncSession = Depends(get_db)):
    """Plays the greeting in the chosen voice and language: {audio_base64, mime_type}. The real Sarvam reason is returned when it fails."""
    if voice not in {v["id"] for v in voice_catalogue()}:
        raise HTTPException(status_code=422, detail="Unknown voice")
    key = (voice, lang, settings.SARVAM_TTS_MODEL)
    if key not in _PREVIEW_CACHE:
        try:
            res = await synthesize_speech(msg("greeting_voice", lang), lang, voice, strict=True)
        except RuntimeError as e:
            raise HTTPException(status_code=503 if "not sarvam" in str(e) else 502, detail=f"Preview failed: {e}")
        _PREVIEW_CACHE[key] = res
    return {**_PREVIEW_CACHE[key], "voice": voice, "language": lang, "text": msg("greeting_voice", lang)}


class VoiceIn(BaseModel):
    voice: str = Field(..., max_length=40)


@router.put("/voice", dependencies=[admin_only])
async def set_voice(body: VoiceIn, db: AsyncSession = Depends(get_db)):
    """Choose the voice the assistant speaks with for every citizen (takes effect on the next sentence)."""
    if body.voice not in {v["id"] for v in voice_catalogue()}:
        raise HTTPException(status_code=422, detail="Unknown voice")
    gp = await _active_gp(db)
    gp.tts_voice = body.voice
    await db.commit()
    return {"ok": True, "current": gp.tts_voice}
