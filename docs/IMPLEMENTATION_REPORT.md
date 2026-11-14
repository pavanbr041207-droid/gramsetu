# Implementation report (stage by stage)

Baseline = the supplied project (FastAPI + Next.js, mock STT, keyword regex, public complaint APIs, universal OTP). Existing working parts were reused: routing engine, SLA service, audit events, RBAC dependency, analytics, tracking/timeline/SLA components, IVR simulator. No database records were deleted.

## Stage 1 - Citizen experience and Panchayat identity
1. **Reused:** Navbar, StatusBadge, village/ward tables, languages concept.
2. **New:** `GramPanchayat` model + public identity endpoint; homepage with Panchayat name (3 scripts), village, district/taluk, leader name/designation/photo, logo, contacts; three big language buttons; large mic interface (waveform, timer, pause/resume, playback, re-record, cancel, first-time instructions, typed fallback when mic missing/denied); village deep link `?v=CODE`; admin Settings page (identity, photo/logo upload with magic-byte validation, villages, wards, categories, routing); configurable categories table.
3. **Modified:** hard-coded category list removed; seed no longer invents a leader or photo.
4. **Files:** `models/entities.py`, `endpoints/panchayat.py`, `endpoints/admin.py`, `app/page.tsx`, `components/{PanchayatHeader,LanguageButtons,VoiceComplaintFlow}.tsx`, `lib/{recorder,ui,useLang}.ts`, `app/official/settings/page.tsx`.
5. **DB:** migration `0002` (new tables/columns).
6. **API:** `GET /panchayat/public`, `GET /panchayat/{id}/leader-photo|logo`, `/admin/panchayats*`, `/admin/villages*`, `/admin/categories*`.
7. **Dependencies:** none new in web.
8. **Tests:** 6 (stage 1) + frontend build.
9. **Limitations:** UI not exercised in a real browser; Kannada/Hindi strings need native review.
10. **Pending:** none for this stage beyond browser testing.

## Stage 2 - Real speech and conversational intelligence
1. **Reused:** conversation session/message tables, clarification idea.
2. **New:** `providers/ai.py` (Sarvam + OpenAI STT with fallback chain, Sarvam TTS, Anthropic/OpenAI LLM); `understanding.py` (strict Pydantic schema, DB-grounded validation, safe fallback); localized messages; intent handling (question vs complaint, multiple issues, corrections, contradictions); at-most-one follow-up; configurable categories validated by the backend.
3. **Modified:** conversation service rewritten; mock `LocalMockSpeechProvider` (fixed transcript) **deleted**; keyword matching now word-start based (fixes `ನಲ್ಲಿ` suffix and "streetlights" bugs); new `CERTIFICATES_SERVICES` category (birth certificate example now classified).
4. **Files:** `providers/ai.py`, `services/{understanding,conversation_service,messages}.py`.
5. **DB:** audio/transcript fields, session links.
6. **API:** `POST /conversation/{session,message,clarify,edit,language,confirm,rerecord,cancel,tts}`.
7. **Dependencies:** `httpx` (already present), `alembic`.
8. **Tests:** 18 + provider-HTTP tests (mocked).
9. **Limitations:** providers unverified with live keys; accuracy on real speech unmeasured.
10. **Pending:** live Kannada/Hindi evaluation and prompt tuning.

## Stage 3 - Verification and original audio evidence
1. **Reused:** attachment concepts, audit events.
2. **New:** `AudioRecording` (+ access log); consent; MediaRecorder capture; upload committed **before** transcription; idempotent retry id; IndexedDB safety copy; private storage (0600, SHA-256, magic-byte type check, size/duration limits); original/verified transcript separation; failed/empty/retry/fallback provider; read-back in citizen's language (server TTS or browser voice); edit/repeat/re-record/cancel; explicit confirmation only; `PENDING_VERIFICATION` for untranscribed audio; officer playback via authenticated blob with replay, duration, language, transcription status, transcript comparison; manual review.
3. **Modified:** original `/attachments` public upload/serve replaced by authenticated evidence storage.
4. **Files:** `services/audio_service.py`, `endpoints/{conversation,audio}.py`, `components/{VoiceComplaintFlow,AuthAudioPlayer}.tsx`, `lib/pendingUploads.ts`.
5. **API:** `POST /conversation/audio`, `/conversation/audio/retry`, `/conversation/submit-for-review`, `GET /audio/{id}/stream`, `PUT /audio/{id}/verified-transcript`, `POST /audio/{id}/retranscribe`, `GET /audio/{id}/access-log`, `DELETE /audio/{id}`.
6. **Tests:** 17 + 2 E2E.
7. **Limitations:** see README (no real browser/provider run).
8. **Pending:** real-device audio format matrix (iOS Safari uses mp4/m4a: supported by the validator, untested).

## Stage 4 - Administrative automation
1. **Reused:** routing rules, SLA rules, audit service, analytics.
2. **New:** lifecycle incl. `PENDING_VERIFICATION`/`REGISTERED`; least-loaded, village-first assignment; assignment history; reassignment with department check; workload view; in-app notifications for employees/supervisors/admins; SLA warnings + level 1/2 escalation with history (background worker + CLI); resolution evidence (description required, photos, supervisor verification/close); citizen feedback and rules-based reopen (14-day window); duplicate suggestions with human link/dismiss; employee and admin dashboards (review queue, audio failures, SLA compliance, employee performance, 14-day trend, village/category/department stats); admin CRUD for departments, employees, routing.
3. **Files:** `services/{complaint,routing,escalation,duplicate,review,analytics}_service.py`, `endpoints/{complaints,employee,admin,public}.py`, `app/official/dashboard/page.tsx`.
4. **Tests:** 14.
5. **Limitations:** SMS/WhatsApp/email **not sent** (`NOT_SENT_NO_PROVIDER`); duplicate detection is lexical.
6. **Pending:** real notification gateway; supervisor-verification policy per category is global (close needs supervisor).

## Stage 5 - Security, privacy, testing, deployment
1. **New/Modified:** official-only login by username or mobile; lockout; token revocation; password policy and forced change; OTP removed; all admin/complaint endpoints protected; employee ownership; PII-free public tracking and registry; owner view by ticket+last4 with rate limits; CORS allow-list; security headers; production config guard; random dev secret; demo data/credentials dev-only; webhook secret; log redaction; retention + secure deletion; Alembic migrations; Docker/nginx hardened (private volumes, TLS, rate limits, no published DB).
2. **Tests:** 34 security + 3 migration; 103 total.
3. **Docs:** README, SECURITY, DEPLOYMENT, TESTING, ARCHITECTURE, CONVERSATION_DESIGN, API, VOICE_IVR.
4. **Not claimed:** production readiness. Outstanding before go-live: real-speech acceptance test, browser/device testing, provider verification, SMS gateway, penetration test, DPDP/legal review, backup restore drill.
