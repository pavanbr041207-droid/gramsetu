import os
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.security import RoleChecker, hash_password, validate_password_strength
from app.models.entities import (Department, Employee, Village, Ward, RoutingRule, User, GramPanchayat, ComplaintCategory, Complaint)
from app.schemas.schemas import (AdminAnalyticsOut, DepartmentOut, EmployeeOut, VillageOut, RoutingRuleOut, RoutingRuleUpdate)
from app.services.analytics_service import analytics_service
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


@router.get("/departments", response_model=List[DepartmentOut])
async def list_departments(db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Department))).scalars().all()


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
