import {
  Complaint, ConversationSession, AdminAnalytics, Village, Department, RoutingRule, AuthSession,
  PublicPanchayat, PublicComplaint, CitizenComplaint, RegistryRow, Notice, DuplicatePair, AdminEmployee,
  AdminCategory, AdminPanchayat, AdminDepartment, BlockedWord,
  Theme, AdminTheme, ThemeSave, ThemeHistoryItem, CaptureConfig, VoiceList, VoicePreview, SessionPhotoResult, IVRRecordingReply,
  CitizenAppointment, Appointment, CardCount, CardItems, DepartmentReport, EmployeeFormOptions, EmployeeCreate, TalukOfficerCreate,
  TalukSummary, TalukTree, Diagnostics, MessageRecord, HierarchyLevel, ComplaintTranslation,
} from './types';

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';

export class ApiError extends Error {
  status: number;
  code: string;                      // stable error code from the backend, e.g. LOGIN_INVALID (HTTP_<status> when none was sent)
  params: Record<string, unknown>;   // e.g. { retry_after_seconds: 30 }
  constructor(message: string, status: number, code?: string, params?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code ?? (status === 0 ? 'NETWORK' : `HTTP_${status}`);
    this.params = params ?? {};
  }
}

function token(): string | null {
  return typeof window !== 'undefined' ? sessionStorage.getItem('gramsetu_token') : null;
}

export function getStoredUser(): AuthSession | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem('gramsetu_user');
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

export function clearSession() {
  if (typeof window === 'undefined') return;
  sessionStorage.removeItem('gramsetu_token');
  sessionStorage.removeItem('gramsetu_user');
}

async function request<T>(path: string, init: RequestInit = {}, auth = false): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  if (!(init.body instanceof FormData) && init.body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && token()) headers.Authorization = `Bearer ${token()}`;
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError('NETWORK', 0, 'NETWORK');
  }
  if (res.status === 401 && auth) clearSession();
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === 'string' ? body.detail : Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join('; ') : `Request failed (${res.status})`;
    const code = typeof body.code === 'string' ? body.code : undefined;
    const params = body.params && typeof body.params === 'object' ? (body.params as Record<string, unknown>) : undefined;
    throw new ApiError(detail, res.status, code, params);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

const post = (body: unknown) => ({ method: 'POST', body: JSON.stringify(body) });

// ------------------------------------------------------------ public / citizen
export const getPanchayat = (villageCode?: string) =>
  request<PublicPanchayat>(`/panchayat/public${villageCode ? `?village_code=${encodeURIComponent(villageCode)}` : ''}`);
export const leaderPhotoUrl = (id: string) => `${API_BASE}/panchayat/${id}/leader-photo`;
export const logoUrl = (id: string) => `${API_BASE}/panchayat/${id}/logo`;

export const createSession = (language: string, villageCode?: string, channel = 'WEB_VOICE', languageHint?: string, lockLanguage?: boolean) =>
  request<ConversationSession>('/conversation/session', post({ language, village_code: villageCode, channel, language_hint: languageHint, ...(lockLanguage ? { lock_language: true } : {}) }));

export async function uploadAudio(p: {
  sessionToken: string; blob: Blob; durationSeconds: number; clientUploadId: string; consent: boolean;
  speechDetected?: boolean; voicedMs?: number;
}): Promise<ConversationSession> {
  const fd = new FormData();
  fd.append('session_token', p.sessionToken);
  fd.append('consent', String(p.consent));
  fd.append('duration_seconds', String(Math.round(p.durationSeconds * 10) / 10));
  fd.append('client_upload_id', p.clientUploadId);
  if (p.speechDetected !== undefined) fd.append('speech_detected', String(p.speechDetected));
  if (p.voicedMs !== undefined) fd.append('voiced_ms', String(p.voicedMs));
  fd.append('file', p.blob, `complaint.${p.blob.type.includes('ogg') ? 'ogg' : p.blob.type.includes('mp4') ? 'm4a' : 'webm'}`);
  return request<ConversationSession>('/conversation/audio', { method: 'POST', body: fd });
}

