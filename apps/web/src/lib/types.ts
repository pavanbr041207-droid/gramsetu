export type ComplaintStatus =
  | 'SUBMITTED'
  | 'PENDING_VERIFICATION'
  | 'REGISTERED'
  | 'ACKNOWLEDGED'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'WAITING_FOR_CITIZEN'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED';

export type ComplaintCategory = string; // configurable by the administrator

export type UserRole =
  | 'CITIZEN'
  | 'EMPLOYEE'
  | 'SUPERVISOR'
  | 'PANCHAYAT_ADMIN'
  | 'SYSTEM_ADMIN' | 'TALUK_OFFICER';

export type ConversationState =
  | 'IDLE'
  | 'LISTENING'
  | 'TRANSCRIBING'
  | 'UNDERSTANDING'
  | 'ASKING_CLARIFICATION'
  | 'REVIEW'
  | 'CONFIRMATION'
  | 'SUBMITTING'
  | 'TRANSCRIPTION_FAILED'
  | 'SUCCESS'
  | 'CANCELLED'
  | 'TRACKING';

export interface Ward {
  id: string;
  ward_number: number;
  ward_name: string;
}

export interface Village {
  id: string;
  name: string;
  code: string;
  taluk: string;
  district: string;
  state: string;
  pin_code: string;
  center_lat?: number;
  center_lng?: number;
  wards: Ward[];
}

export interface Department {
  id: string;
  name: string;
  code: string;
  description?: string;
  contact_email?: string;
  is_active: boolean;
}

export interface Employee {
  id: string;
  user_id: string;
  department_id: string;
  village_id?: string;
  designation: string;
  employee_code: string;
  is_available: boolean;
  full_name?: string;
  department_name?: string;
}

export interface ComplaintEvent {
  id: string;
  complaint_id: string;
  actor_id?: string;
  actor_role: string;
  actor_name: string;
  event_type: string;
  old_status?: string;
  new_status?: string;
  notes?: string;
  created_at: string;
}

export interface Attachment {
  id: string;
  complaint_id: string;
  file_name: string;
  file_url: string;
  file_type: string;
  file_size: number;
  attachment_type: string;
  created_at: string;
}

export interface Complaint {
  id: string;
  ticket_id: string;
  citizen_name: string;
  citizen_phone?: string | null;
  channel: string;
  category: ComplaintCategory;
  clean_description: string;
  original_transcript?: string;
  language: string;
  village_id?: string | null;
  village_name?: string;
  ward_id?: string;
  ward_name?: string;
  landmark?: string;
  latitude?: number;
  longitude?: number;
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  status: ComplaintStatus;
  assigned_department_id?: string;
  department_name?: string;
  assigned_employee_id?: string;
  employee_name?: string;
  sla_hours: number;
  sla_deadline?: string;
  is_escalated: boolean;
  escalation_reason?: string;
  resolution_notes?: string;
  resolved_at?: string;
  closed_at?: string;
  created_at: string;
  updated_at: string;
  events: ComplaintEvent[];
  attachments: Attachment[];
  needs_review?: boolean;
  review_reason?: string;
  ai_summary?: string;
  ai_confidence?: number;
  summary_translation_en?: string;
  escalation_level?: number;
  feedback_rating?: number;
  feedback_text?: string;
  audio?: AudioMeta | null;
  audio_clips?: AudioMeta[];
}

export interface AudioMeta {
  id: string;
  mime_type: string;
  size_bytes: number;
  duration_seconds?: number;
  language?: string;
  detected_language?: string;
  recorded_at?: string;
  transcription_status: 'PENDING' | 'PROCESSING' | 'SUCCEEDED' | 'FAILED' | 'EMPTY';
  processing_status: string;
  transcript_original?: string;
  transcript_verified?: string;
  transcript_error?: string;
  deleted: boolean;
  sequence?: number | null;
  is_primary?: boolean;
  purpose?: string | null;
}

export interface ConversationSession {
  id: string;
  session_token: string;
  channel: string;
  current_state: ConversationState;
  language: string;
  collected_data: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  missing_fields: string[];
  clarification_prompt?: string;
  confidence_score: number;
  complaint_id?: string;
  ticket_id?: string;
  tts_audio_url?: string;
  system_response?: string;
  audio_id?: string;
  transcription_status?: string;
  transcript?: string;
  needs_review: boolean;
  allowed_actions: string[];
  language_mode?: 'auto' | 'manual';
  language_detected?: boolean;
  speech_segments?: { language: string; text: string }[];
  turns?: ConversationTurn[];   // ordered conversation, oldest first, last 50
  photo_count?: number;
}

