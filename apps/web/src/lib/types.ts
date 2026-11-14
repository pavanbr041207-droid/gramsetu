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
  | 'SYSTEM_ADMIN';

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
  citizen_phone: string;
  channel: string;
  category: ComplaintCategory;
  clean_description: string;
  original_transcript?: string;
  language: string;
  village_id: string;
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
}

export interface PublicComplaint {
  ticket_id: string; status: ComplaintStatus; category: string; village_name?: string;
  created_at: string; updated_at: string; sla_deadline?: string; overdue: boolean;
  timeline: { event_type: string; new_status?: string; created_at: string }[];
}
export interface CitizenComplaint extends PublicComplaint {
  clean_description: string; landmark?: string; department_name?: string; resolution_notes?: string;
  can_reopen: boolean; feedback_rating?: number;
}
export interface RegistryRow { ticket_id: string; category: string; village_name?: string; status: string; created_at: string }
export interface Notice { id: string; title: string; message: string; complaint_id?: string; kind?: string; is_read: boolean; created_at: string }
export interface DuplicatePair {
  id: string; score: number; status: string;
  a: { id: string; ticket_id: string; description: string; landmark?: string; village?: string };
  b: { id: string; ticket_id: string; description: string; landmark?: string; village?: string };
}
export interface AdminEmployee extends Employee { open_complaints: number }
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
  village_id: string;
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
}
