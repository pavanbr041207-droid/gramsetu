from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user_payload, RoleChecker
from app.models.entities import ComplaintDuplicateLink, Complaint, AssignmentHistory, SLAEscalation
from app.schemas.schemas import ComplaintCreate, ComplaintOut, StatusUpdateRequest, AssignRequest
from app.services.audit_service import audit_service
from app.services.complaint_service import complaint_service, assert_can_access, assert_can_view, employee_for_user, to_out, TALUK_ROLE
from app.services.translation_service import translate_complaint
from app.services.routing_service import OPEN_STATUSES
from app.services.review_service import review_complaint, ReviewRequest
from datetime import datetime, timezone

router = APIRouter(prefix="/complaints", tags=["Complaints (officials only)"])
OFFICIALS = ["EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
SENIOR = ["SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
VIEWERS = OFFICIALS + [TALUK_ROLE]   # S-11: a taluk officer can read (never change) complaints inside their taluk


@router.post("", response_model=ComplaintOut)
async def create_on_behalf(data: ComplaintCreate, user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    """Office staff recording a complaint for a walk-in/phone citizen. Citizens file through the conversation flow."""
    data.channel = "MANUAL_WEB"
    c = await complaint_service.create_complaint(db, data, confirmed_by_citizen=False)
    return await to_out(db, c)


@router.get("", response_model=List[ComplaintOut])
async def list_complaints(
    status: Optional[str] = Query(None), category: Optional[str] = Query(None), village_id: Optional[str] = Query(None),
    department_id: Optional[str] = Query(None), employee_id: Optional[str] = Query(None), is_overdue: Optional[bool] = Query(None),
    needs_review: Optional[bool] = Query(None), limit: int = Query(50, le=100), offset: int = Query(0, ge=0),
    escalated: Optional[bool] = Query(None), search: Optional[str] = Query(None, max_length=60), priority: Optional[str] = Query(None),
    user: dict = Depends(RoleChecker(VIEWERS)), db: AsyncSession = Depends(get_db),
):
    taluk = None
    if user["role"] == "EMPLOYEE":   # employees only ever see complaints assigned to them
        emp = await employee_for_user(db, user["user_id"])
        if not emp:
            return []
        employee_id = emp.id
    elif user["role"] == TALUK_ROLE:   # S-11: always limited to the officer's own taluk, whatever the query says
        taluk = user.get("taluk")
        if not taluk:
            return []
    rows = await complaint_service.list_complaints(db, status=status, category=category, village_id=village_id,
                                                   department_id=department_id, employee_id=employee_id, is_overdue=is_overdue,
                                                   needs_review=needs_review, limit=limit, offset=offset,
                                                   taluk=taluk, escalated=escalated, search=search, priority=priority)
    return [await to_out(db, c, include_audio=False) for c in rows]


@router.get("/duplicates")
async def list_duplicates(status: str = Query("SUGGESTED"), user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    links = (await db.execute(select(ComplaintDuplicateLink).where(ComplaintDuplicateLink.status == status).order_by(ComplaintDuplicateLink.score.desc()).limit(100))).scalars().all()
    out = []
    for l in links:
        a = await complaint_service.get_complaint_by_id(db, l.complaint_id)
        b = await complaint_service.get_complaint_by_id(db, l.candidate_id)
        out.append({"id": l.id, "score": l.score, "status": l.status,
                    "a": {"id": a.id, "ticket_id": a.ticket_id, "description": a.clean_description, "landmark": a.landmark, "village": a.village.name if a.village else None},
                    "b": {"id": b.id, "ticket_id": b.ticket_id, "description": b.clean_description, "landmark": b.landmark, "village": b.village.name if b.village else None}})
    return out


async def _review_dup(db, link_id: str, user: dict, new_status: str):
    link = (await db.execute(select(ComplaintDuplicateLink).where(ComplaintDuplicateLink.id == link_id))).scalars().first()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")
    link.status, link.reviewed_by_id, link.reviewed_at = new_status, user["user_id"], datetime.now(timezone.utc)
    if new_status == "LINKED":   # linking only records the relationship; each complaint, recording and tracking number stays separate
        for cid, other in ((link.complaint_id, link.candidate_id), (link.candidate_id, link.complaint_id)):
            o = await complaint_service.get_complaint_by_id(db, other)
            await audit_service.log_event(db, cid, user["role"], user["full_name"], "LINKED_DUPLICATE", actor_id=user["user_id"],
                                          notes=f"Linked as related to {o.ticket_id}")
    await db.commit()
    return {"ok": True, "status": new_status}


@router.post("/duplicates/{link_id}/link")
async def link_duplicate(link_id: str, user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    return await _review_dup(db, link_id, user, "LINKED")


@router.post("/duplicates/{link_id}/dismiss")
async def dismiss_duplicate(link_id: str, user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    return await _review_dup(db, link_id, user, "DISMISSED")


@router.get("/{id}", response_model=ComplaintOut)
async def get_complaint(id: str, user: dict = Depends(RoleChecker(VIEWERS)), db: AsyncSession = Depends(get_db)):
    c = await complaint_service.get_complaint_by_id(db, id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    await assert_can_view(db, c, user)
    return await to_out(db, c)


@router.get("/{id}/translation")
async def complaint_translation(id: str, lang: str = Query(..., pattern=r"^(kn|hi|en)$"),
                                user: dict = Depends(RoleChecker(VIEWERS)), db: AsyncSession = Depends(get_db)):
    """S-06: the complaint (and the citizen's transcript) in Kannada, Hindi or English for the official.
    Cached; the original text is always returned beside the translation and never replaced."""
    c = await complaint_service.get_complaint_by_id(db, id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    await assert_can_view(db, c, user)
    return await translate_complaint(db, c, lang)


@router.patch("/{id}/status", response_model=ComplaintOut)
async def update_complaint_status(id: str, data: StatusUpdateRequest, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    return await to_out(db, await complaint_service.update_status(db, complaint_id=id, actor=user, data=data))


@router.post("/{id}/assign", response_model=ComplaintOut)
async def assign_complaint(id: str, data: AssignRequest, user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    return await to_out(db, await complaint_service.assign_complaint(db, complaint_id=id, actor=user, data=data))


@router.post("/{id}/review", response_model=ComplaintOut)
async def manual_review(id: str, body: ReviewRequest, user: dict = Depends(RoleChecker(SENIOR)), db: AsyncSession = Depends(get_db)):
    return await to_out(db, await review_complaint(db, id, user, body))


@router.get("/{id}/assignment-history")
async def assignment_history(id: str, user: dict = Depends(RoleChecker(VIEWERS)), db: AsyncSession = Depends(get_db)):
    c = await complaint_service.get_complaint_by_id(db, id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    await assert_can_view(db, c, user)
    rows = (await db.execute(select(AssignmentHistory).where(AssignmentHistory.complaint_id == c.id).order_by(AssignmentHistory.created_at))).scalars().all()
    esc = (await db.execute(select(SLAEscalation).where(SLAEscalation.complaint_id == c.id).order_by(SLAEscalation.created_at))).scalars().all()
    return {"assignments": [{"from_employee_id": r.from_employee_id, "to_employee_id": r.to_employee_id, "by": r.actor_name,
                             "reason": r.reason, "at": r.created_at} for r in rows],
            "escalations": [{"level": e.level, "to_role": e.escalated_to_role, "reason": e.reason, "at": e.created_at} for e in esc]}
