import random
from datetime import datetime, timedelta, timezone
from typing import Optional, List

from fastapi import HTTPException, status
from sqlalchemy import select, desc, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (
    Complaint, Attachment, Village, Ward, Employee, ComplaintCategory, AudioRecording,
    AssignmentHistory, Department, GramPanchayat,
)
from app.schemas.schemas import (
    ComplaintCreate, StatusUpdateRequest, AssignRequest, ReopenRequest, ComplaintOut, AudioMetaOut,
)
from app.services.routing_service import routing_service
from app.services.sla_service import sla_service
from app.services.audit_service import audit_service
from app.services.notification_service import notification_service
from app.services.duplicate_service import suggest_duplicates

REOPEN_WINDOW_DAYS = 14
SENIOR_ROLES = ["SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
ADMIN_ROLES = ["PANCHAYAT_ADMIN", "SYSTEM_ADMIN"]
TALUK_ROLE = "TALUK_OFFICER"   # S-11: read-only view of every Panchayat complaint inside one taluk
EVIDENCE_PREFIX = "/api/v1/attachments/files/"

# Lifecycle: Submitted > Pending verification > Registered > Assigned > In progress > Awaiting info > Resolved > Reopened > Closed
VALID_TRANSITIONS = {
    "SUBMITTED": ["REGISTERED", "ASSIGNED", "IN_PROGRESS"],
    "PENDING_VERIFICATION": [],                      # only the manual review action leaves this state
    "REGISTERED": ["ASSIGNED", "IN_PROGRESS"],
    "ACKNOWLEDGED": ["ASSIGNED", "IN_PROGRESS"],     # legacy
    "ASSIGNED": ["IN_PROGRESS", "WAITING_FOR_CITIZEN"],
    "IN_PROGRESS": ["WAITING_FOR_CITIZEN", "RESOLVED"],
    "WAITING_FOR_CITIZEN": ["IN_PROGRESS", "RESOLVED"],
    "RESOLVED": ["CLOSED"],
    "CLOSED": [],
    "REOPENED": ["ASSIGNED", "IN_PROGRESS"],
}
CITIZEN_MESSAGES = {
    "ASSIGNED": "assigned to an officer", "IN_PROGRESS": "now being worked on",
    "WAITING_FOR_CITIZEN": "waiting for more information from you", "RESOLVED": "marked resolved",
    "CLOSED": "closed",
}


def _eager():
    return [
        selectinload(Complaint.village), selectinload(Complaint.ward), selectinload(Complaint.department),
        selectinload(Complaint.assigned_employee).selectinload(Employee.user),
        selectinload(Complaint.events), selectinload(Complaint.attachments),
    ]


async def employee_for_user(db: AsyncSession, user_id: str) -> Optional[Employee]:
    return (await db.execute(select(Employee).where(Employee.user_id == user_id))).scalars().first()


def taluk_condition(taluk: str):
    """SQL condition: the complaint's village (or that village's Gram Panchayat) belongs to this taluk. Needs Village and GramPanchayat joined."""
    t = (taluk or "").strip().lower()
    return or_(func.lower(Village.taluk) == t, func.lower(GramPanchayat.taluk) == t)


async def complaint_in_taluk(db: AsyncSession, complaint: Complaint, taluk: Optional[str]) -> bool:
    if not taluk or not complaint.village_id:
        return False
    q = (select(Village.id).select_from(Village).outerjoin(GramPanchayat, Village.gram_panchayat_id == GramPanchayat.id)
         .where(Village.id == complaint.village_id, taluk_condition(taluk)))
    return (await db.execute(q)).first() is not None


async def assert_can_view(db: AsyncSession, complaint: Complaint, actor: dict):
    """Read access: everything assert_can_access allows, plus a taluk officer for complaints inside their taluk."""
    if actor.get("role") == TALUK_ROLE:
        if await complaint_in_taluk(db, complaint, actor.get("taluk")):
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This complaint is outside your taluk")
    await assert_can_access(db, complaint, actor)


async def assert_can_access(db: AsyncSession, complaint: Complaint, actor: dict):
    role = actor.get("role")
    if role in SENIOR_ROLES:
        return
    if role == "EMPLOYEE":
        emp = await employee_for_user(db, actor.get("user_id"))
        if emp and complaint.assigned_employee_id == emp.id:
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not authorised for this complaint")


def _meta(rec: AudioRecording, primary_id: Optional[str]) -> AudioMetaOut:
    return AudioMetaOut(
        id=rec.id, mime_type=rec.mime_type, size_bytes=rec.size_bytes, duration_seconds=rec.duration_seconds,
        language=rec.language, detected_language=rec.detected_language, recorded_at=rec.recorded_at,
        transcription_status=rec.transcription_status, processing_status=rec.processing_status,
        transcript_original=rec.transcript_original, transcript_verified=rec.transcript_verified,
        transcript_error=rec.transcript_error, deleted=bool(rec.deleted_at), sequence=rec.sequence, is_primary=(rec.id == primary_id),
        purpose=rec.purpose)


async def to_out(db: AsyncSession, c: Complaint, include_audio: bool = True) -> ComplaintOut:
    audio, clips = None, []
    if include_audio:
        recs = (await db.execute(select(AudioRecording).where(AudioRecording.complaint_id == c.id)
                                 .order_by(AudioRecording.sequence, AudioRecording.created_at))).scalars().all()
        if c.audio_id and not any(r.id == c.audio_id for r in recs):   # complaints created before clip ordering existed
            legacy = (await db.execute(select(AudioRecording).where(AudioRecording.id == c.audio_id))).scalars().first()
            if legacy:
                recs = [legacy] + recs
        clips = [_meta(r, c.audio_id) for r in recs]
        audio = next((m for m in clips if m.is_primary), clips[0] if clips else None)
    out = ComplaintOut.model_validate(c, from_attributes=True)
    out.village_name = c.village.name if c.village else None
    out.ward_name = c.ward.ward_name if c.ward else None
    out.department_name = c.department.name if c.department else None
    out.employee_name = c.assigned_employee.user.full_name if (c.assigned_employee and c.assigned_employee.user) else None
    out.audio, out.audio_clips = audio, clips
    return out


class ComplaintService:
    @staticmethod
    async def generate_ticket_id(db: AsyncSession) -> str:
        year = datetime.now(timezone.utc).year
        for _ in range(20):
            candidate = f"GS-{year}-{random.randint(100000, 999999)}"  # 6 digits: hard to enumerate
            if not (await db.execute(select(Complaint.id).where(Complaint.ticket_id == candidate))).first():
                return candidate
        raise HTTPException(status_code=500, detail="Could not allocate ticket number")

    @staticmethod
    async def validate_location_and_category(db: AsyncSession, data: ComplaintCreate):
        village = None
        if data.village_id is None and data.hold_for_verification:
            pass   # an officer sets the village during manual review
        else:
            village = (await db.execute(select(Village).where(Village.id == data.village_id, Village.is_active == True))).scalars().first()
            if not village:
                raise HTTPException(status_code=422, detail="Village is not a configured Panchayat village")
        if data.ward_id and village:
            ward = (await db.execute(select(Ward).where(Ward.id == data.ward_id))).scalars().first()
            if not ward or ward.village_id != village.id:
                raise HTTPException(status_code=422, detail="Ward does not belong to the selected village")
        cat = (await db.execute(select(ComplaintCategory).where(ComplaintCategory.code == data.category,
                                                                ComplaintCategory.is_active == True))).scalars().first()
        if not cat:
            raise HTTPException(status_code=422, detail="Category is not configured")

    @staticmethod
    async def create_complaint(db: AsyncSession, data: ComplaintCreate, citizen_id: Optional[str] = None,
                               confirmed_by_citizen: bool = True) -> Complaint:
        await ComplaintService.validate_location_and_category(db, data)
        ticket_id = await ComplaintService.generate_ticket_id(db)
        now = datetime.now(timezone.utc)

        if data.hold_for_verification:
            data.needs_review = True
            # Transcription failed / nothing understood: no guessed routing. An officer verifies first.
            department_id = employee_id = None
            sla_hours, default_priority = 48, "MEDIUM"
            initial_status = "PENDING_VERIFICATION"
        else:
            department_id, employee_id, sla_hours, default_priority = await routing_service.route_complaint(
                db, category=data.category, village_id=data.village_id)
            initial_status = "ASSIGNED" if employee_id else ("REGISTERED" if department_id else "PENDING_VERIFICATION")
            if not department_id:
                data.needs_review, data.review_reason = True, data.review_reason or "No routing rule for category"
                initial_status = "PENDING_VERIFICATION"

        complaint = Complaint(
            ticket_id=ticket_id, citizen_id=citizen_id, citizen_name=data.citizen_name.strip(),
            citizen_phone=data.citizen_phone, channel=data.channel, category=data.category,
            clean_description=data.clean_description.strip(), original_transcript=data.original_transcript,
            language=data.language, village_id=data.village_id, ward_id=data.ward_id, landmark=data.landmark,
            latitude=data.latitude, longitude=data.longitude, priority=data.priority or default_priority,
            status=initial_status, assigned_department_id=department_id, assigned_employee_id=employee_id,
            sla_hours=sla_hours, sla_deadline=sla_service.calculate_deadline(now, sla_hours),
            needs_review=data.needs_review, review_reason=data.review_reason, ai_summary=data.ai_summary,
            ai_confidence=data.ai_confidence, summary_translation_en=data.summary_translation_en,
            audio_id=data.audio_id, confirmed_by_citizen_at=now if confirmed_by_citizen else None,
            created_at=now, updated_at=now,
        )
        db.add(complaint)
        await db.flush()

        if data.audio_id:
            rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == data.audio_id))).scalars().first()
            if rec:
                from app.services.audio_service import audio_service
                await audio_service.link_to_complaint(db, rec, complaint.id)
                if data.needs_review:
                    rec.processing_status = "NEEDS_REVIEW"

        for url in (data.photo_urls or []):
            if url.startswith(EVIDENCE_PREFIX):
                db.add(Attachment(complaint_id=complaint.id, file_name=url.split("/")[-1], file_url=url, file_type="image/jpeg",
                                  attachment_type="CITIZEN_PHOTO", uploaded_by_role="CITIZEN"))

        await audit_service.log_event(
            db, complaint.id, "CITIZEN", data.citizen_name, "CREATED", new_status=complaint.status,
            notes=f"Registered via {data.channel}" + (" - citizen confirmed summary" if confirmed_by_citizen else "")
                  + (f" - needs review: {data.review_reason}" if data.needs_review else ""))

        if employee_id:
            emp = (await db.execute(select(Employee).where(Employee.id == employee_id))).scalars().first()
            db.add(AssignmentHistory(complaint_id=complaint.id, to_employee_id=employee_id, to_department_id=department_id,
                                     actor_name="Auto-routing", reason="Automatic assignment by routing rule"))
            if emp:
                await notification_service.notify_user(db, emp.user_id, "New complaint assigned", f"{ticket_id} has been assigned to you.", complaint.id, "ASSIGNED")
        if data.needs_review:
            await notification_service.notify_role(db, "PANCHAYAT_ADMIN", "Manual review needed", f"{ticket_id} needs verification.", complaint.id, "REVIEW")
            await notification_service.notify_role(db, "SUPERVISOR", "Manual review needed", f"{ticket_id} needs verification.", complaint.id, "REVIEW")

        await notification_service.send_sms_alert(
            db, phone=data.citizen_phone, template_code="TICKET_CREATED",
            message=f"GramSetu: complaint {ticket_id} received. We will update you as it progresses.")
        n_dup = await suggest_duplicates(db, complaint) if complaint.village_id else 0
        if n_dup:
            await notification_service.notify_role(db, "PANCHAYAT_ADMIN", "Possible duplicate", f"{ticket_id} may duplicate {n_dup} other complaint(s).", complaint.id, "DUPLICATE")
        await db.commit()
        return await ComplaintService.get_complaint_by_id(db, complaint.id)

    @staticmethod
    async def get_complaint_by_id(db: AsyncSession, complaint_id: str) -> Optional[Complaint]:
        q = select(Complaint).where((Complaint.id == complaint_id) | (Complaint.ticket_id == complaint_id)).options(*_eager())
        return (await db.execute(q.execution_options(populate_existing=True))).scalars().first()

    @staticmethod
    async def list_complaints(db: AsyncSession, status: Optional[str] = None, category: Optional[str] = None,
                              village_id: Optional[str] = None, department_id: Optional[str] = None,
                              employee_id: Optional[str] = None, is_overdue: Optional[bool] = None,
                              needs_review: Optional[bool] = None, limit: int = 50, offset: int = 0,
                              taluk: Optional[str] = None, escalated: Optional[bool] = None, search: Optional[str] = None,
                              statuses: Optional[List[str]] = None, priority: Optional[str] = None) -> List[Complaint]:
        q = select(Complaint).options(*_eager()).order_by(desc(Complaint.created_at))
        if taluk:   # S-11 jurisdiction
            q = q.join(Village, Complaint.village_id == Village.id).outerjoin(GramPanchayat, Village.gram_panchayat_id == GramPanchayat.id).where(taluk_condition(taluk))
        if statuses: q = q.where(Complaint.status.in_(statuses))
        if priority: q = q.where(Complaint.priority == priority)
        if escalated is not None: q = q.where(Complaint.is_escalated == escalated)
        if search:   # S-09: ticket number or words of the description
            like = f"%{search.strip()[:60]}%"
            q = q.where(or_(Complaint.ticket_id.ilike(like), Complaint.clean_description.ilike(like), Complaint.landmark.ilike(like)))
        if status: q = q.where(Complaint.status == status)
        if category: q = q.where(Complaint.category == category)
        if village_id: q = q.where(Complaint.village_id == village_id)
        if department_id: q = q.where(Complaint.assigned_department_id == department_id)
        if employee_id: q = q.where(Complaint.assigned_employee_id == employee_id)
        if needs_review is not None: q = q.where(Complaint.needs_review == needs_review)
        rows = (await db.execute(q.limit(limit).offset(offset))).scalars().all()
        if is_overdue is not None:
            rows = [c for c in rows if sla_service.is_breached(c.sla_deadline, c.status) == is_overdue]
        return rows

    @staticmethod
    async def update_status(db: AsyncSession, complaint_id: str, actor: dict, data: StatusUpdateRequest) -> Complaint:
        complaint = await ComplaintService.get_complaint_by_id(db, complaint_id)
        if not complaint:
            raise HTTPException(status_code=404, detail="Complaint not found")
        await assert_can_access(db, complaint, actor)

        role, name, uid = actor.get("role", ""), actor.get("full_name", "Official"), actor.get("user_id")
        new = data.new_status
        old = complaint.status

        if new == "REOPENED":
            raise HTTPException(status_code=400, detail="Reopening is done by the citizen through tracking")
        if new == "CLOSED" and role not in SENIOR_ROLES:
            raise HTTPException(status_code=403, detail="Only supervisors or administrators can close a complaint")
        if old == "PENDING_VERIFICATION":
            raise HTTPException(status_code=400, detail="Complete manual review first")
        if new not in VALID_TRANSITIONS.get(old, []) and role not in ADMIN_ROLES:
            raise HTTPException(status_code=400, detail=f"Invalid transition {old} -> {new}. Allowed: {VALID_TRANSITIONS.get(old, [])}")
        if new == "RESOLVED" and len((data.resolution_notes or "").strip()) < 10:
            raise HTTPException(status_code=422, detail="A resolution description (at least 10 characters) is required")
        if new == "WAITING_FOR_CITIZEN" and not (data.notes or "").strip():
            raise HTTPException(status_code=422, detail="State what information is needed from the citizen")
        for url in (data.evidence_urls or []):
            if not url.startswith(EVIDENCE_PREFIX):
                raise HTTPException(status_code=422, detail="Evidence must be uploaded through the evidence upload")

        now = datetime.now(timezone.utc)
        complaint.status, complaint.updated_at = new, now
        if new == "RESOLVED":
            complaint.resolved_at, complaint.resolution_notes = now, data.resolution_notes.strip()
        if new == "CLOSED":
            complaint.closed_at, complaint.resolution_verified_by_id, complaint.resolution_verified_at = now, uid, now
        for url in (data.evidence_urls or []):
            db.add(Attachment(complaint_id=complaint.id, file_name=url.split("/")[-1], file_url=url, file_type="image/jpeg",
                              attachment_type="RESOLUTION_EVIDENCE", uploaded_by_id=uid, uploaded_by_role=role))

        await audit_service.log_event(db, complaint.id, role, name, "STATUS_CHANGE", actor_id=uid, old_status=old, new_status=new,
                                      notes=data.notes or (data.resolution_notes if new == "RESOLVED" else f"Status changed to {new}"))
        if new in CITIZEN_MESSAGES:
            txt = f"GramSetu: complaint {complaint.ticket_id} is {CITIZEN_MESSAGES[new]}."
            if new == "RESOLVED":
                txt += " If the problem remains, you can reopen it from the tracking page."
            await notification_service.send_sms_alert(db, complaint.citizen_phone, txt, "STATUS_CHANGE")
        if new == "RESOLVED":
            await notification_service.notify_role(db, "SUPERVISOR", "Resolution to verify", f"{complaint.ticket_id} was marked resolved.", complaint.id, "VERIFY")
        await db.commit()
        return await ComplaintService.get_complaint_by_id(db, complaint.id)

    @staticmethod
    async def assign_complaint(db: AsyncSession, complaint_id: str, actor: dict, data: AssignRequest) -> Complaint:
        complaint = await ComplaintService.get_complaint_by_id(db, complaint_id)
        if not complaint:
            raise HTTPException(status_code=404, detail="Complaint not found")
        role = actor.get("role", "")
        if role not in SENIOR_ROLES:
            raise HTTPException(status_code=403, detail="Only supervisors or admins can reassign")
        if complaint.status == "PENDING_VERIFICATION":
            raise HTTPException(status_code=400, detail="Complete manual review first")

        new_emp = new_dept = None
        if data.department_id:
            new_dept = (await db.execute(select(Department).where(Department.id == data.department_id, Department.is_active == True))).scalars().first()
            if not new_dept:
                raise HTTPException(status_code=422, detail="Department not found")
        if data.employee_id:
            new_emp = (await db.execute(select(Employee).where(Employee.id == data.employee_id))).scalars().first()
            if not new_emp:
                raise HTTPException(status_code=422, detail="Employee not found")
            target_dept = (new_dept.id if new_dept else complaint.assigned_department_id)
            if target_dept and new_emp.department_id != target_dept:
                raise HTTPException(status_code=422, detail="Employee does not belong to the complaint's department")

        prev_emp, prev_dept = complaint.assigned_employee_id, complaint.assigned_department_id
        if new_dept: complaint.assigned_department_id = new_dept.id
        if new_emp: complaint.assigned_employee_id = new_emp.id
        if complaint.status in ["SUBMITTED", "REGISTERED", "ACKNOWLEDGED", "REOPENED"]:
            complaint.status = "ASSIGNED"
        complaint.updated_at = datetime.now(timezone.utc)

        db.add(AssignmentHistory(complaint_id=complaint.id, from_employee_id=prev_emp, to_employee_id=complaint.assigned_employee_id,
                                 from_department_id=prev_dept, to_department_id=complaint.assigned_department_id,
                                 actor_id=actor.get("user_id"), actor_name=actor.get("full_name"), reason=data.notes))
        await audit_service.log_event(db, complaint.id, role, actor.get("full_name", "Supervisor"), "ASSIGNED", actor_id=actor.get("user_id"),
                                      old_status=complaint.status, new_status=complaint.status, notes=data.notes or "Reassigned")
        if new_emp:
            await notification_service.notify_user(db, new_emp.user_id, "Complaint reassigned", f"{complaint.ticket_id} is now assigned to you.", complaint.id, "ASSIGNED")
        await db.commit()
        return await ComplaintService.get_complaint_by_id(db, complaint.id)

    @staticmethod
    async def reopen_complaint(db: AsyncSession, complaint: Complaint, data: ReopenRequest) -> Complaint:
        """Called only after the citizen is verified (ticket + phone). Enforces the reopen window."""
        if complaint.status not in ["RESOLVED", "CLOSED"]:
            raise HTTPException(status_code=400, detail=f"Only resolved or closed complaints can be reopened (now {complaint.status})")
        ref = complaint.closed_at or complaint.resolved_at or complaint.updated_at
        ref = ref if ref.tzinfo else ref.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - ref > timedelta(days=REOPEN_WINDOW_DAYS):
            raise HTTPException(status_code=400, detail=f"Reopen window of {REOPEN_WINDOW_DAYS} days has passed. Please file a new complaint")
        old = complaint.status
        complaint.status, complaint.is_escalated = "REOPENED", True
        complaint.escalation_reason = f"Citizen reopened: {data.reason}"
        complaint.updated_at = datetime.now(timezone.utc)
        complaint.sla_deadline = sla_service.calculate_deadline(datetime.now(timezone.utc), 24)
        complaint.sla_warning_sent, complaint.escalation_level = False, 0
        await audit_service.log_event(db, complaint.id, "CITIZEN", complaint.citizen_name, "REOPENED", old_status=old,
                                      new_status="REOPENED", notes=f"{data.reason}. {data.additional_notes or ''}".strip())
        if complaint.assigned_employee_id:
            emp = (await db.execute(select(Employee).where(Employee.id == complaint.assigned_employee_id))).scalars().first()
            if emp:
                await notification_service.notify_user(db, emp.user_id, "Complaint reopened", f"{complaint.ticket_id} was reopened by the citizen.", complaint.id, "REOPENED")
        await notification_service.notify_role(db, "SUPERVISOR", "Complaint reopened", f"{complaint.ticket_id} was reopened.", complaint.id, "REOPENED")
        await notification_service.send_sms_alert(db, complaint.citizen_phone, f"GramSetu: complaint {complaint.ticket_id} has been reopened.", "REOPENED")
        await db.commit()
        return await ComplaintService.get_complaint_by_id(db, complaint.id)

    @staticmethod
    async def save_feedback(db: AsyncSession, complaint: Complaint, rating: int, text: Optional[str]) -> Complaint:
        if complaint.status not in ["RESOLVED", "CLOSED"]:
            raise HTTPException(status_code=400, detail="Feedback is possible after resolution")
        if complaint.feedback_rating is not None:
            raise HTTPException(status_code=409, detail="Feedback already submitted")
        complaint.feedback_rating, complaint.feedback_text = rating, (text or "")[:1000] or None
        await audit_service.log_event(db, complaint.id, "CITIZEN", complaint.citizen_name, "FEEDBACK", notes=f"Rating {rating}/5")
        await db.commit()
        return complaint


complaint_service = ComplaintService()