export interface PublicWard { id: string; ward_number: number; ward_name: string }
export interface PublicVillage { id: string; code: string; name: string; name_kn?: string; name_hi?: string; wards: PublicWard[] }
export interface PublicCategory { code: string; name_en: string; name_kn?: string; name_hi?: string }
export interface PublicPanchayat {
  configured: boolean;
  id?: string;
  name?: string; name_kn?: string; name_hi?: string;
  district?: string; taluk?: string; state?: string;
  leader_name?: string; leader_designation?: string;
  has_leader_photo: boolean; has_logo: boolean;
  contact_phone?: string; contact_email?: string; office_address?: string;
  languages: string[];
  selected_village?: PublicVillage | null;
  villages: PublicVillage[];
  categories: PublicCategory[];
  stt_available: boolean;
  ai_available: boolean;
  theme?: Theme | null;   // admin-controlled appearance (same object as GET /theme/public)
}

export interface PublicComplaint {
  ticket_id: string; status: ComplaintStatus; category: string; village_name?: string;
  created_at: string; updated_at: string; sla_deadline?: string; overdue: boolean;
  timeline: { event_type: string; new_status?: string; created_at: string }[];
}
export interface CitizenComplaint extends PublicComplaint {
  clean_description: string; landmark?: string; department_name?: string; resolution_notes?: string;
  can_reopen: boolean; feedback_rating?: number;
  officer_name?: string | null; officer_designation?: string | null; officer_phone?: string | null;   // null until assigned
}
export interface RegistryRow { ticket_id: string; category: string; village_name?: string; status: string; created_at: string }
export interface Notice { id: string; title: string; message: string; complaint_id?: string; kind?: string; is_read: boolean; created_at: string }
export interface DuplicatePair {
  id: string; score: number; status: string;
  a: { id: string; ticket_id: string; description: string; landmark?: string; village?: string };
  b: { id: string; ticket_id: string; description: string; landmark?: string; village?: string };
}
export interface AdminEmployee extends Employee { open_complaints: number }
export interface AdminDepartment { id: string; name: string; code: string; description?: string; is_active: boolean; name_kn?: string; name_hi?: string; responsibilities?: string }
export interface BlockedWord { id: string; word: string; language: string; is_active: boolean }
export interface AdminCategory { id: string; code: string; name_en: string; name_kn?: string; name_hi?: string; description?: string; sort_order: number; is_active: boolean }
export interface AdminPanchayat {
  id: string; code: string; name: string; name_kn?: string; name_hi?: string; district?: string; taluk?: string; state?: string;
  leader_name?: string; leader_designation?: string; has_leader_photo: boolean; has_logo: boolean;
  contact_phone?: string; contact_email?: string; office_address?: string; available_languages: string[]; is_active: boolean;
}

export interface DepartmentWorkload {
  department_id: string;
  department_name: string;
  total_assigned: number;
  in_progress: number;
  resolved: number;
  sla_breaches: number;
}

export interface VillageHotspot {
  village_id?: string | null;
  village_name: string;
  total_complaints: number;
  open_complaints: number;
  lat?: number;
  lng?: number;
  top_category: string;
}

export interface AdminAnalytics {
  total_complaints: number;
  pending: number;
  in_progress: number;
  resolved: number;
  closed: number;
  overdue_sla: number;
  category_distribution: Record<string, number>;
  department_workloads: DepartmentWorkload[];
  village_hotspots: VillageHotspot[];
  recent_complaints: Complaint[];
  village_distribution: Record<string, number>;
  manual_review_pending: number;
  audio_failures: number;
  sla_compliance_percent?: number | null;
  employee_performance: { employee_id: string; employee_name: string; department_name?: string; open_assigned: number; resolved: number; overdue: number }[];
  trend_14d: { date: string; count: number }[];
  average_feedback?: number | null;
  suggested_duplicates: number;
}

export interface RoutingRule {
  id: string;
  category: string;
  department_id: string;
  department_name?: string;
  default_priority: string;
  default_sla_hours: number;
  auto_assign: boolean;
  is_active: boolean;
}

export interface AuthSession {
  access_token: string;
  token_type: string;
  role: UserRole;
  user_id: string;
  full_name: string;
  username: string;
  department_id?: string;
  village_id?: string;
  must_change_password?: boolean;
  taluk?: string;   // set for TALUK_OFFICER
}

// ------------------------------------------------------------ appearance (admin-controlled), conversation turns, errors, capture, voices
export type ThemePreset = 'govt_saffron_green' | 'govt_blue' | 'earth' | 'high_contrast' | 'custom';
export interface Theme {
  preset: ThemePreset;
  color_primary: string; color_accent: string; color_background: string; color_surface: string; color_text: string; color_danger: string; // "#RRGGBB"
  font_scale: 100 | 112 | 125;
  corner_style: 'soft' | 'rounded' | 'sharp';
  home_layout: 'mic_center' | 'mic_with_leader';
  show_track_link: boolean; show_registry_link: boolean; show_ivr_link: boolean;
  headline_kn: string; headline_en: string; headline_hi: string;           // max 80
  subheadline_kn: string; subheadline_en: string; subheadline_hi: string;  // max 160
  banner_kn: string; banner_en: string; banner_hi: string;                 // max 200, "" = no banner
  footer_kn: string; footer_en: string; footer_hi: string;                 // max 160
  version: number;
  updated_at: string | null;
}
export interface AdminTheme extends Theme { updated_by: string | null }
export type ThemeSave = Omit<AdminTheme, 'updated_at' | 'updated_by'>;   // PUT body; colours needed only when preset === 'custom'
export interface ThemeHistoryItem { version: number; updated_at: string; updated_by: string | null; action: 'SAVE' | 'RESET'; changed_fields: string[] }

