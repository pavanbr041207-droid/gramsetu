# Changelog (most recent first). Dates are month-level because exact dates were not recorded for early work.

## S-01.1 - credit-efficient prompt (2026-11) - `feature/s01-1-credit-efficient`
Owner's Credit-Efficient Development prompt stored (text + original docx); merged with the governance prompt into `docs/prompts/UNIVERSAL_MASTER_PROMPT.md`; `AGENTS.md` and `OWNER_INSTRUCTIONS.txt` updated (A7); D-22. Docs only, nothing run.

## S-05.3 - audio capture and noise (2026-11) - `feature/s05-3-audio-capture`
New speech/silence detector (speech-band loudness against the room's learned noise level, onset and hangover), browser noise cancellation and auto gain, server-side loudness analysis, silent clips kept but not transcribed, mild denoised copy sent to Sarvam (original untouched), empty results explain length and loudness, `scripts/diagnose_audio.py`, `npm run test:vad`. No schema change. 225 tests + 9 detector tests. NOT verified with a real microphone.

## S-05.2 - speech error visibility (2026-11) - `feature/s05-2-stt-error`
The owner's live log showed Sarvam speech-to-text answering HTTP 400 for every recording. Now: Sarvam's own error message is logged and stored (never the key); a 400 sent with key terms is retried once without them; `OWNER_INSTRUCTIONS.txt` added; single-zip delivery adopted (D-20). 220 tests. Key terms are now cleaned (one line, 40 characters or fewer, four words or fewer, no filler such as "no landmark").

## S-05.1 - fixes from the owner's manual test (2026-11) - `feature/s05-1-fixes`
* Admin complaint view: every recording is listed expanded and labelled (Original complaint, Corrected problem statement, Answer: landmark/name/number, Confirmation ...); the corrected problem statement is highlighted with its own player. (The server already kept all clips; the screen showed them in a collapsed, unlabelled list.) Migration 0005 adds `audio_recordings.purpose`.
* A few words that name no problem ("like and", "okay then") are asked about again instead of being accepted as a complaint.
* 217 tests.

## S-05 - conversation core (2026-11) - `feature/s05-conversation-core`
Every recording of a conversation is linked (first = primary), edit one answer by voice or button, junk/silence/accidental input never registered (retries, pause and resume, officer takes over only for real speech), two spoken reminders, slow-speaker allowance, 10-minute resume window, mid-conversation silence keeps the pending question. Fixes KI-01 and KI-02. Migration 0004. 210 tests.

## S-01 - governance records (2026-11) - branch `feature/s01-governance`
Added root records, source prompts under `docs/prompts/`, requirement checklist (61 items), known issues, decisions, AI/API inventory, PBL progress report. No code changes.

## S-04 - automatic language identification (2026-11) - `feature/s04-auto-language`
Auto language is the default (`language_code=unknown`), trilingual first greeting, low-confidence/unsupported/missing language asked again by voice, two-turn switch rule, manual override, key terms (villages, wards, departments, landmarks) for the recogniser, speech-service failures explained and filed, `/health` provider readiness, `scripts/eval_asr.py`. Defaults moved to `saaras:v4` and `sarvam-105b`. 158 tests.

## S-03 - voice-driven conversation (2026-11) - `feature/s03-voice-flow`
Hands-free microphone loop, AI-chosen department and location, spoken name and mobile with digit read-back, cleaned statement, spoken yes registers, officer audio panel first in the complaint, blocked-word list, department names and responsibilities, migration 0003 (optional phone and village). 134 tests.

## P-01 - provider patch (2026-11)
Sarvam speech (30-second chunking via ffmpeg), Sarvam text-to-speech and chat model, Ollama local model, request shapes updated from Sarvam's docs. 113 tests.

## Build 1 - original five-stage upgrade (2026-11)
Real speech/AI provider architecture, strict understanding schema, private immutable audio with access log, manual review, SLA escalation, duplicates, resolution evidence, official-only login with lockout, role-based access, public pages without personal data, Alembic migrations 0001-0002 (verified on the original database: 41 complaints, 15 users kept), Docker and nginx hardening, documentation. 103 tests.

## Baseline - friend's original project
FastAPI + Next.js complaint portal with mock speech recognition, keyword rules, public complaint APIs and a universal OTP.

## S-06 to S-12 (backend)
* Migration 0006: `users.taluk`, `attachments.retention_until`, tables `complaint_translations` and `appointments` (unique serial per day).
* Abusive language: AI rewrite with number/name/meaning safeguards, fallback word removal.
* Officer translation (kn/hi/en) cached; tracking shows officer name and phone after phone proof.
* Admin: clickable card lists, department reports, employee form options, user enable/disable/reset password, editable Panchayat state, leader photo/logo delete, taluk officers, diagnostics.
* Appointments: citizen request, employee confirm/complete/cancel/forward-with-reason, admin desk and assign.
* IVR audio: recording upload and allow-listed URL download, same pipeline as the web recording; recording notice in the greeting.
* Conversation: greeting saved as first message; `GET /conversation/session/{token}/messages`.
* 23 new tests; full suite 248 passed.

## KI-12 to KI-16 and hierarchy (backend)
* KI-12: SMS and WhatsApp through Twilio or any gateway behind `MESSAGING_WEBHOOK_URL`; true status SENT / FAILED / NOT_SENT_NO_PROVIDER; admin list and retry. A failed send never breaks the workflow.
* KI-13: recording download from an allow-listed provider host with HTTP basic auth (Twilio, Exotel); Twilio `.wav` suffix; a call that lost its session starts a new one.
* KI-14: shared rate limits in Redis (`REDIS_URL`), falls back to memory if Redis is down.
* KI-15: HttpOnly sign-in cookie plus CSRF header for cookie requests; Authorization header unchanged.
* KI-16: duplicate suggestions by meaning (concept map, character triples, English summary), optional AI judge.
* CIT-11 hierarchy endpoint, taluk tree, department-wise resolved counts (TAL-03).
* 17 more tests; full suite 265 passed.

## S-13 (backend)
* Language is identified from the audio for every session (`DETECT_LANGUAGE_FOR_ALL_SESSIONS`), also when the page is in another language; `lock_language` keeps a chosen language.
* Finish words (kn, hi, en + `FINISH_WORDS_EXTRA`) end a recording and are not part of the complaint; `GET /conversation/capture-config`; `POST /conversation/finish-check`.
* Spoken or button cancel before registration deletes recordings (files and transcripts), photos, answers and saved text.
* Camera: `POST /conversation/photo`, up to 3 per conversation, consent, joins the complaint, deleted on cancel, 90-day retention.
* Admin voice: list, preview, choose (`/admin/voices`, `/admin/voices/preview`, `/admin/voice`); used by `/conversation/tts`.
* IVR: three-language greeting, language identified from the caller's voice, audio recording with five seconds of quiet, same pipeline as the web.
* CR#1 theme tables and endpoints; CR#2 `turns` in every session response; CR#3 stable error `code` and `params`; CR#4 privacy tests.
* Migration 0007; 35 more tests; full suite 300 passed. New scripts: `scripts/VERIFY.sh`, migration rehearsal in `RUN_ALL.sh`.

## S-13 revision 2
* Theme: `updated_at` onupdate; atomic version check (no 500 on simultaneous saves); danger colour contrast; high_contrast also fixes corners, layout and links; `turns[].seq` is stable.

## Front-end merge
* Merged GramSetu_Frontend_Final. tsc 0 errors, build OK, test:vad 9/9, lint 5 errors (front end, reported). 91 front-end API calls match backend routes; `scripts/contract_check.py`: 75 OK, 0 MISMATCH.
* Fix: cancel now deletes the citizen's own cancel sentence too. New `THEME_CACHE_SECONDS`. 306 backend tests pass.