export const retryTranscription = (sessionToken: string) => request<ConversationSession>('/conversation/audio/retry', post({ session_token: sessionToken }));
export const sendText = (sessionToken: string, text: string) => request<ConversationSession>('/conversation/message', post({ session_token: sessionToken, user_speech_text: text }));
export const submitClarification = (sessionToken: string, field: string, value: string) =>
  request<ConversationSession>('/conversation/clarify', post({ session_token: sessionToken, field_name: field, value }));
export const editField = (sessionToken: string, field: 'description' | 'village' | 'landmark' | 'name' | 'phone') =>
  request<ConversationSession>('/conversation/edit-field', post({ session_token: sessionToken, field }));
export const editDescription = (sessionToken: string, description: string) => request<ConversationSession>('/conversation/edit', post({ session_token: sessionToken, description }));
export const changeSessionLanguage = (sessionToken: string, language: string) => request<ConversationSession>('/conversation/language', post({ session_token: sessionToken, language }));
export const confirmComplaint = (sessionToken: string, name?: string, phone?: string) =>
  request<ConversationSession>('/conversation/confirm', post({ session_token: sessionToken, citizen_name: name, citizen_phone: phone }));
export const submitForReview = (sessionToken: string, name?: string, phone?: string) =>
  request<ConversationSession>('/conversation/submit-for-review', post({ session_token: sessionToken, citizen_name: name, citizen_phone: phone }));
export const rerecord = (sessionToken: string) => request<ConversationSession>('/conversation/rerecord', post({ session_token: sessionToken }));
export const cancelSession = (sessionToken: string) => request<ConversationSession>('/conversation/cancel', post({ session_token: sessionToken }));
export const serverTts = (sessionToken: string, text: string, language?: string) =>
  request<{ provider: string; audio_base64?: string; mime_type?: string }>('/conversation/tts', post({ session_token: sessionToken, text, language }));

export const trackPublic = (ticket: string) => request<PublicComplaint>(`/public/track/${encodeURIComponent(ticket.trim().toUpperCase())}`);
export const trackOwner = (ticket: string, last4: string) =>
  request<CitizenComplaint>(`/public/track/${encodeURIComponent(ticket.trim().toUpperCase())}/verify`, post({ phone_last4: last4 }));
export const sendFeedback = (ticket: string, last4: string, rating: number, text?: string) =>
  request<{ ok: boolean }>(`/public/track/${encodeURIComponent(ticket)}/feedback`, post({ phone_last4: last4, rating, text }));
export const reopenTicket = (ticket: string, last4: string, reason: string) =>
  request<{ ok: boolean; status: string }>(`/public/track/${encodeURIComponent(ticket)}/reopen`, post({ phone_last4: last4, reason }));
export const getRegistry = (villageId?: string, status?: string) => {
  const q = new URLSearchParams();
  if (villageId) q.append('village_id', villageId);
  if (status) q.append('status', status);
  return request<RegistryRow[]>(`/public/registry${q.toString() ? `?${q}` : ''}`);
};

// ------------------------------------------------------------ officials
export async function loginOfficial(identifier: string, password: string): Promise<AuthSession> {
  const data = await request<AuthSession>('/auth/login', post({ identifier, password }));
  sessionStorage.setItem('gramsetu_token', data.access_token);
  sessionStorage.setItem('gramsetu_user', JSON.stringify(data));
  return data;
}
export async function logoutOfficial() {
  try { await request<void>('/auth/logout', { method: 'POST' }, true); } catch { /* token may already be invalid */ }
  clearSession();
}
export const changePassword = (current_password: string, new_password: string) => request<void>('/auth/change-password', post({ current_password, new_password }), true);

