from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import RoleChecker
from app.models.entities import InAppNotification
from app.schemas.schemas import ComplaintOut, StatusUpdateRequest
from app.services.audit_service import audit_service
from app.services.complaint_service import complaint_service, assert_can_access, employee_for_user, to_out

router = APIRouter(prefix="/employee", tags=["Employee Portal"])
OFFICIALS = ["EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]


class WorkNoteIn(BaseModel):
    notes: str = Field(..., min_length=2, max_length=2000)


@router.get("/tickets", response_model=List[ComplaintOut])
async def get_employee_tickets(status: Optional[str] = Query(None), user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    if user["role"] == "EMPLOYEE":
        emp = await employee_for_user(db, user["user_id"])
        rows = await complaint_service.list_complaints(db, employee_id=emp.id, status=status) if emp else []
    else:
        rows = await complaint_service.list_complaints(db, status=status)
    return [await to_out(db, c) for c in rows]


@router.post("/tickets/{id}/status", response_model=ComplaintOut)
async def update_ticket_status(id: str, data: StatusUpdateRequest, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    return await to_out(db, await complaint_service.update_status(db, complaint_id=id, actor=user, data=data))


@router.post("/tickets/{id}/work-note", response_model=ComplaintOut)
async def add_work_note(id: str, data: WorkNoteIn, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    c = await complaint_service.get_complaint_by_id(db, id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    await assert_can_access(db, c, user)
    await audit_service.log_event(db, c.id, user["role"], user.get("full_name", "Official"), "WORK_NOTE_ADDED", actor_id=user["user_id"],
                                  old_status=c.status, new_status=c.status, notes=data.notes)
    await db.commit()
    return await to_out(db, await complaint_service.get_complaint_by_id(db, id))


@router.get("/notifications")
async def my_notifications(user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(InAppNotification).where(or_(InAppNotification.user_id == user["user_id"], InAppNotification.role == user["role"]))
                             .order_by(InAppNotification.created_at.desc()).limit(50))).scalars().all()
    return [{"id": n.id, "title": n.title, "message": n.message, "complaint_id": n.complaint_id, "kind": n.kind,
             "is_read": n.is_read, "created_at": n.created_at} for n in rows]


@router.post("/notifications/{nid}/read", status_code=204)
async def mark_read(nid: str, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    n = (await db.execute(select(InAppNotification).where(InAppNotification.id == nid))).scalars().first()
    if n and (n.user_id == user["user_id"] or n.role == user["role"]):
        n.is_read = True
        await db.commit()
