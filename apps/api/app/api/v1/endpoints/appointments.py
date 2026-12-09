"""S-10: officials' view of appointments. Employees see their own; supervisors/administrators see all and run the admin desk.

Flow: citizen REQUESTED -> officer CONFIRMED -> COMPLETED (or CANCELLED).
An employee who cannot meet the citizen forwards it WITH A REASON to the administrator's desk (FORWARDED);
the administrator then assigns it to an officer (back to CONFIRMED) or handles it.
"""
from datetime import date as date_type
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import RoleChecker
from app.models.entities import Appointment, Employee
from app.services.appointment_service import appointment_out, OPEN
from app.services.complaint_service import employee_for_user
from app.services.notification_service import notification_service

router = APIRouter(prefix="/appointments", tags=["Appointments (officials)"])
OFFICIALS = ["EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
ADMINS = ["SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]


async def _get(db: AsyncSession, aid: str) -> Appointment:
    a = (await db.execute(select(Appointment).where(Appointment.id == aid))).scalars().first()
    if not a:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return a


async def _check_own(db: AsyncSession, a: Appointment, user: dict):
    """An employee may only act on appointments addressed to them; supervisors/administrators on any."""
    if user["role"] in ADMINS:
        return
    emp = await employee_for_user(db, user["user_id"])
    if not emp or a.employee_id != emp.id:
        raise HTTPException(status_code=403, detail="This appointment is not addressed to you")


@router.get("")
async def list_appointments(on_date: Optional[date_type] = Query(None, alias="date"), status: Optional[str] = Query(None),
                            user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    q = select(Appointment).order_by(Appointment.appointment_date, Appointment.serial_number)
    if user["role"] == "EMPLOYEE":
        emp = await employee_for_user(db, user["user_id"])
        if not emp:
            return []
        q = q.where(Appointment.employee_id == emp.id)
    if on_date:
        q = q.where(Appointment.appointment_date == on_date)
    if status:
        q = q.where(Appointment.status == status)
    return [appointment_out(a) for a in (await db.execute(q.limit(200))).scalars().all()]


@router.get("/admin-desk")
async def admin_desk(user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    """Forwarded by an employee (with reason), or requested for a complaint nobody is assigned to yet."""
    q = select(Appointment).where(or_(Appointment.status == "FORWARDED", (Appointment.status == "REQUESTED") & (Appointment.employee_id.is_(None)))) \
        .order_by(Appointment.appointment_date, Appointment.serial_number)
    return [appointment_out(a) for a in (await db.execute(q.limit(200))).scalars().all()]


async def _set(db: AsyncSession, a: Appointment, new: str, allowed_from: tuple, note: Optional[str] = None):
    if a.status not in allowed_from:
        raise HTTPException(status_code=409, detail=f"Cannot change an appointment that is {a.status}")
    a.status = new
    if note:
        a.admin_note = note[:500]
    await db.commit()


@router.post("/{aid}/confirm")
async def confirm(aid: str, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    a = await _get(db, aid)
    await _check_own(db, a, user)
    await _set(db, a, "CONFIRMED", ("REQUESTED",))
    await notification_service.send_sms_alert(db, a.citizen_phone, f"GramSetu: your appointment on {a.appointment_date.isoformat()} (serial {a.serial_number}) is confirmed.", "APPOINTMENT")
    return appointment_out(a)


@router.post("/{aid}/complete")
async def complete(aid: str, user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    a = await _get(db, aid)
    await _check_own(db, a, user)
    await _set(db, a, "COMPLETED", ("CONFIRMED",))
    return appointment_out(a)


class NoteBody(BaseModel):
    note: Optional[str] = Field(None, max_length=500)


@router.post("/{aid}/cancel")
async def cancel(aid: str, body: NoteBody = NoteBody(), user: dict = Depends(RoleChecker(OFFICIALS)), db: AsyncSession = Depends(get_db)):
    a = await _get(db, aid)
    await _check_own(db, a, user)
    await _set(db, a, "CANCELLED", OPEN, body.note)
    return appointment_out(a)


class ForwardBody(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)   # the administrator must know why


@router.post("/{aid}/forward")
async def forward_to_admin(aid: str, body: ForwardBody, user: dict = Depends(RoleChecker(["EMPLOYEE"])), db: AsyncSession = Depends(get_db)):
    """EMP-04: an employee who cannot take the appointment sends it to the administrator's desk with a reason."""
    from datetime import datetime, timezone
    a = await _get(db, aid)
    await _check_own(db, a, user)
    if a.status not in ("REQUESTED", "CONFIRMED"):
        raise HTTPException(status_code=409, detail=f"Cannot forward an appointment that is {a.status}")
    a.status, a.forwarded_reason, a.forwarded_by_id, a.forwarded_at = "FORWARDED", body.reason.strip(), user["user_id"], datetime.now(timezone.utc)
    await db.commit()
    await notification_service.notify_role(db, "PANCHAYAT_ADMIN", "Appointment forwarded", f"Serial {a.serial_number} on {a.appointment_date}: {a.forwarded_reason}", a.complaint_id, "APPOINTMENT")
    await db.commit()
    return appointment_out(a)


class AssignBody(BaseModel):
    employee_id: str
    note: Optional[str] = Field(None, max_length=500)


@router.post("/{aid}/assign")
async def assign(aid: str, body: AssignBody, user: dict = Depends(RoleChecker(ADMINS)), db: AsyncSession = Depends(get_db)):
    """ADM-09: the administrator gives a forwarded (or unassigned) appointment to an officer."""
    a = await _get(db, aid)
    if not (await db.execute(select(Employee).where(Employee.id == body.employee_id))).scalars().first():
        raise HTTPException(status_code=422, detail="Employee not found")
    if a.status not in ("REQUESTED", "FORWARDED"):
        raise HTTPException(status_code=409, detail=f"Cannot assign an appointment that is {a.status}")
    a.employee_id, a.status, a.admin_note = body.employee_id, "CONFIRMED", (body.note or None)
    await db.commit()
    await notification_service.send_sms_alert(db, a.citizen_phone, f"GramSetu: your appointment on {a.appointment_date.isoformat()} (serial {a.serial_number}) is confirmed.", "APPOINTMENT")
    return appointment_out(a)
