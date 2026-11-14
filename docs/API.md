# API reference

Generated from the running application's OpenAPI schema (79 operations). Interactive docs are at `/docs` in development and disabled in production.

**Auth column:** `public` = no login; `session` = needs the conversation `session_token` in the body/form; `official` = `Authorization: Bearer <token>` from `/auth/login` (role rules are listed in docs/SECURITY.md).

Base path: `/api/v1`.

## Other

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/` | public | Root |

## Administration & Configuration

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/admin/analytics` | official | Get Analytics |
| POST | `/admin/audio/purge-expired` | official | Purge Audio |
| GET | `/admin/categories` | official | List Categories |
| POST | `/admin/categories` | official | Create Category |
| PATCH | `/admin/categories/{cid}` | official | Update Category |
| GET | `/admin/departments` | official | List Departments |
| POST | `/admin/departments` | official | Create Department |
| PATCH | `/admin/departments/{did}` | official | Update Department |
| GET | `/admin/employees` | official | List Employees |
| POST | `/admin/employees` | official | Create Employee |
| PATCH | `/admin/employees/{eid}` | official | Update Employee |
| GET | `/admin/panchayats` | official | List Panchayats |
| POST | `/admin/panchayats` | official | Create Panchayat |
| PUT | `/admin/panchayats/{gp_id}` | official | Update Panchayat |
| POST | `/admin/panchayats/{gp_id}/leader-photo` | official | Upload Leader Photo |
| POST | `/admin/panchayats/{gp_id}/logo` | official | Upload Logo |
| GET | `/admin/routing-rules` | official | List Routing Rules |
| POST | `/admin/routing-rules` | official | Create Routing Rule |
| PATCH | `/admin/routing-rules/{id}` | official | Update Routing Rule |
| POST | `/admin/sla/run` | official | Trigger Sla |
| GET | `/admin/villages` | official | List Villages |
| POST | `/admin/villages` | official | Create Village |
| PATCH | `/admin/villages/{vid}` | official | Update Village |
| POST | `/admin/villages/{vid}/wards` | official | Add Ward |

## Photo evidence

| Method | Path | Auth | Summary |
|---|---|---|---|
| POST | `/attachments/citizen-photo` | session | Upload Citizen Photo |
| POST | `/attachments/evidence` | official | Upload Evidence |
| GET | `/attachments/files/{filename}` | official | Serve File |

## Original audio evidence (officials only)

| Method | Path | Auth | Summary |
|---|---|---|---|
| DELETE | `/audio/{audio_id}` | official | Delete Audio |
| GET | `/audio/{audio_id}/access-log` | official | Access Log |
| POST | `/audio/{audio_id}/retranscribe` | official | Retranscribe |
| GET | `/audio/{audio_id}/stream` | official | Stream Audio |
| PUT | `/audio/{audio_id}/verified-transcript` | official | Set Verified Transcript |

## Authentication

| Method | Path | Auth | Summary |
|---|---|---|---|
| POST | `/auth/change-password` | official | Change Password |
| POST | `/auth/login` | public | Login |
| POST | `/auth/logout` | official | Logout |
| GET | `/auth/me` | official | Get Me |

## Complaints (officials only)

| Method | Path | Auth | Summary |
|---|---|---|---|
| POST | `/complaints` | official | Create On Behalf |
| GET | `/complaints` | official | List Complaints |
| GET | `/complaints/duplicates` | official | List Duplicates |
| POST | `/complaints/duplicates/{link_id}/dismiss` | official | Dismiss Duplicate |
| POST | `/complaints/duplicates/{link_id}/link` | official | Link Duplicate |
| GET | `/complaints/{id}` | official | Get Complaint |
| POST | `/complaints/{id}/assign` | official | Assign Complaint |
| GET | `/complaints/{id}/assignment-history` | official | Assignment History |
| POST | `/complaints/{id}/review` | official | Manual Review |
| PATCH | `/complaints/{id}/status` | official | Update Complaint Status |

## Conversation & Voice

| Method | Path | Auth | Summary |
|---|---|---|---|
| POST | `/conversation/audio` | session | Upload Audio |
| POST | `/conversation/audio/retry` | session | Retry Transcription |
| POST | `/conversation/cancel` | session | Cancel |
| POST | `/conversation/clarify` | session | Submit Clarification |
| POST | `/conversation/confirm` | session | Confirm Submission |
| POST | `/conversation/edit` | session | Edit Description |
| POST | `/conversation/language` | session | Change Language |
| POST | `/conversation/message` | session | Process Turn |
| POST | `/conversation/rerecord` | session | Rerecord |
| POST | `/conversation/session` | session | Start Session |
| POST | `/conversation/submit-for-review` | session | Submit For Review |
| POST | `/conversation/tts` | session | Text To Speech |

## Employee Portal

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/employee/notifications` | official | My Notifications |
| POST | `/employee/notifications/{nid}/read` | official | Mark Read |
| GET | `/employee/tickets` | official | Get Employee Tickets |
| POST | `/employee/tickets/{id}/status` | official | Update Ticket Status |
| POST | `/employee/tickets/{id}/work-note` | official | Add Work Note |

## Health & Metadata

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/health` | public | Health Check |
| GET | `/ready` | public | Readiness Check |

## Panchayat identity (public)

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/panchayat/public` | public | Public Panchayat |
| GET | `/panchayat/{gp_id}/leader-photo` | public | Leader Photo |
| GET | `/panchayat/{gp_id}/logo` | public | Logo |

## Public tracking (no login)

| Method | Path | Auth | Summary |
|---|---|---|---|
| GET | `/public/registry` | public | Public Registry |
| GET | `/public/track/{ticket}` | public | Track Public |
| POST | `/public/track/{ticket}/feedback` | public | Give Feedback |
| POST | `/public/track/{ticket}/reopen` | public | Reopen |
| POST | `/public/track/{ticket}/verify` | public | Track Owner View |

## Telephony & IVR Channel

| Method | Path | Auth | Summary |
|---|---|---|---|
| POST | `/telephony/events` | public | Handle Telephony Events |
| POST | `/telephony/inbound` | public | Handle Inbound Call |
| POST | `/telephony/recording` | public | Handle Recording |
| POST | `/telephony/simulate-call` | public | Simulate Ivr Call |
| POST | `/telephony/transcript` | public | Handle Transcript |
