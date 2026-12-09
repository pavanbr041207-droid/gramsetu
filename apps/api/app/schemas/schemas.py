from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime

# Auth Schemas
class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=60, description="Username or 10-digit mobile number")
    password: str = Field(..., min_length=1, max_length=200)

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str
    full_name: str
    username: str
    department_id: Optional[str] = None
    village_id: Optional[str] = None
    taluk: Optional[str] = None
    must_change_password: bool = False

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    full_name: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    taluk: Optional[str] = None

# Geography & Organization Schemas
class WardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ward_number: int
    ward_name: str

class VillageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    code: str
    taluk: str
    district: str
    state: str
    pin_code: str
    center_lat: Optional[float] = None
    center_lng: Optional[float] = None
    name_kn: Optional[str] = None
    name_hi: Optional[str] = None
    gram_panchayat_id: Optional[str] = None
    is_active: bool = True
    wards: List[WardOut] = []

class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    code: str
    description: Optional[str] = None
    contact_email: Optional[str] = None
    is_active: bool

class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    department_id: str
    village_id: Optional[str] = None
    designation: str
    employee_code: str
    is_available: bool
    full_name: Optional[str] = None
    department_name: Optional[str] = None

# Complaint Schemas
def _norm_phone(v: str) -> str:
    digits = "".join(ch for ch in (v or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    return digits

class ComplaintCreate(BaseModel):
    citizen_name: str = Field(..., min_length=2, max_length=100)
    citizen_phone: Optional[str] = None   # None only when the citizen could not/would not give a number
    category: str
    clean_description: str = Field(..., min_length=5)
    original_transcript: Optional[str] = None
    language: str = "en"
    village_id: Optional[str] = None   # None only for held (PENDING_VERIFICATION) complaints
    ward_id: Optional[str] = None
    landmark: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    priority: str = "MEDIUM"
    channel: str = "WEB_VOICE"
    photo_urls: Optional[List[str]] = []
    audio_id: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_confidence: Optional[float] = None
    summary_translation_en: Optional[str] = None
    needs_review: bool = False
    hold_for_verification: bool = False
    review_reason: Optional[str] = None

    @field_validator("citizen_phone")
    @classmethod
    def _phone_ok(cls, v):
        return _norm_phone(v) if v else None

class ComplaintEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    complaint_id: str
    actor_id: Optional[str] = None
    actor_role: str
    actor_name: str
    event_type: str
    old_status: Optional[str] = None
    new_status: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    complaint_id: str
    file_name: str
    file_url: str
    file_type: str
    file_size: int
    attachment_type: str
    created_at: datetime

class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    citizen_name: str
    citizen_phone: Optional[str] = None
    channel: str
    category: str
    clean_description: str
    original_transcript: Optional[str] = None
    language: str
    village_id: Optional[str] = None
    village_name: Optional[str] = None
    ward_id: Optional[str] = None
    ward_name: Optional[str] = None
    landmark: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    priority: str
    status: str
    assigned_department_id: Optional[str] = None
    department_name: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    employee_name: Optional[str] = None
    sla_hours: int
    sla_deadline: Optional[datetime] = None
    is_escalated: bool
    escalation_reason: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    needs_review: bool = False
    review_reason: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_confidence: Optional[float] = None
    summary_translation_en: Optional[str] = None
    escalation_level: int = 0
    feedback_rating: Optional[int] = None
    feedback_text: Optional[str] = None
    audio: Optional["AudioMetaOut"] = None            # the original complaint recording (first clip with speech)
    audio_clips: List["AudioMetaOut"] = []             # every recording of the conversation, in order
    events: List[ComplaintEventOut] = []
    attachments: List[AttachmentOut] = []

class AudioMetaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    mime_type: str
    size_bytes: int
    duration_seconds: Optional[float] = None
    language: Optional[str] = None
    detected_language: Optional[str] = None
    recorded_at: Optional[datetime] = None
    transcription_status: str
    processing_status: str
    transcript_original: Optional[str] = None
    transcript_verified: Optional[str] = None
    transcript_error: Optional[str] = None
    deleted: bool = False
    sequence: Optional[int] = None
    is_primary: bool = False
    purpose: Optional[str] = None

ComplaintOut.model_rebuild()

class StatusUpdateRequest(BaseModel):
    new_status: str # REGISTERED, ASSIGNED, IN_PROGRESS, WAITING_FOR_CITIZEN, RESOLVED, CLOSED
    notes: Optional[str] = Field(None, max_length=2000)
    resolution_notes: Optional[str] = Field(None, max_length=4000)
    evidence_urls: Optional[List[str]] = []

class AssignRequest(BaseModel):
    department_id: Optional[str] = None
    employee_id: Optional[str] = None
    notes: Optional[str] = None

class ReopenRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    additional_notes: Optional[str] = Field(None, max_length=1000)

# Conversation State Machine Schemas
class StartSessionRequest(BaseModel):
    channel: str = "WEB_VOICE"
    caller_phone: Optional[str] = None
    language: str = "auto"                      # 'auto' = identify the spoken language; 'kn'|'hi'|'en' = the citizen chose it
    language_hint: Optional[str] = None         # the phone's language, used for prompts until the first utterance is identified
    village_code: Optional[str] = None
    gram_panchayat_id: Optional[str] = None
    lock_language: bool = False                 # true = the citizen explicitly chose the language; never auto-switch it

class ConversationTurnRequest(BaseModel):
    session_token: str
    user_speech_text: str = Field(..., max_length=4000)
    audio_base64: Optional[str] = None

class ClarificationSubmitRequest(BaseModel):
    session_token: str
    field_name: str  # village | ward | landmark | category
    value: str = Field(..., max_length=200)

class TtsRequest(BaseModel):
    session_token: str
    text: str = Field(..., max_length=2500)
    language: Optional[str] = None


class EditFieldRequest(BaseModel):
    session_token: str
    field: str


class SessionTokenRequest(BaseModel):
    session_token: str

class LanguageRequest(BaseModel):
    session_token: str
    language: str

class EditDescriptionRequest(BaseModel):
    session_token: str
    description: str = Field(..., min_length=5, max_length=1500)

class ConfirmRequest(BaseModel):
    session_token: str
    citizen_name: Optional[str] = Field(None, max_length=100)
    citizen_phone: Optional[str] = None

class ConversationSessionOut(BaseModel):
    id: str
    session_token: str
    channel: str
    current_state: str
    language: str
    collected_data: Dict[str, Any]
    missing_fields: List[str]
    clarification_prompt: Optional[str] = None
    confidence_score: float
    complaint_id: Optional[str] = None
    ticket_id: Optional[str] = None
    tts_audio_url: Optional[str] = None
    system_response: Optional[str] = None
    audio_id: Optional[str] = None
    transcription_status: Optional[str] = None
    transcript: Optional[str] = None
    needs_review: bool = False
    allowed_actions: List[str] = []
    language_mode: str = "manual"               # auto | manual
    language_detected: bool = False
    speech_segments: List[Dict[str, str]] = []  # [{"language","text"}] spoken one after another (multi-language prompts)
    turns: List[Dict[str, Any]] = []            # CR#2: the conversation so far, oldest first (last 50): {seq, role, text, language, created_at}
    photo_count: int = 0                        # S-13 camera: photos attached to this conversation so far

# Telephony IVR Schemas
class TelephonyInboundRequest(BaseModel):
    call_sid: str
    caller_number: str
    called_number: str
    channel: str = "TELEPHONY"

class TelephonyEventRequest(BaseModel):
    call_sid: str
    event: str # ring, answered, completed, hung_up
    duration_seconds: Optional[int] = None

class TelephonyRecordingRequest(BaseModel):
    call_sid: str
    recording_url: str
    duration_seconds: int

class TelephonyTranscriptRequest(BaseModel):
    call_sid: str
    transcript: str
    confidence: Optional[float] = 0.95

# Admin & Analytics Schemas
class DepartmentWorkload(BaseModel):
    department_id: str
    department_name: str
    total_assigned: int
    in_progress: int
    resolved: int
    sla_breaches: int

class VillageHotspot(BaseModel):
    village_id: str
    village_name: str
    total_complaints: int
    open_complaints: int
    lat: Optional[float] = None
    lng: Optional[float] = None
    top_category: str

class EmployeePerformance(BaseModel):
    employee_id: str
    employee_name: str
    department_name: Optional[str] = None
    open_assigned: int
    resolved: int
    overdue: int

class TrendPoint(BaseModel):
    date: str
    count: int

class AdminAnalyticsOut(BaseModel):
    total_complaints: int
    pending: int
    in_progress: int
    resolved: int
    closed: int
    overdue_sla: int
    category_distribution: Dict[str, int]
    village_distribution: Dict[str, int] = {}
    department_workloads: List[DepartmentWorkload]
    village_hotspots: List[VillageHotspot]
    recent_complaints: List[ComplaintOut]
    manual_review_pending: int = 0
    audio_failures: int = 0
    sla_compliance_percent: Optional[float] = None
    employee_performance: List[EmployeePerformance] = []
    trend_14d: List[TrendPoint] = []
    average_feedback: Optional[float] = None
    suggested_duplicates: int = 0

class RoutingRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    category: str
    department_id: str
    department_name: Optional[str] = None
    default_priority: str
    default_sla_hours: int
    auto_assign: bool
    is_active: bool

class RoutingRuleUpdate(BaseModel):
    department_id: Optional[str] = None
    default_priority: Optional[str] = None
    default_sla_hours: Optional[int] = None
    auto_assign: Optional[bool] = None
    is_active: Optional[bool] = None