export const listComplaints = (f: { status?: string; needs_review?: boolean; village_id?: string; category?: string; is_overdue?: boolean } = {}) => {
  const q = new URLSearchParams();
  Object.entries(f).forEach(([k, v]) => { if (v !== undefined && v !== '') q.append(k, String(v)); });
  return request<Complaint[]>(`/complaints${q.toString() ? `?${q}` : ''}`, {}, true);
};
export const getComplaint = (id: string) => request<Complaint>(`/complaints/${encodeURIComponent(id)}`, {}, true);
export const updateComplaintStatus = (id: string, newStatus: string, notes?: string, resolutionNotes?: string, evidenceUrls?: string[]) =>
  request<Complaint>(`/complaints/${id}/status`, { method: 'PATCH', body: JSON.stringify({ new_status: newStatus, notes, resolution_notes: resolutionNotes, evidence_urls: evidenceUrls }) }, true);
export const assignComplaint = (id: string, departmentId?: string, employeeId?: string, notes?: string) =>
  request<Complaint>(`/complaints/${id}/assign`, post({ department_id: departmentId, employee_id: employeeId, notes }), true);
export const reviewComplaint = (id: string, body: { category: string; clean_description: string; village_id?: string; ward_id?: string; landmark?: string; transcript_verified?: string; notes: string }) =>
  request<Complaint>(`/complaints/${id}/review`, post(body), true);
export const addWorkNote = (id: string, notes: string) => request<Complaint>(`/employee/tickets/${id}/work-note`, post({ notes }), true);
export const getAssignmentHistory = (id: string) =>
  request<{ assignments: { by?: string; reason?: string; at: string }[]; escalations: { level: number; to_role: string; reason?: string; at: string }[] }>(`/complaints/${id}/assignment-history`, {}, true);
export const listDuplicates = () => request<DuplicatePair[]>('/complaints/duplicates', {}, true);
export const linkDuplicate = (id: string) => request<unknown>(`/complaints/duplicates/${id}/link`, { method: 'POST' }, true);
export const dismissDuplicate = (id: string) => request<unknown>(`/complaints/duplicates/${id}/dismiss`, { method: 'POST' }, true);
export const listNotifications = () => request<Notice[]>('/employee/notifications', {}, true);
export const markNotificationRead = (id: string) => request<void>(`/employee/notifications/${id}/read`, { method: 'POST' }, true);

export async function fetchAudioBlob(audioId: string): Promise<Blob> {
  const res = await fetch(`${API_BASE}/audio/${audioId}/stream`, { headers: { Authorization: `Bearer ${token() ?? ''}` } });
  if (!res.ok) throw new ApiError(res.status === 410 ? 'Recording deleted under retention policy' : res.status === 403 ? 'Not authorised for this recording' : 'Recording unavailable', res.status);
  return res.blob();
}
export const saveVerifiedTranscript = (audioId: string, transcript_verified: string) =>
  request<unknown>(`/audio/${audioId}/verified-transcript`, { method: 'PUT', body: JSON.stringify({ transcript_verified }) }, true);
export const retranscribeAudio = (audioId: string) => request<{ transcription_status: string; transcript_original?: string; error?: string }>(`/audio/${audioId}/retranscribe`, { method: 'POST' }, true);

export async function uploadEvidence(file: File): Promise<{ file_url: string }> {
  const fd = new FormData();
  fd.append('file', file);
  return request<{ file_url: string }>('/attachments/evidence', { method: 'POST', body: fd }, true);
}
export async function fetchEvidenceBlobUrl(fileUrl: string): Promise<string> {
  const res = await fetch(`${API_BASE.replace(/\/api\/v1$/, '')}${fileUrl}`, { headers: { Authorization: `Bearer ${token() ?? ''}` } });
  if (!res.ok) throw new ApiError('Evidence unavailable', res.status);
  return URL.createObjectURL(await res.blob());
}

