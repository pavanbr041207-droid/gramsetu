"""S-11: Taluk statistics. A TALUK_OFFICER sees (read-only) the complaints of every Panchayat inside their taluk.

Design decision D-13 (recorded in DECISIONS.md): a taluk is NOT a separate table. It is the `taluk` text of a village or
Gram Panchayat; a taluk officer's account carries that text in `users.taluk`. This keeps one database and one code path.
"""
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import RoleChecker
from app.models.entities import Complaint, GramPanchayat, Village, Department
from app.services.complaint_service import complaint_service, taluk_condition, TALUK_ROLE
from app.services.sla_service import sla_service

router = APIRouter(prefix="/taluk", tags=["Taluk (read-only statistics)"])
ALLOWED = [TALUK_ROLE, "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]


def _taluk_of(user: dict, requested: Optional[str]) -> str:
    """A taluk officer is always limited to their own taluk, whatever is requested. Administrators name the taluk."""
    taluk = user.get("taluk") if user["role"] == TALUK_ROLE else requested
    if not taluk or not taluk.strip():
        raise HTTPException(status_code=422, detail="taluk is required" if user["role"] != TALUK_ROLE else "Your account has no taluk set")
    return taluk.strip()


@router.get("/names", dependencies=[Depends(RoleChecker(["PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]))])
async def taluk_names(db: AsyncSession = Depends(get_db)):
    a = (await db.execute(select(Village.taluk).where(Village.taluk.isnot(None)).distinct())).scalars().all()
    b = (await db.execute(select(GramPanchayat.taluk).where(GramPanchayat.taluk.isnot(None)).distinct())).scalars().all()
    return sorted({x.strip() for x in list(a) + list(b) if x and x.strip()})


@router.get("/summary")
async def taluk_summary(taluk: Optional[str] = Query(None, max_length=100), user: dict = Depends(RoleChecker(ALLOWED)), db: AsyncSession = Depends(get_db)):
    t = _taluk_of(user, taluk)
    rows = await complaint_service.list_complaints(db, taluk=t, limit=100000)
    by_status: Dict[str, int] = {}
    by_category: Dict[str, int] = {}
    by_village: Dict[str, int] = {}
    for c in rows:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        by_category[c.category] = by_category.get(c.category, 0) + 1
        if c.village:
            by_village[c.village.name] = by_village.get(c.village.name, 0) + 1
    dept_names = {d.id: d.name for d in (await db.execute(select(Department))).scalars().all()}
    by_dept: Dict[str, Dict[str, int]] = {}   # TAL-03: department-wise total and resolved
    for c in rows:
        if c.assigned_department_id:
            n = dept_names.get(c.assigned_department_id, "Unknown")
            d = by_dept.setdefault(n, {"total": 0, "resolved": 0})
            d["total"] += 1
            d["resolved"] += 1 if c.status in ("RESOLVED", "CLOSED") else 0
    finished = [c for c in rows if c.status in ("RESOLVED", "CLOSED")]
    # PostgreSQL cannot DISTINCT a row that holds a JSON column, so pick the ids first (works on SQLite and PostgreSQL)
    gp_ids = (select(GramPanchayat.id).join(Village, Village.gram_panchayat_id == GramPanchayat.id, isouter=True)
              .where(taluk_condition(t)))
    panchayats = (await db.execute(select(GramPanchayat).where(GramPanchayat.id.in_(gp_ids)))).scalars().all()
    return {
        "taluk": t, "total": len(rows), "open": len(rows) - len(finished), "resolved_or_closed": len(finished),
        "overdue": sum(1 for c in rows if sla_service.is_breached(c.sla_deadline, c.status)),
        "needs_review": sum(1 for c in rows if c.needs_review and c.status not in ("RESOLVED", "CLOSED")),
        "by_status": by_status, "by_category": by_category, "by_village": by_village, "by_department": by_dept,
        "panchayats": [{"id": g.id, "name": g.name, "district": g.district} for g in panchayats],
    }


@router.get("/tree")
async def taluk_tree(taluk: Optional[str] = Query(None, max_length=100), user: dict = Depends(RoleChecker(ALLOWED)), db: AsyncSession = Depends(get_db)):
    """TAL-02: Taluk > Gram Panchayats > villages, each with complaint counts, for the monitoring screen."""
    t = _taluk_of(user, taluk)
    villages = (await db.execute(select(Village).outerjoin(GramPanchayat, Village.gram_panchayat_id == GramPanchayat.id)
                                 .where(taluk_condition(t), Village.is_active == True).order_by(Village.name))).scalars().all()
    rows = await complaint_service.list_complaints(db, taluk=t, limit=100000)
    per = {}
    for c in rows:
        d = per.setdefault(c.village_id, {"total": 0, "open": 0, "overdue": 0})
        d["total"] += 1
        d["open"] += 0 if c.status in ("RESOLVED", "CLOSED") else 1
        d["overdue"] += 1 if sla_service.is_breached(c.sla_deadline, c.status) else 0
    gps = {g.id: g for g in (await db.execute(select(GramPanchayat))).scalars().all()}
    tree: Dict[str, dict] = {}
    for v in villages:
        g = gps.get(v.gram_panchayat_id)
        key = g.id if g else "none"
        node = tree.setdefault(key, {"gram_panchayat_id": g.id if g else None, "name": g.name if g else "Not linked to a Gram Panchayat",
                                     "name_kn": g.name_kn if g else None, "villages": [], "total": 0, "open": 0, "overdue": 0})
        stats = per.get(v.id, {"total": 0, "open": 0, "overdue": 0})
        node["villages"].append({"id": v.id, "name": v.name, **stats})
        for k in ("total", "open", "overdue"):
            node[k] += stats[k]
    return {"taluk": t, "panchayats": list(tree.values())}
