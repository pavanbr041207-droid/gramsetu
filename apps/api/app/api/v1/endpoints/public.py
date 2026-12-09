"""Citizen-facing tracking. Citizens have no login, so access is by ticket number plus the last 4 digits of
their mobile. The anonymous view exposes no personal data and no audio."""
from datetime import date as date_type, datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import rate_limit_track, rate_limit_conversation
from app.core.config import settings
from app.models.entities import Complaint, ComplaintCategory, Appointment, Attachment
from app.api.v1.endpoints.attachments import _store as store_image
from app.services import appointment_service
from app.schemas.schemas import ReopenRequest
from app.services.complaint_service import complaint_service, _eager

router = APIRouter(prefix="/public", tags=["Public tracking (no login)"])


class PublicEvent(BaseModel):
    event_type: str
    new_status: Optional[str] = None
    created_at: str


class PublicComplaint(BaseModel):
    ticket_id: str
    status: str
    category: str
    village_name: Optional[str] = None
    created_at: str
    updated_at: str
    sla_deadline: Optional[str] = None
    overdue: bool = False
    timeline: List[PublicEvent] = []


class CitizenComplaint(PublicComplaint):
    clean_description: str
    landmark: Optional[str] = None
    department_name: Optional[str] = None
    resolution_notes: Optional[str] = None
    can_reopen: bool = False
    feedback_rating: Optional[int] = None
    # S-07: shown only after the citizen proves the ticket with the last 4 digits of their mobile
    officer_name: Optional[str] = None
    officer_designation: Optional[str] = None
    officer_phone: Optional[str] = None


class PhoneProof(BaseModel):
    phone_last4: str = Field(..., min_length=4, max_length=4, pattern=r"^\d{4}$")


class FeedbackBody(PhoneProof):
    rating: int = Field(..., ge=1, le=5)
    text: Optional[str] = Field(None, max_length=1000)


class ReopenBody(PhoneProof):
    reason: str = Field(..., min_length=3, max_length=500)


def _public(c: Complaint) -> dict:
    from app.services.sla_service import sla_service
    return dict(
        ticket_id=c.ticket_id, status=c.status, category=c.category, village_name=c.village.name if c.village else None,
        created_at=c.created_at.isoformat(), updated_at=c.updated_at.isoformat(),
        sla_deadline=c.sla_deadline.isoformat() if c.sla_deadline else None,
        overdue=sla_service.is_breached(c.sla_deadline, c.status),
        timeline=[PublicEvent(event_type=e.event_type, new_status=e.new_status, created_at=e.created_at.isoformat()) for e in c.events])


async def _load(db: AsyncSession, ticket: str) -> Complaint:
    c = (await db.execute(select(Complaint).where(Complaint.ticket_id == ticket.upper()).options(*_eager()))).scalars().first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return c


def _check_phone(c: Complaint, last4: str):
    if not c.citizen_phone or c.citizen_phone[-4:] != last4:
        raise HTTPException(status_code=403, detail="Ticket number and phone digits do not match")


@router.get("/track/{ticket}", response_model=PublicComplaint, dependencies=[Depends(rate_limit_track)])
async def track_public(ticket: str, db: AsyncSession = Depends(get_db)):
    return PublicComplaint(**_public(await _load(db, ticket)))


@router.post("/track/{ticket}/verify", response_model=CitizenComplaint, dependencies=[Depends(rate_limit_track)])
async def track_owner_view(ticket: str, body: PhoneProof, db: AsyncSession = Depends(get_db)):
    c = await _load(db, ticket)
    _check_phone(c, body.phone_last4)
    emp = c.assigned_employee
    return CitizenComplaint(**_public(c), clean_description=c.clean_description, landmark=c.landmark,
                            department_name=c.department.name if c.department else None, resolution_notes=c.resolution_notes,
                            can_reopen=c.status in ("RESOLVED", "CLOSED"), feedback_rating=c.feedback_rating,
                            officer_name=emp.user.full_name if (emp and emp.user) else None,
                            officer_designation=emp.designation if emp else None,
                            officer_phone=emp.user.phone if (emp and emp.user) else None)


@router.post("/track/{ticket}/feedback", dependencies=[Depends(rate_limit_track)])
async def give_feedback(ticket: str, body: FeedbackBody, db: AsyncSession = Depends(get_db)):
    c = await _load(db, ticket)
    _check_phone(c, body.phone_last4)
    await complaint_service.save_feedback(db, c, body.rating, body.text)
    return {"ok": True}


