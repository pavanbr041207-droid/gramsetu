"""Citizen-facing tracking. Citizens have no login, so access is by ticket number plus the last 4 digits of
their mobile. The anonymous view exposes no personal data and no audio."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import rate_limit_track, rate_limit_conversation
from app.models.entities import Complaint, ComplaintCategory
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
    return CitizenComplaint(**_public(c), clean_description=c.clean_description, landmark=c.landmark,
                            department_name=c.department.name if c.department else None, resolution_notes=c.resolution_notes,
                            can_reopen=c.status in ("RESOLVED", "CLOSED"), feedback_rating=c.feedback_rating)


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
