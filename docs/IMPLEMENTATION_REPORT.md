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


## Session S-03 - fully voice-driven complaint flow (approved scope)
Branch `feature/s03-voice-flow` (checkpoint: `checkpoint/pre-s03`). Not merged to `master`.

| Requirement | Status | Evidence |
|---|---|---|
| Hands-free loop after the first tap (assistant speaks, microphone opens, stops after ~2 s silence, 60 s cap, manual Done/Cancel) | IMPLEMENTED - NOT VERIFIED | typecheck/lint/build only; no browser here |
| AI recognises department from the complaint using admin-written responsibilities; automatic assignment; department announced, never asked | TESTED - PASS (fake LLM) | `test_s03_voice_flow.py`; real AI accuracy unmeasured |
| Village: single village automatic; spoken otherwise; landmark spoken/skippable | TESTED - PASS | same |
| Cleaned statement without abusive words, spoken back; original transcript/audio untouched; editable word list | TESTED - PASS | same; Kannada list needs review |
| Spoken name and mobile with digit-by-digit read-back (English/Hindi/Kannada words and numerals) | TESTED - PASS (parser) / NOT TESTED (speech recognition of Kannada digits) | |
| Spoken yes registers; spoken no asks what to change; never registers on unclear answers | TESTED - PASS | |
| Two failed voice attempts file the recording for an officer (no village/phone needed) | TESTED - PASS | |
| Officer sees "Listen to what the citizen said" first inside the complaint; assigned-only; logged | TESTED - PASS (API) / NOT VERIFIED (UI) | |

Defaults taken where the proposal left a choice (reversible, please confirm): mobile number is **requested aloud but may be skipped after two failed attempts or if declined** (complaint then has no number, no SMS, no owner tracking); server voice (`TTS_PROVIDER=sarvam`) is recommended and required for reliable Kannada speech; starter blocked-words list seeded in three languages.

Files: `services/{conversation_service,understanding,numbers,profanity,messages,complaint_service,notification_service}.py`, `db/{bootstrap,seed_data}.py`, `endpoints/admin.py`, `models/entities.py`, `schemas/schemas.py`, migration `0003`, `web/src/{components/VoiceComplaintFlow.tsx,lib/recorder.ts,lib/ui.ts,lib/api.ts,app/official/dashboard,app/official/settings}`, tests.
Database (migration 0003): `departments.name_kn/name_hi/responsibilities`, `blocked_words`, `complaints.citizen_phone` and `complaints.village_id` now nullable (downgrade fails if such rows exist). Verified on the original project's database: 41 complaints and 15 users preserved.
Tests run: 134 backend tests pass; frontend `tsc` clean, `eslint` 0 errors, `next build` succeeds; real `uvicorn` smoke test of a spoken-style conversation through registration.
Pending: real-browser and phone testing of the hands-free loop; real Kannada/Hindi speech and digit tests; Stage 2 automatic language detection (language is still chosen by the page buttons, default from the phone's language); Stage 4 gaps (office location, officer details, GPS); redesign (Stages 5-7).


## Session S-04 - automatic language identification (approved scope)
Branch `feature/s04-auto-language` (from S-03). Not merged to `master`. Decisions as approved: trilingual first greeting (phone language first); switch after two consecutive turns in another language; start with `transcribe` mode and decide `codemix` with the evaluation script; move to `saaras:v4` and `sarvam-105b`; include the evaluation script.

| Requirement | Status | Evidence |
|---|---|---|
| Language selection is not mandatory; auto is the default; optional manual selector | TESTED - PASS (API) / IMPLEMENTED - NOT VERIFIED (page) | `test_s04_language.py` |
| Language identified inside the speech request (`language_code=unknown`), same-language transcription | TESTED - PASS against mocked Sarvam | request shape verified against Sarvam's docs; real accuracy NOT TESTED |
| Assistant, read-back and page text follow the detected language; language held for the session | TESTED - PASS (backend) | |
| Low confidence / unsupported / missing language asks by voice; never silently assumed; no endless loop | TESTED - PASS | |
| Mixed-language speech preserved and understood | TESTED - PASS with fake AI | real Kannada-English accuracy NOT TESTED |
| Key terms (villages, wards, departments, landmarks) sent to the recogniser (v4 only, capped) | TESTED - PASS (mock) | |
| Service failure no longer reported as "could not hear you"; temporary faults retried once; filed for the officer | TESTED - PASS | |
| `/health` shows key presence, ffmpeg and model (booleans only) | TESTED - PASS | |
| `scripts/eval_asr.py` (WER/CER, language accuracy, per mode and setting) | IMPLEMENTED; metrics TESTED - PASS; NOT RUN on real audio | needs your recordings and key |

Changes to earlier behaviour: a speech-service failure now files the recording for an officer immediately (previously the citizen was asked to speak again); defaults moved from `saaras:v3`/`sarvam-30b` to `saaras:v4`/`sarvam-105b`.
Files: `providers/ai.py`, `core/config.py`, `services/{conversation_service,audio_service,messages,understanding}.py`, `endpoints/{conversation,health}.py`, `schemas/schemas.py`, `web/src/{app/page.tsx,components/VoiceComplaintFlow.tsx,lib/{useLang,ui,api,types}.ts}`, `scripts/eval_asr.py`, tests (24 new). Database: none.
Tests run: 158 backend tests pass; frontend `tsc` clean, `eslint` 0 errors, `next build` succeeds; real `uvicorn` smoke test (auto session, trilingual greeting segments, Kannada text identified).
Pending: real-browser test of the three-language greeting and automatic page-language switch; real Kannada/Hindi/English recordings through `eval_asr.py`; whether a fixed language beats `unknown` for your speakers; Stage 4 gaps; redesign (Stages 5-7).


## Session S-05 - conversation core (approved scope)
Branch `feature/s05-conversation-core` (from S-01). Not merged to `master`.

| Requirement | Status | Evidence |
|---|---|---|
| Preserve the first original complaint recording; link every clip; officer sees all | TESTED — PASS | `test_s05_core.py` (ordering, primary, access control, retention, silent drafts); real-server smoke test |
| Edit exactly one earlier answer by voice or button; keep the rest; no duplicate complaint | TESTED — PASS (API) / page chips NOT browser-verified | tests in three languages |
| Junk, silence and accidental input are not registered; retries; pause and resume; officer takes over only when real speech was heard | TESTED — PASS (API) | tests incl. brief genuine speech accepted |
| Two spoken reminders, then pause; slow-speaker allowance; client speech flags | IMPLEMENTED — NOT VERIFIED | typecheck, lint, build only |
| Resume window of 10 minutes | TESTED — PASS | expiry test |
| Mid-conversation silence keeps the pending question (bug found by the new tests) | TESTED — PASS | regression test |

Bugs fixed: KI-01 (only the last clip linked) and KI-02 (silence could be filed). Behaviour changed: two silent clips no longer file anything; "no" at the read-back now asks which answer to change.
Database: migration `0004` (`audio_recordings.sequence`, `speech_detected`, `voiced_ms`), verified on the original project's database (41 complaints, 15 users preserved).
Tests run: 210 backend tests pass; frontend `tsc`, `eslint` (0 errors) and `next build` pass; real `uvicorn` smoke test (junk rejected, one answer edited, one complaint registered).
Pending (owner): verify in Chrome and on a phone: reminders and pause, slow-speaker allowance, edit chips, officer panel with several clips.