export interface ConversationTurn { seq: number; role: 'assistant' | 'citizen'; text: string; language: 'kn' | 'hi' | 'en'; created_at: string }

export interface ApiErrorBody { detail: string | unknown[]; code: string; params: Record<string, unknown> }

export interface CaptureConfig {
  silence_stop_seconds: number; max_recording_seconds: number; finish_words: Record<'kn' | 'hi' | 'en', string[]>;
  finish_check_max_bytes: number; detect_language: boolean; max_photos: number;
}
export interface VoiceOption { id: string; label: string; gender: 'male' | 'female' | 'unknown' }
export interface VoiceList { current: string; default: string; voices: VoiceOption[]; tts_provider: string; server_voice_active: boolean; note: string | null }
export interface VoicePreview { audio_base64: string; mime_type: string; voice: string; language: string; text: string }
export interface SessionPhotoResult { id: string; file_size: number; count: number }   // POST /conversation/photo; DELETE returns { count }
// POST /telephony/recording-upload: the same session object as a web turn, plus the provider XML
export interface IVRRecordingReply { call_sid: string; turn_result: ConversationSession; twiml_xml?: string }

// ------------------------------------------------------------ appointments, reports, taluk, system (S-06 to S-12)
export type AppointmentStatus = 'REQUESTED' | 'CONFIRMED' | 'COMPLETED' | 'CANCELLED' | 'FORWARDED' | string;
export interface CitizenAppointment { id: string; date: string; serial_number: number; status: AppointmentStatus; purpose: string; note?: string | null }
export interface Appointment extends CitizenAppointment {
  citizen_name?: string; citizen_phone?: string; complaint_id?: string | null; employee_id?: string | null;
  forwarded_reason?: string | null; admin_note?: string | null; created_at?: string | null;
}
export interface CardCount { key: string; label: string; count: number }
export interface CardItems { key: string; total: number; items: Complaint[] }
export interface DepartmentReport {
  department_id: string; department_name: string; employees: number; total: number; open: number; resolved_or_closed: number;
  overdue_now: number; average_resolution_hours: number | null; sla_compliance_percent: number | null;
  by_status: Record<string, number>; by_category: Record<string, number>;
}
export interface EmployeeFormOptions {
  roles: string[]; departments: { id: string; name: string; name_kn?: string; name_hi?: string }[];
  villages: { id: string; name: string; name_kn?: string; name_hi?: string }[]; password_rules: string;
}
export interface EmployeeCreate { username: string; full_name: string; phone: string; initial_password: string; department_id: string; village_id?: string; designation: string; employee_code: string; role: string }
export interface TalukOfficerCreate { username: string; full_name: string; phone: string; initial_password: string; taluk: string }
export interface TalukSummary {
  taluk: string; total: number; open: number; resolved_or_closed: number; overdue: number; needs_review: number;
  by_status: Record<string, number>; by_category: Record<string, number>; by_village: Record<string, number>;
  by_department: Record<string, { total: number; resolved: number }>; panchayats: { id: string; name: string; district?: string }[];
}
export interface TalukTree {
  taluk: string;
  panchayats: { gram_panchayat_id: string | null; name: string; name_kn?: string | null; total: number; open: number; overdue: number;
    villages: { id: string; name: string; total: number; open: number; overdue: number }[] }[];
}
export interface Diagnostics {
  messaging_provider: string; messaging_ready: boolean; notify_channels: string[] | string; redis_rate_limit: boolean; cookie_login: boolean;
  stt_provider: string; tts_provider: string; llm_provider: string; sarvam_key_set: boolean; ffmpeg_installed: boolean;
  sarvam_stt_model?: string; sarvam_llm_model?: string; last_24h_transcriptions: Record<string, number>;
  last_24h_errors: { error: string; count: number }[]; hints: string[];
}
export interface MessageRecord { id: string; channel: string; to: string; template_code: string; status: 'SENT' | 'FAILED' | 'NOT_SENT_NO_PROVIDER' | string; at: string | null }
export interface HierarchyLevel { level: 'STATE' | 'DISTRICT' | 'TALUK' | 'GRAM_PANCHAYAT' | 'GRAM_SETU' | string; name: string; name_kn?: string | null; name_hi?: string | null }
export interface ComplaintTranslation { description: string; transcript?: string | null; original_description: string; original_transcript?: string | null; cached: boolean; same_language: boolean; provider?: string }
