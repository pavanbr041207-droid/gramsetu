# API changes S-06 to S-12 (for the front-end agent)

Base URL: `http://localhost:8000/api/v1`. Officials send `Authorization: Bearer <token>`. Nothing here changes an existing endpoint's request shape;
everything is new or an added optional field. Frozen front-end files (`api.ts`, `types.ts`, `recorder.ts`, `vad.ts`) need ADDITIONS only, never edits.

## Citizen page / conversation
| Method + path | Purpose | Response |
|---|---|---|
| `GET /conversation/session/{session_token}/messages` | Whole conversation as chat text (starts with the Namaste greeting in all three languages) | `[{id, sender: "ASSISTANT"\|"USER", text, has_audio, created_at}]` oldest first. 404 unknown token. Call it after every turn and render the list. |

## Tracking (citizen, ticket + last 4 digits)
| Method + path | Body | Response |
|---|---|---|
| `POST /public/track/{ticket}/verify` | `{phone_last4}` | **new fields:** `officer_name`, `officer_designation`, `officer_phone` (null until assigned) |
| `POST /public/track/{ticket}/appointments` | `{phone_last4, purpose, preferred_date?: "YYYY-MM-DD"}` | `{id, date, serial_number, status, purpose, note}`. 422 past/over 30 days/Sunday, 409 day full |
| `POST /public/track/{ticket}/appointments/list` | `{phone_last4}` | list of the same objects |
| `POST /public/track/{ticket}/photo` | multipart: `phone_last4`, `consent=true`, `file` (jpg/png/webp, 5 MB) | `{ok}`. 400 no consent, 409 more than 3 photos |

## Officer / admin
| Method + path | Notes |
|---|---|
| `GET /complaints/{id}/translation?lang=kn\|hi\|en` | `{description, transcript, original_description, original_transcript, cached, same_language, provider}`. 503 when no AI provider, 502 when the translation was rejected |
| `GET /complaints?escalated=&search=&priority=` | new optional filters. Taluk officers are always limited to their taluk |
| `GET /appointments?date=YYYY-MM-DD&status=` | employee: own; supervisor/admin: all |
| `GET /appointments/admin-desk` | forwarded + unassigned (supervisor/admin) |
| `POST /appointments/{id}/confirm` `/complete` `/cancel {note?}` | employee (own) or supervisor/admin |
| `POST /appointments/{id}/forward {reason}` | employee only; reason 5-500 chars required |
| `POST /appointments/{id}/assign {employee_id, note?}` | supervisor/admin |
| `GET /admin/analytics/cards` | `[{key, label, count}]` for total, pending, in_progress, resolved, closed, overdue, review, escalated |
| `GET /admin/analytics/cards/{key}?limit=&offset=` | `{key, total, items: Complaint[]}`; also `category:<CODE>`, `village:<id>`, `department:<id>`, `employee:<id>` |
| `GET /admin/reports/departments` | per department: total, open, overdue_now, average_resolution_hours, sla_compliance_percent, by_status, by_category |
| `GET /admin/employee-form-options` | roles, departments, villages, password rule text for the add-employee form (`POST /admin/employees` already exists) |
| `POST /admin/users/{id}/active {is_active}` / `POST /admin/users/{id}/reset-password {new_password}` | admin only |
| `PUT /admin/panchayats/{id}` | now accepts `state` |
| `DELETE /admin/panchayats/{id}/leader-photo` and `/logo` | admin only. Afterwards `has_leader_photo` / `has_logo` is false: show the default icon |
| `POST /admin/taluk-officers` | `{username, full_name, phone, initial_password, taluk}` |
| `GET /taluk/summary?taluk=` | taluk officer: own taluk (param ignored). Admin: `taluk` required. `GET /taluk/names` (admin) lists taluks |
| `GET /admin/diagnostics` | admin only: provider settings, whether the key is set (never the key), last 24 h transcription counts and errors, plain-language `hints` |
| `POST /admin/photos/purge-expired` | admin only |

New login role: `TALUK_OFFICER` (read-only). Login response and `/auth/me` now include `taluk`.

## Phone calls (IVR)
| Method + path | Notes |
|---|---|
| `POST /telephony/recording-upload` | multipart `call_sid`, `duration_seconds?`, `caller_phone?`, `file`. Same pipeline as the web recording. The browser IVR simulator can use it |
| `POST /telephony/recording` | provider gives a URL; works only for hosts in `TELEPHONY_RECORDING_HOSTS` (https) |
| `/telephony/inbound` and `/simulate-call` | the greeting now includes the "this call is recorded" notice; also returned as `recording_notice` |

## Behaviour changes with no new endpoint
* Abusive words: the AI rewrites only the abusive part (numbers, names, places kept); the old word removal is the fallback. Original transcript and audio untouched.
* Greeting is saved as the first conversation message.

---
# Added later: KI-12 to KI-16 and hierarchy

| Method + path | Notes |
|---|---|
| `GET /panchayat/hierarchy` (public) | `[{level: STATE\|DISTRICT\|TALUK\|GRAM_PANCHAYAT\|GRAM_SETU, name, name_kn, name_hi}]` for the chart on the citizen page (CIT-11) |
| `GET /taluk/tree?taluk=` | Taluk > Panchayats > villages with `total/open/overdue` counts (taluk officer or admin) |
| `GET /taluk/summary` | `by_department` is now `{name: {total, resolved}}` |
| `GET /admin/notifications?status=` | recent citizen SMS/WhatsApp records (numbers masked). Status: SENT, FAILED, NOT_SENT_NO_PROVIDER |
| `POST /admin/notifications/retry-failed` | resend FAILED messages |
| `GET /admin/diagnostics` | now also shows messaging provider, redis, cookie login |

## Cookie login (KI-15), optional for the front end
`POST /auth/login` now also sets an **HttpOnly** cookie `gs_session` (SameSite=Lax, Secure in production). The Authorization header still works exactly as before.
To use the cookie instead of keeping the token in JavaScript: send every request with `credentials: "include"` and, for POST/PUT/PATCH/DELETE, the header `X-Requested-With: GramSetu`
(cookie requests without that header are refused with 403: CSRF defence). `POST /auth/logout` clears the cookie. Bearer requests never need the extra header.
This is a front-end change request: `api.ts` is frozen, so the front-end agent should send it to the backend agent/owner before changing how the token is stored.

## Duplicates by meaning (KI-16)
Duplicate suggestions now also match different wording ("gutter clogged" = "drain blocked"), spelling/suffix variants in Kannada/Hindi, and a Kannada complaint against an English one through its stored English summary.
Still suggestions only; a human links or dismisses them. Optional `DUPLICATE_LLM_JUDGE=true` lets the AI model decide borderline pairs.

---
# S-13 (voice, capture, camera, theme): see `docs/FRONTEND_MERGE_NOTE.md` for the full contract.
