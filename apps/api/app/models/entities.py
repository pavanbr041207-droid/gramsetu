import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime as _SADateTime, Date, ForeignKey, Text, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from app.core.database import Base


class DateTime(TypeDecorator):
    """Timestamp stored as naive UTC. The code creates timezone-aware UTC datetimes; SQLite accepts them but PostgreSQL
    (asyncpg) rejects an aware value for a TIMESTAMP WITHOUT TIME ZONE column, so convert to naive UTC on the way in.
    Values read back stay naive UTC, exactly as before on SQLite."""
    impl = _SADateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if isinstance(value, datetime) and value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

def generate_uuid() -> str:
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    username = Column(String(50), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    phone = Column(String(20), index=True, nullable=True)
    role = Column(String(30), index=True, nullable=False)  # CITIZEN, EMPLOYEE, SUPERVISOR, PANCHAYAT_ADMIN, SYSTEM_ADMIN, TALUK_OFFICER
    taluk = Column(String(100), nullable=True, index=True)  # S-11: jurisdiction of a TALUK_OFFICER (matches Village.taluk / GramPanchayat.taluk)
    hashed_password = Column(String(200), nullable=False)
    is_active = Column(Boolean, default=True)
    failed_attempts = Column(Integer, default=0, nullable=False, server_default="0")
    locked_until = Column(DateTime, nullable=True)
    must_change_password = Column(Boolean, default=False, nullable=False, server_default="0")
    token_version = Column(Integer, default=0, nullable=False, server_default="0")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    employee_profile = relationship("Employee", back_populates="user", uselist=False)

class Village(Base):
    __tablename__ = "villages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), unique=True, index=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    taluk = Column(String(100), default="Gram Taluk")
    district = Column(String(100), default="Model District")
    state = Column(String(100), default="Karnataka")
    pin_code = Column(String(10), default="560001")
    center_lat = Column(Float, nullable=True)
    center_lng = Column(Float, nullable=True)
    gram_panchayat_id = Column(String(36), ForeignKey("gram_panchayats.id"), nullable=True, index=True)
    name_kn = Column(String(100), nullable=True)
    name_hi = Column(String(100), nullable=True)
    aliases = Column(JSON, nullable=True)  # extra spellings / spoken names, any script
    is_active = Column(Boolean, default=True, nullable=False, server_default="1")

    gram_panchayat = relationship("GramPanchayat", back_populates="villages")
    wards = relationship("Ward", back_populates="village", cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="village")

class Ward(Base):
    __tablename__ = "wards"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    village_id = Column(String(36), ForeignKey("villages.id"), nullable=False)
    ward_number = Column(Integer, nullable=False)
    ward_name = Column(String(100), nullable=False)

    village = relationship("Village", back_populates="wards")
    complaints = relationship("Complaint", back_populates="ward")

class Department(Base):
    __tablename__ = "departments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), unique=True, index=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    contact_email = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    name_kn = Column(String(100), nullable=True)        # spoken to the citizen in Kannada
    name_hi = Column(String(100), nullable=True)        # spoken to the citizen in Hindi
    responsibilities = Column(Text, nullable=True)      # what this department handles; given to the AI for classification

    employees = relationship("Employee", back_populates="department")
    complaints = relationship("Complaint", back_populates="department")

class Employee(Base):
    __tablename__ = "employees"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    village_id = Column(String(36), ForeignKey("villages.id"), nullable=True)
    designation = Column(String(100), nullable=False)
    employee_code = Column(String(30), unique=True, nullable=False)
    is_available = Column(Boolean, default=True)

    user = relationship("User", back_populates="employee_profile")
    department = relationship("Department", back_populates="employees")
    assigned_complaints = relationship("Complaint", back_populates="assigned_employee")

class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    ticket_id = Column(String(30), unique=True, index=True, nullable=False)  # e.g. "GS-2026-0001"
    citizen_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    citizen_name = Column(String(100), nullable=False)
    citizen_phone = Column(String(20), index=True, nullable=True)  # may be absent when the citizen could not give a number by voice
    channel = Column(String(30), default="WEB_VOICE")  # WEB_VOICE, IVR_TELEPHONE, MANUAL_WEB, SMS
    
    # Categories: WATER_SUPPLY, DRAINAGE_SEWAGE, ROADS, STREET_LIGHTING, WASTE_MANAGEMENT, PUBLIC_HEALTH_SANITATION, PUBLIC_ASSETS, OTHER
    category = Column(String(50), index=True, nullable=False)
    clean_description = Column(Text, nullable=False)  # final citizen-approved description
    original_transcript = Column(Text, nullable=True)
    language = Column(String(10), default="en")

    village_id = Column(String(36), ForeignKey("villages.id"), index=True, nullable=True)  # null only while PENDING_VERIFICATION (officer sets it)
    ward_id = Column(String(36), ForeignKey("wards.id"), nullable=True)
    landmark = Column(String(200), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    priority = Column(String(20), default="MEDIUM")  # LOW, MEDIUM, HIGH, CRITICAL
    # Statuses: SUBMITTED, ACKNOWLEDGED, ASSIGNED, IN_PROGRESS, WAITING_FOR_CITIZEN, RESOLVED, CLOSED, REOPENED
    status = Column(String(30), index=True, default="SUBMITTED")

    assigned_department_id = Column(String(36), ForeignKey("departments.id"), index=True, nullable=True)
    assigned_employee_id = Column(String(36), ForeignKey("employees.id"), index=True, nullable=True)

    sla_hours = Column(Integer, default=48)
    sla_deadline = Column(DateTime, nullable=True)
    is_escalated = Column(Boolean, default=False)
    escalation_reason = Column(String(255), nullable=True)

    escalation_level = Column(Integer, default=0, nullable=False, server_default="0")
    sla_warning_sent = Column(Boolean, default=False, nullable=False, server_default="0")

    # Stage 2/3: AI output kept separate from citizen-verified data
    needs_review = Column(Boolean, default=False, nullable=False, server_default="0", index=True)
    review_reason = Column(String(255), nullable=True)
    ai_summary = Column(Text, nullable=True)            # AI proposed description (never overwritten)
    ai_confidence = Column(Float, nullable=True)
    summary_translation_en = Column(Text, nullable=True)  # optional admin translation
    confirmed_by_citizen_at = Column(DateTime, nullable=True)
    audio_id = Column(String(36), nullable=True, index=True)
    resolution_verified_by_id = Column(String(36), nullable=True)
    resolution_verified_at = Column(DateTime, nullable=True)
    feedback_rating = Column(Integer, nullable=True)
    feedback_text = Column(Text, nullable=True)

    resolution_notes = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    village = relationship("Village", back_populates="complaints")
    ward = relationship("Ward", back_populates="complaints")
    department = relationship("Department", back_populates="complaints")
    assigned_employee = relationship("Employee", back_populates="assigned_complaints")
    events = relationship("ComplaintEvent", back_populates="complaint", cascade="all, delete-orphan", order_by="ComplaintEvent.created_at")
    attachments = relationship("Attachment", back_populates="complaint", cascade="all, delete-orphan")

class ComplaintEvent(Base):
    __tablename__ = "complaint_events"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    actor_id = Column(String(36), nullable=True)
    actor_role = Column(String(30), nullable=False)
    actor_name = Column(String(100), nullable=False)
    event_type = Column(String(50), nullable=False) # CREATED, ACKNOWLEDGED, ASSIGNED, STATUS_CHANGE, WORK_NOTE_ADDED, RESOLUTION_SUBMITTED, REOPENED, ESCALATED
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    complaint = relationship("Complaint", back_populates="events")

class Attachment(Base):
    __tablename__ = "attachments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    file_name = Column(String(255), nullable=False)
    file_url = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_size = Column(Integer, default=0)
    attachment_type = Column(String(50), default="CITIZEN_PHOTO") # CITIZEN_PHOTO, RESOLUTION_EVIDENCE, VOICE_RECORDING
    uploaded_by_id = Column(String(36), nullable=True)
    uploaded_by_role = Column(String(30), nullable=True)
    retention_until = Column(DateTime, nullable=True)   # S-08: citizen photos are deleted after this date (90 days by default)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    complaint = relationship("Complaint", back_populates="attachments")

class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_token = Column(String(64), unique=True, index=True, nullable=False)
    channel = Column(String(30), default="WEB_VOICE") # WEB_VOICE, IVR_PHONE
    caller_phone = Column(String(20), nullable=True)
    
    # State machine: IDLE -> LISTENING -> TRANSCRIBING -> UNDERSTANDING -> ASKING_CLARIFICATION -> REVIEW -> CONFIRMATION -> SUBMITTING -> SUCCESS -> TRACKING
    current_state = Column(String(30), default="IDLE")
    language = Column(String(10), default="en")

    collected_data = Column(JSON, default=dict) # category, description, village, ward, landmark, latitude, longitude, severity, confidence
    missing_fields = Column(JSON, default=list) # e.g. ["village", "landmark"]
    clarification_prompt = Column(Text, nullable=True)
    confidence_score = Column(Float, default=1.0)
    complaint_id = Column(String(36), nullable=True)
    audio_id = Column(String(36), nullable=True)
    gram_panchayat_id = Column(String(36), nullable=True)
    locked_village_id = Column(String(36), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages = relationship("ConversationMessage", back_populates="session", cascade="all, delete-orphan", order_by="ConversationMessage.created_at")

class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey("conversation_sessions.id"), index=True, nullable=False)
    sender = Column(String(20), nullable=False) # USER, SYSTEM, ASSISTANT
    text = Column(Text, nullable=False)
    audio_url = Column(String(500), nullable=True)
    intent = Column(String(50), nullable=True)
    confidence = Column(Float, nullable=True)
    language = Column(String(5), nullable=True)   # CR#2: language of this turn (kn | hi | en)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("ConversationSession", back_populates="messages")

class RoutingRule(Base):
    __tablename__ = "routing_rules"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    category = Column(String(50), unique=True, nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    default_priority = Column(String(20), default="MEDIUM")
    default_sla_hours = Column(Integer, default=48)
    auto_assign = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)

class SLARule(Base):
    __tablename__ = "sla_rules"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    category = Column(String(50), nullable=False)
    priority = Column(String(20), nullable=False)
    max_resolution_hours = Column(Integer, default=48)
    warning_threshold_hours = Column(Integer, default=12)

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    recipient_phone = Column(String(20), nullable=False)
    channel = Column(String(20), default="SMS") # SMS, VOICE, IN_APP
    template_code = Column(String(50), nullable=True)
    message = Column(Text, nullable=False)
    status = Column(String(20), default="SENT")
    sent_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class GramPanchayat(Base):
    """Panchayat identity shown on the citizen homepage. Fully admin-configurable."""
    __tablename__ = "gram_panchayats"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    code = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    name_kn = Column(String(150), nullable=True)
    name_hi = Column(String(150), nullable=True)
    district = Column(String(100), nullable=True)
    taluk = Column(String(100), nullable=True)
    state = Column(String(100), default="Karnataka")
    leader_name = Column(String(150), nullable=True)
    leader_designation = Column(String(150), nullable=True)
    leader_photo_file = Column(String(255), nullable=True)  # private storage key, served via /panchayat/{id}/leader-photo
    logo_file = Column(String(255), nullable=True)
    contact_phone = Column(String(30), nullable=True)
    contact_email = Column(String(120), nullable=True)
    office_address = Column(String(255), nullable=True)
    available_languages = Column(JSON, nullable=True)  # e.g. ["kn","hi","en"]
    tts_voice = Column(String(40), nullable=True)      # S-13: voice of the talking assistant chosen by the admin (None = server default)
    is_active = Column(Boolean, default=True, nullable=False, server_default="1")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    villages = relationship("Village", back_populates="gram_panchayat")


class ComplaintCategory(Base):
    """Administrator-configurable category list. AI suggestions are validated against this table."""
    __tablename__ = "complaint_categories"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    code = Column(String(50), unique=True, nullable=False, index=True)
    name_en = Column(String(100), nullable=False)
    name_kn = Column(String(100), nullable=True)
    name_hi = Column(String(100), nullable=True)
    description = Column(String(300), nullable=True)  # shown to the AI as category definition
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True, nullable=False, server_default="1")


class AudioRecording(Base):
    """Original citizen audio. File content is immutable; metadata only changes for processing status."""
    __tablename__ = "audio_recordings"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_token = Column(String(64), index=True, nullable=True)
    client_upload_id = Column(String(64), index=True, nullable=True)  # idempotency key for upload retries
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=True)
    storage_key = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=True)
    mime_type = Column(String(60), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False)
    duration_seconds = Column(Float, nullable=True)
    language = Column(String(10), nullable=True)            # language chosen by citizen
    detected_language = Column(String(10), nullable=True)   # as reported by STT
    consent_given = Column(Boolean, default=False, nullable=False)
    consent_at = Column(DateTime, nullable=True)
    recorded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    upload_status = Column(String(20), default="UPLOADED")           # UPLOADED, QUARANTINED
    transcription_status = Column(String(20), default="PENDING", index=True)  # PENDING, PROCESSING, SUCCEEDED, FAILED, EMPTY
    processing_status = Column(String(30), default="NEW")            # NEW, UNDERSTOOD, NEEDS_REVIEW, REVIEWED
    transcript_original = Column(Text, nullable=True)       # raw STT output, never edited
    transcript_provider = Column(String(40), nullable=True)
    transcript_confidence = Column(Float, nullable=True)
    transcript_verified = Column(Text, nullable=True)       # corrected / citizen-verified text
    transcript_error = Column(String(255), nullable=True)
    transcription_attempts = Column(Integer, default=0, nullable=False, server_default="0")
    sequence = Column(Integer, nullable=True)            # order of the clip within its conversation (1 = first)
    speech_detected = Column(Boolean, nullable=True)     # browser voice-activity flag; False = silence/accidental
    voiced_ms = Column(Integer, nullable=True)           # how long speech was detected in the browser
    purpose = Column(String(30), nullable=True)          # what this clip was: problem, problem_corrected, landmark, name, phone, ...
    retention_until = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AudioAccessLog(Base):
    __tablename__ = "audio_access_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    audio_id = Column(String(36), index=True, nullable=False)
    user_id = Column(String(36), nullable=True)
    role = Column(String(30), nullable=True)
    action = Column(String(20), nullable=False)  # PLAY, DENIED, DELETE, UPLOAD
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AssignmentHistory(Base):
    __tablename__ = "assignment_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    from_employee_id = Column(String(36), nullable=True)
    to_employee_id = Column(String(36), nullable=True)
    from_department_id = Column(String(36), nullable=True)
    to_department_id = Column(String(36), nullable=True)
    actor_id = Column(String(36), nullable=True)
    actor_name = Column(String(100), nullable=True)
    reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class SLAEscalation(Base):
    __tablename__ = "sla_escalations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    level = Column(Integer, nullable=False)  # 1 supervisor, 2 administrator
    escalated_to_role = Column(String(30), nullable=False)
    reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class InAppNotification(Base):
    __tablename__ = "in_app_notifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), index=True, nullable=True)
    role = Column(String(30), index=True, nullable=True)  # broadcast to a role when user_id is null
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    complaint_id = Column(String(36), nullable=True)
    kind = Column(String(40), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False, server_default="0")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ComplaintDuplicateLink(Base):
    __tablename__ = "complaint_duplicate_links"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    candidate_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    score = Column(Float, nullable=False)
    status = Column(String(20), default="SUGGESTED", index=True)  # SUGGESTED, LINKED, DISMISSED
    reviewed_by_id = Column(String(36), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class BlockedWord(Base):
    """Abusive/unwanted words removed from the spoken, cleaned complaint text (never from the original transcript or audio)."""
    __tablename__ = "blocked_words"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    word = Column(String(60), nullable=False, index=True)
    language = Column(String(5), nullable=False, default="any")  # kn | hi | en | any
    is_active = Column(Boolean, default=True, nullable=False, server_default="1")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ComplaintTranslation(Base):
    """S-06: cached translation of a complaint for officials. The original text is never replaced."""
    __tablename__ = "complaint_translations"
    __table_args__ = (UniqueConstraint("complaint_id", "target_language", name="uq_translation_complaint_lang"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), index=True, nullable=False)
    target_language = Column(String(5), nullable=False)          # kn | hi | en
    description = Column(Text, nullable=True)                    # translation of clean_description
    transcript = Column(Text, nullable=True)                     # translation of original_transcript (when there is one)
    provider = Column(String(40), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Appointment(Base):
    """S-10: a citizen meets an officer. serial_number is unique per day (see appointment_service)."""
    __tablename__ = "appointments"
    __table_args__ = (UniqueConstraint("appointment_date", "serial_number", name="uq_appointment_day_serial"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    appointment_date = Column(Date, nullable=False, index=True)
    serial_number = Column(Integer, nullable=False)              # 1, 2, 3 ... within the day
    citizen_name = Column(String(100), nullable=False)
    citizen_phone = Column(String(20), nullable=False, index=True)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), nullable=True, index=True)
    employee_id = Column(String(36), ForeignKey("employees.id"), nullable=True, index=True)
    purpose = Column(Text, nullable=False)
    # REQUESTED -> CONFIRMED -> COMPLETED | CANCELLED ; FORWARDED = employee sent it to the administrator's desk
    status = Column(String(20), default="REQUESTED", nullable=False, index=True)
    forwarded_reason = Column(String(500), nullable=True)
    forwarded_by_id = Column(String(36), nullable=True)
    forwarded_at = Column(DateTime, nullable=True)
    admin_note = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class PanchayatTheme(Base):
    """CR#1: admin-controlled look of the citizen site. One row per Panchayat."""
    __tablename__ = "panchayat_themes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    panchayat_id = Column(String(36), ForeignKey("gram_panchayats.id"), unique=True, index=True, nullable=False)
    data = Column(JSON, nullable=False)                 # the validated public fields
    version = Column(Integer, default=1, nullable=False)
    updated_by = Column(String(100), nullable=True)     # shown to admins only
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class ThemeHistory(Base):
    __tablename__ = "panchayat_theme_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    panchayat_id = Column(String(36), index=True, nullable=False)
    version = Column(Integer, nullable=False)
    updated_by = Column(String(100), nullable=True)
    changed_fields = Column(JSON, nullable=False)       # field names only, never the values
    action = Column(String(10), default="SAVE", nullable=False)   # SAVE | RESET
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