// ------------------------------------------------------------ administration
export const getAnalytics = () => request<AdminAnalytics>('/admin/analytics', {}, true);
export const listVillages = () => request<Village[]>('/admin/villages', {}, true);
export const listDepartments = () => request<Department[]>('/admin/departments', {}, true);
export const listAdminDepartments = () => request<AdminDepartment[]>('/admin/departments', {}, true);
export const updateDepartment = (id: string, b: Partial<AdminDepartment>) => request<unknown>(`/admin/departments/${id}`, { method: 'PATCH', body: JSON.stringify(b) }, true);
export const listBlockedWords = () => request<BlockedWord[]>('/admin/blocked-words', {}, true);
export const addBlockedWord = (word: string, language: string) => request<{ id: string }>('/admin/blocked-words', post({ word, language }), true);
export const deleteBlockedWord = (id: string) => request<void>(`/admin/blocked-words/${id}`, { method: 'DELETE' }, true);
export const listEmployees = () => request<AdminEmployee[]>('/admin/employees', {}, true);
export const listRoutingRules = () => request<RoutingRule[]>('/admin/routing-rules', {}, true);
export const updateRoutingRule = (id: string, updates: Partial<RoutingRule>) => request<RoutingRule>(`/admin/routing-rules/${id}`, { method: 'PATCH', body: JSON.stringify(updates) }, true);
export const listAdminCategories = () => request<AdminCategory[]>('/admin/categories', {}, true);
export const createCategory = (b: Partial<AdminCategory>) => request<{ id: string }>('/admin/categories', post(b), true);
export const updateCategory = (id: string, b: Partial<AdminCategory>) => request<unknown>(`/admin/categories/${id}`, { method: 'PATCH', body: JSON.stringify(b) }, true);
export const listAdminPanchayats = () => request<AdminPanchayat[]>('/admin/panchayats', {}, true);
export const updatePanchayat = (id: string, b: Partial<AdminPanchayat>) => request<unknown>(`/admin/panchayats/${id}`, { method: 'PUT', body: JSON.stringify(b) }, true);
export const createPanchayat = (b: Partial<AdminPanchayat>) => request<{ id: string }>('/admin/panchayats', post(b), true);
export async function uploadPanchayatImage(id: string, kind: 'leader-photo' | 'logo', file: File) {
  const fd = new FormData();
  fd.append('file', file);
  return request<unknown>(`/admin/panchayats/${id}/${kind}`, { method: 'POST', body: fd }, true);
}
export const createVillage = (b: { name: string; code: string; name_kn?: string; name_hi?: string; gram_panchayat_id?: string }) => request<{ id: string }>('/admin/villages', post(b), true);
export const addWard = (villageId: string, ward_number: number, ward_name: string) => request<{ id: string }>(`/admin/villages/${villageId}/wards`, post({ ward_number, ward_name }), true);
export const runSlaNow = () => request<unknown>('/admin/sla/run', { method: 'POST' }, true);

// IVR simulator (development only; disabled in production without a webhook secret)
export interface IVRStepResult { step: string; system_speech: string; twiml_xml?: string; ticket_id?: string; speech_segments?: { language: string; text: string }[]; recording_notice?: string; session_token?: string }
export async function simulateIVRStep(step: { call_sid: string; action: string; user_speech_input?: string; caller_phone?: string }) {
  return request<IVRStepResult>('/telephony/simulate-call', post(step));
}

// ------------------------------------------------------------ appearance (public read, admin edit)
export const getThemePublic = () => request<Theme>('/theme/public', { cache: 'no-cache' });   // the browser handles ETag / If-None-Match itself
export const getAdminTheme = () => request<AdminTheme>('/admin/theme', {}, true);
export const saveTheme = (body: ThemeSave) => request<AdminTheme>('/admin/theme', { method: 'PUT', body: JSON.stringify(body) }, true);
export const resetTheme = () => request<AdminTheme>('/admin/theme/reset', { method: 'POST' }, true);
export const getThemeHistory = () => request<ThemeHistoryItem[]>('/admin/theme/history', {}, true);

