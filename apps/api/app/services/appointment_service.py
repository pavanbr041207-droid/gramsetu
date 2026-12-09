"""S-10: appointments. The serial number is unique within each day, even when two citizens book at the same moment:
the database enforces UNIQUE(appointment_date, serial_number) and a clash simply retries with the next number."""
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import Appointment

MAX_DAYS_AHEAD = 30
OPEN = ("REQUESTED", "CONFIRMED", "FORWARDED")


def today() -> date:
    return datetime.now(timezone.utc).date()


async def create_appointment(db: AsyncSession, *, citizen_name: str, citizen_phone: str, purpose: str,
                             complaint_id: Optional[str] = None, employee_id: Optional[str] = None,
                             on_date: Optional[date] = None) -> Appointment:
    on_date = on_date or today()
    if on_date < today() or on_date > today() + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(status_code=422, detail=f"Choose a date from today up to {MAX_DAYS_AHEAD} days ahead")
    if on_date.weekday() == 6:   # Sunday: the office is closed
        raise HTTPException(status_code=422, detail="The office is closed on Sundays. Choose another day")
    for _ in range(6):   # retry only when another booking took the same serial at the same moment
        used = (await db.execute(select(func.count()).select_from(Appointment).where(
            Appointment.appointment_date == on_date, Appointment.status != "CANCELLED"))).scalar() or 0
        if used >= settings.APPOINTMENTS_PER_DAY:
            raise HTTPException(status_code=409, detail="No appointments left on this day. Choose another day")
        nxt = ((await db.execute(select(func.max(Appointment.serial_number)).where(Appointment.appointment_date == on_date))).scalar() or 0) + 1
        a = Appointment(appointment_date=on_date, serial_number=nxt, citizen_name=citizen_name, citizen_phone=citizen_phone,
                        purpose=purpose.strip(), complaint_id=complaint_id, employee_id=employee_id, status="REQUESTED")
        db.add(a)
        try:
            await db.commit()
            return a
        except IntegrityError:
            await db.rollback()
    raise HTTPException(status_code=503, detail="Could not allocate a serial number. Please try again")


def appointment_out(a: Appointment) -> dict:
    return {"id": a.id, "date": a.appointment_date.isoformat(), "serial_number": a.serial_number, "status": a.status,
            "citizen_name": a.citizen_name, "citizen_phone": a.citizen_phone, "purpose": a.purpose,
            "complaint_id": a.complaint_id, "employee_id": a.employee_id, "forwarded_reason": a.forwarded_reason,
            "admin_note": a.admin_note, "created_at": a.created_at.isoformat() if a.created_at else None}


def citizen_view(a: Appointment) -> dict:
    """What the citizen may see: no internal forwarding reason."""
    return {"id": a.id, "date": a.appointment_date.isoformat(), "serial_number": a.serial_number, "status": a.status,
            "purpose": a.purpose, "note": a.admin_note}
