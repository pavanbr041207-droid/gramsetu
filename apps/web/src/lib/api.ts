import {
  Complaint, ConversationSession, AdminAnalytics, Village, Department, RoutingRule, AuthSession,
  PublicPanchayat, PublicComplaint, CitizenComplaint, RegistryRow, Notice, DuplicatePair, AdminEmployee,
  AdminCategory, AdminPanchayat,
} from './types';

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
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
    throw new ApiError('NETWORK', 0);
  }
  if (res.status === 401 && auth) clearSession();
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === 'string' ? body.detail : Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join('; ') : `Request failed (${res.status})`;
    throw new ApiError(detail, res.status);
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

export const createSession = (language: string, villageCode?: string, channel = 'WEB_VOICE') =>
  request<ConversationSession>('/conversation/session', post({ language, village_code: villageCode, channel }));

export async function uploadAudio(p: {
  sessionToken: string; blob: Blob; durationSeconds: number; clientUploadId: string; consent: boolean;
}): Promise<ConversationSession> {
  const fd = new FormData();
  fd.append('session_token', p.sessionToken);
  fd.append('consent', String(p.consent));
  fd.append('duration_seconds', String(Math.round(p.durationSeconds * 10) / 10));
  fd.append('client_upload_id', p.clientUploadId);
  fd.append('file', p.blob, `complaint.${p.blob.type.includes('ogg') ? 'ogg' : p.blob.type.includes('mp4') ? 'm4a' : 'webm'}`);
  return request<ConversationSession>('/conversation/audio', { method: 'POST', body: fd });
}

export const retryTranscription = (sessionToken: string) => request<ConversationSession>('/conversation/audio/retry', post({ session_token: sessionToken }));
export const sendText = (sessionToken: string, text: string) => request<ConversationSession>('/conversation/message', post({ session_token: sessionToken, user_speech_text: text }));
export const submitClarification = (sessionToken: string, field: string, value: string) =>
  request<ConversationSession>('/conversation/clarify', post({ session_token: sessionToken, field_name: field, value }));
export const editDescription = (sessionToken: string, description: string) => request<ConversationSession>('/conversation/edit', post({ session_token: sessionToken, description }));
export const changeSessionLanguage = (sessionToken: string, language: string) => request<ConversationSession>('/conversation/language', post({ session_token: sessionToken, language }));
export const confirmComplaint = (sessionToken: string, name?: string, phone?: string) =>
  request<ConversationSession>('/conversation/confirm', post({ session_token: sessionToken, citizen_name: name, citizen_phone: phone }));
export const submitForReview = (sessionToken: string, name?: string, phone?: string) =>
  request<ConversationSession>('/conversation/submit-for-review', post({ session_token: sessionToken, citizen_name: name, citizen_phone: phone }));
export const rerecord = (sessionToken: string) => request<ConversationSession>('/conversation/rerecord', post({ session_token: sessionToken }));
export const cancelSession = (sessionToken: string) => request<ConversationSession>('/conversation/cancel', post({ session_token: sessionToken }));
export const serverTts = (sessionToken: string, text: string) =>
  request<{ provider: string; audio_base64?: string; mime_type?: string }>('/conversation/tts', post({ session_token: sessionToken, user_speech_text: text }));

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
export interface IVRStepResult { step: string; system_speech: string; twiml_xml?: string; ticket_id?: string }
export async function simulateIVRStep(step: { call_sid: string; action: string; user_speech_input?: string; caller_phone?: string }) {
  return request<IVRStepResult>('/telephony/simulate-call', post(step));
}