// ------------------------------------------------------------ capture config, finish check, photos
export const getCaptureConfig = () => request<CaptureConfig>('/conversation/capture-config');
export async function finishCheck(sessionToken: string, clip: Blob): Promise<{ finish: boolean; checked: boolean }> {
  const fd = new FormData();
  fd.append('session_token', sessionToken);
  fd.append('file', clip, `tail.${clip.type.includes('ogg') ? 'ogg' : clip.type.includes('mp4') ? 'm4a' : 'webm'}`);
  return request<{ finish: boolean; checked: boolean }>('/conversation/finish-check', { method: 'POST', body: fd });
}
export async function addSessionPhoto(sessionToken: string, file: Blob, consent: true): Promise<SessionPhotoResult> {
  const fd = new FormData();
  fd.append('session_token', sessionToken);
  fd.append('consent', String(consent));
  fd.append('file', file, 'photo.jpg');
  return request<SessionPhotoResult>('/conversation/photo', { method: 'POST', body: fd });
}
export const removeSessionPhoto = (sessionToken: string, photoId: string) =>
  request<{ count: number }>(`/conversation/photo/${encodeURIComponent(photoId)}?session_token=${encodeURIComponent(sessionToken)}`, { method: 'DELETE' });

// ------------------------------------------------------------ admin: assistant voice
export const getVoices = () => request<VoiceList>('/admin/voices', {}, true);
export const previewVoice = (voice: string, lang: string) => request<VoicePreview>(`/admin/voices/preview?voice=${encodeURIComponent(voice)}&lang=${encodeURIComponent(lang)}`, {}, true);
export const setVoice = (voice: string) => request<VoiceList>('/admin/voice', { method: 'PUT', body: JSON.stringify({ voice }) }, true);

// ------------------------------------------------------------ IVR simulator: recording upload (same pipeline as the web recording)
export async function uploadIvrRecording(callSid: string, file: Blob, durationSeconds?: number): Promise<IVRRecordingReply> {
  const fd = new FormData();
  fd.append('call_sid', callSid);
  if (durationSeconds !== undefined) fd.append('duration_seconds', String(Math.round(durationSeconds * 10) / 10));
  fd.append('file', file, `call.${file.type.includes('ogg') ? 'ogg' : file.type.includes('mp4') ? 'm4a' : 'webm'}`);
  return request<IVRRecordingReply>('/telephony/recording-upload', { method: 'POST', body: fd });
}

// ------------------------------------------------------------ citizen: officer, appointments, photo on a registered complaint
const tk = (ticket: string) => encodeURIComponent(ticket.trim().toUpperCase());
export const bookAppointment = (ticket: string, last4: string, purpose: string, preferredDate?: string) =>
  request<CitizenAppointment>(`/public/track/${tk(ticket)}/appointments`, post({ phone_last4: last4, purpose, ...(preferredDate ? { preferred_date: preferredDate } : {}) }));
export const listMyAppointments = (ticket: string, last4: string) =>
  request<CitizenAppointment[]>(`/public/track/${tk(ticket)}/appointments/list`, post({ phone_last4: last4 }));
export async function addTrackPhoto(ticket: string, last4: string, file: Blob, consent: true): Promise<{ ok: boolean }> {
  const fd = new FormData();
  fd.append('phone_last4', last4); fd.append('consent', String(consent)); fd.append('file', file, 'photo.jpg');
  return request<{ ok: boolean }>(`/public/track/${tk(ticket)}/photo`, { method: 'POST', body: fd });
}
export const getHierarchy = () => request<HierarchyLevel[]>('/panchayat/hierarchy');

