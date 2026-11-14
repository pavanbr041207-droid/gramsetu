"""Manual review: an officer listens to the original audio, verifies/corrects, and releases the complaint to routing."""
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Complaint, ComplaintCategory, Village, Ward, AudioRecording, AssignmentHistory, Employee
from app.services.audit_service import audit_service
from app.services.complaint_service import complaint_service
from app.services.notification_service import notification_service
from app.services.routing_service import routing_service


class ReviewRequest(BaseModel):
    category: str
    clean_description: str = Field(..., min_length=5, max_length=1500)
    village_id: Optional[str] = None
    ward_id: Optional[str] = None
    landmark: Optional[str] = Field(None, max_length=200)
    transcript_verified: Optional[str] = Field(None, max_length=4000)
    notes: str = Field(..., min_length=3, max_length=1000)


async def review_complaint(db: AsyncSession, complaint_id: str, actor: dict, body: ReviewRequest) -> Complaint:
    c = await complaint_service.get_complaint_by_id(db, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if not c.needs_review:
        raise HTTPException(status_code=400, detail="Complaint is not awaiting review")
    cat = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == body.category, ComplaintCategory.is_active == True))).scalars().first()
    if not cat:
        raise HTTPException(status_code=422, detail="Category is not configured")
    village_id = body.village_id or c.village_id
    village = (await db.execute(select(Village).where(Village.id == village_id, Village.is_active == True))).scalars().first()
    if not village:
        raise HTTPException(status_code=422, detail="Village is not a configured Panchayat village")
    ward_id = body.ward_id if body.ward_id is not None else (c.ward_id if village_id == c.village_id else None)
    if ward_id:
        w = (await db.execute(select(Ward).where(Ward.id == ward_id))).scalars().first()
        if not w or w.village_id != village.id:
            raise HTTPException(status_code=422, detail="Ward does not belong to the village")

    old_status = c.status
    c.category, c.village_id, c.ward_id = body.category, village.id, ward_id
    c.clean_description, c.landmark = body.clean_description.strip(), (body.landmark or c.landmark)
    c.needs_review, c.review_reason = False, None

    dept_id, emp_id, sla_hours, prio = await routing_service.route_complaint(db, body.category, village.id)
    if not dept_id:
        raise HTTPException(status_code=422, detail="No routing rule for this category. Configure routing first.")
    c.assigned_department_id, c.assigned_employee_id = dept_id, emp_id
    if old_status == "PENDING_VERIFICATION":
        c.status = "ASSIGNED" if emp_id else "REGISTERED"
        c.priority, c.sla_hours = prio, sla_hours
        c.sla_deadline = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=sla_hours)
    c.updated_at = datetime.now(timezone.utc)

    if c.audio_id:
        rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == c.audio_id))).scalars().first()
        if rec:
            rec.processing_status = "REVIEWED"
            if body.transcript_verified:
                rec.transcript_verified = body.transcript_verified.strip()   # original STT text + audio untouched

    db.add(AssignmentHistory(complaint_id=c.id, to_employee_id=emp_id, to_department_id=dept_id,
                             actor_id=actor.get("user_id"), actor_name=actor.get("full_name"), reason="Assigned after manual review"))
    await audit_service.log_event(db, c.id, actor.get("role", ""), actor.get("full_name", "Reviewer"), "REVIEWED",
                                  actor_id=actor.get("user_id"), old_status=old_status, new_status=c.status, notes=body.notes)
    if emp_id:
        emp = (await db.execute(select(Employee).where(Employee.id == emp_id))).scalars().first()
        if emp:
            await notification_service.notify_user(db, emp.user_id, "New complaint assigned", f"{c.ticket_id} has been assigned to you.", c.id, "ASSIGNED")
    await notification_service.send_sms_alert(db, c.citizen_phone, f"GramSetu: complaint {c.ticket_id} was verified by the Panchayat office.", "REVIEWED")
    await db.commit()
    return await complaint_service.get_complaint_by_id(db, c.id)