@router.post("/track/{ticket}/reopen", dependencies=[Depends(rate_limit_track)])
async def reopen(ticket: str, body: ReopenBody, db: AsyncSession = Depends(get_db)):
    c = await _load(db, ticket)
    _check_phone(c, body.phone_last4)
    c = await complaint_service.reopen_complaint(db, c, ReopenRequest(reason=body.reason))
    return {"ok": True, "status": c.status}


class RegistryRow(BaseModel):
    ticket_id: str
    category: str
    village_name: Optional[str] = None
    status: str
    created_at: str


@router.get("/registry", response_model=List[RegistryRow], dependencies=[Depends(rate_limit_conversation)])
async def public_registry(village_id: Optional[str] = Query(None), status: Optional[str] = Query(None),
                          limit: int = Query(50, le=100), db: AsyncSession = Depends(get_db)):
    """Transparency list: no names, phones, descriptions or audio."""
    q = select(Complaint).options(*_eager()).order_by(desc(Complaint.created_at)).limit(limit)
    if village_id: q = q.where(Complaint.village_id == village_id)
    if status: q = q.where(Complaint.status == status)
    return [RegistryRow(ticket_id=c.ticket_id, category=c.category, village_name=c.village.name if c.village else None,
                        status=c.status, created_at=c.created_at.isoformat()) for c in (await db.execute(q)).scalars().all()]


# ------------------------------------------------------------------ S-10 appointments (citizen side, ticket + last 4 digits)
class AppointmentBody(PhoneProof):
    purpose: str = Field(..., min_length=3, max_length=500)
    preferred_date: Optional[date_type] = None


@router.post("/track/{ticket}/appointments", dependencies=[Depends(rate_limit_track)])
async def request_appointment(ticket: str, body: AppointmentBody, db: AsyncSession = Depends(get_db)):
    """The citizen asks to meet the officer handling the complaint. The serial number is unique for that day."""
    c = await _load(db, ticket)
    _check_phone(c, body.phone_last4)
    a = await appointment_service.create_appointment(
        db, citizen_name=c.citizen_name, citizen_phone=c.citizen_phone, purpose=body.purpose, complaint_id=c.id,
        employee_id=c.assigned_employee_id, on_date=body.preferred_date)
    return appointment_service.citizen_view(a)


@router.post("/track/{ticket}/appointments/list", dependencies=[Depends(rate_limit_track)])
async def my_appointments(ticket: str, body: PhoneProof, db: AsyncSession = Depends(get_db)):
    c = await _load(db, ticket)
    _check_phone(c, body.phone_last4)
    rows = (await db.execute(select(Appointment).where(Appointment.complaint_id == c.id).order_by(desc(Appointment.appointment_date)))).scalars().all()
    return [appointment_service.citizen_view(a) for a in rows]


# ------------------------------------------------------------------ S-08 optional citizen photo (consent, private, 90-day retention)
@router.post("/track/{ticket}/photo", dependencies=[Depends(rate_limit_track)])
async def add_citizen_photo(ticket: str, phone_last4: str = Form(..., min_length=4, max_length=4, pattern=r"^\d{4}$"),
                            consent: bool = Form(False), file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Optional photo of the problem. Needs the citizen's consent. Stored privately (officials only) and deleted automatically."""
    if not consent:
        raise HTTPException(status_code=400, detail="Consent is required to store a photo")
    c = await _load(db, ticket)
    _check_phone(c, phone_last4)
    have = sum(1 for a in c.attachments if a.attachment_type == "CITIZEN_PHOTO")
    if have >= settings.MAX_CITIZEN_PHOTOS_PER_COMPLAINT:
        raise HTTPException(status_code=409, detail=f"At most {settings.MAX_CITIZEN_PHOTOS_PER_COMPLAINT} photos per complaint")
    saved = await store_image(file)
    db.add(Attachment(complaint_id=c.id, file_name=saved["file_url"].split("/")[-1], file_url=saved["file_url"],
                      file_type=saved["content_type"], file_size=saved["file_size"], attachment_type="CITIZEN_PHOTO",
                      uploaded_by_role="CITIZEN", retention_until=datetime.now(timezone.utc) + timedelta(days=settings.CITIZEN_PHOTO_RETENTION_DAYS)))
    await db.commit()
    return {"ok": True}