// ------------------------------------------------------------ officials: complaints search, translation, appointments
export const listComplaintsFiltered = (f: { status?: string; search?: string; priority?: string; escalated?: boolean; needs_review?: boolean } = {}) => {
  const q = new URLSearchParams();
  Object.entries(f).forEach(([k, v]) => { if (v !== undefined && v !== '' && v !== false) q.append(k, String(v)); });
  return request<Complaint[]>(`/complaints${q.toString() ? `?${q}` : ''}`, {}, true);
};
export const translateComplaint = (id: string, lang: 'kn' | 'hi' | 'en') => request<ComplaintTranslation>(`/complaints/${encodeURIComponent(id)}/translation?lang=${lang}`, {}, true);
export const listAppointments = (date?: string, status?: string) => {
  const q = new URLSearchParams(); if (date) q.append('date', date); if (status) q.append('status', status);
  return request<Appointment[]>(`/appointments${q.toString() ? `?${q}` : ''}`, {}, true);
};
export const listAppointmentDesk = () => request<Appointment[]>('/appointments/admin-desk', {}, true);
export const appointmentAction = (id: string, action: 'confirm' | 'complete' | 'cancel', note?: string) =>
  request<Appointment>(`/appointments/${encodeURIComponent(id)}/${action}`, post(action === 'cancel' ? { note } : {}), true);
export const forwardAppointment = (id: string, reason: string) => request<Appointment>(`/appointments/${encodeURIComponent(id)}/forward`, post({ reason }), true);
export const assignAppointment = (id: string, employeeId: string, note?: string) => request<Appointment>(`/appointments/${encodeURIComponent(id)}/assign`, post({ employee_id: employeeId, note }), true);

// ------------------------------------------------------------ admin: cards, reports, team, messages, system
export const getAnalyticsCards = () => request<CardCount[]>('/admin/analytics/cards', {}, true);
export const getCardItems = (key: string, limit = 50, offset = 0) => request<CardItems>(`/admin/analytics/cards/${encodeURIComponent(key)}?limit=${limit}&offset=${offset}`, {}, true);
export const getDepartmentReports = () => request<DepartmentReport[]>('/admin/reports/departments', {}, true);
export const getEmployeeFormOptions = () => request<EmployeeFormOptions>('/admin/employee-form-options', {}, true);
export const createEmployee = (body: EmployeeCreate) => request<unknown>('/admin/employees', post(body), true);
export const createTalukOfficer = (body: TalukOfficerCreate) => request<unknown>('/admin/taluk-officers', post(body), true);
export const setUserActive = (userId: string, isActive: boolean) => request<unknown>(`/admin/users/${encodeURIComponent(userId)}/active`, post({ is_active: isActive }), true);
export const resetUserPassword = (userId: string, newPassword: string) => request<unknown>(`/admin/users/${encodeURIComponent(userId)}/reset-password`, post({ new_password: newPassword }), true);
export const getDiagnostics = () => request<Diagnostics>('/admin/diagnostics', {}, true);
export const listMessages = (status?: string) => request<MessageRecord[]>(`/admin/notifications${status ? `?status=${encodeURIComponent(status)}` : ''}`, {}, true);
export const retryFailedMessages = () => request<unknown>('/admin/notifications/retry-failed', { method: 'POST' }, true);
export const purgeExpiredPhotos = () => request<unknown>('/admin/photos/purge-expired', { method: 'POST' }, true);
export const purgeExpiredAudio = () => request<unknown>('/admin/audio/purge-expired', { method: 'POST' }, true);
export const deletePanchayatImage = (id: string, kind: 'leader-photo' | 'logo') => request<unknown>(`/admin/panchayats/${encodeURIComponent(id)}/${kind}`, { method: 'DELETE' }, true);
export const getTalukNames = () => request<string[]>('/taluk/names', {}, true);
export const getTalukSummary = (taluk?: string) => request<TalukSummary>(`/taluk/summary${taluk ? `?taluk=${encodeURIComponent(taluk)}` : ''}`, {}, true);
export const getTalukTree = (taluk?: string) => request<TalukTree>(`/taluk/tree${taluk ? `?taluk=${encodeURIComponent(taluk)}` : ''}`, {}, true);
