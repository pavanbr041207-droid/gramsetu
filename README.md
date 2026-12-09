# GramSetu

Voice-first grievance system for Gram Panchayats. Citizens speak a problem in **Kannada, Hindi or English**; the system keeps the original recording as evidence, understands the complaint, reads a clean summary back, and registers it **only after the citizen confirms**. Officials receive it, listen to the original audio, resolve it with evidence, and everything is audited.

> **Core principle:** even if GramSetu cannot understand or transcribe a citizen's voice, it must not lose what the citizen said.

## What works today (verified by 225 automated tests, see TESTING.md)

| Area | Status |
|---|---|
| Panchayat-specific homepage (name, village, leader name/photo/designation, contacts) configured by an administrator | Working. Nothing is seeded or invented. |
| Three language buttons controlling UI, spoken prompts, questions, read-back, errors | Working. Kannada/Hindi text needs native-speaker review. |
| **S-03** fully voice-driven conversation: hands-free microphone loop, AI-chosen department and location, spoken name/mobile with digit read-back, cleaned statement (abusive words removed) read back, spoken yes registers | Backend tested; **hands-free loop, silence detection and autoplay are IMPLEMENTED - NOT VERIFIED in a real browser** |
| **S-04** automatic language identification (no language choice needed; greeting in three languages; asks again by voice when unsure; mixed speech preserved; place-name key terms) | Backend tested with mocks; real accuracy **NOT TESTED**; page behaviour not browser-verified |
| **S-05** every recording linked (first = original), edit one answer by voice, junk/silence never registered, two reminders then pause, resumable for 10 minutes | Backend tested; page behaviour not browser-verified |
| Officer "Listen to what the citizen said" panel at the top of every complaint | Backend tested; UI not browser-verified |
| Browser recording (consent, waveform, timer, pause/resume, playback, re-record, upload retry, IndexedDB safety copy) | Implemented and typechecked/built. **Not exercised in a real browser in this environment** (see Known limitations). |
| Original audio stored privately, hashed, immutable, linked to the complaint, authenticated playback with access log | Working |
| Real speech-to-text through replaceable providers (Sarvam, OpenAI) with fallback chain | Implemented; request/response handling tested against mocked HTTP. **Needs your API key and a real Kannada recording test.** |
| LLM complaint understanding with strict schema and backend validation (anthropic / openai) | Implemented; validation logic fully tested with fake LLM. **Needs your API key.** |
| Safe behaviour with no AI configured | Working: keyword fallback, flagged for manual review, nothing invented |
| Failed transcription never loses audio; officer review queue | Working |
| Citizen confirmation required before registration | Working (enforced server-side) |
| Routing, assignment history, status lifecycle, SLA warning and escalation, duplicates (suggest only), reopen, feedback, dashboards | Working |
| Official login (username **or** mobile + password), lockout, logout revocation, forced first-login password change | Working. Citizens do not log in. |

## Quick start (development)

```bash
# backend
cd apps/api
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp ../../.env.example .env          # set SEED_DEMO_DATA=true for demo data
uvicorn app.main:app --reload        # applies Alembic migrations automatically

# frontend
cd apps/web
npm ci && npm run dev                # http://localhost:3000
```

Demo data (only when `SEED_DEMO_DATA=true` and not production): users `admin`, `supervisor`, `emp_sanitation1`, `emp_water1`, … all with password `Password@123`; set `NEXT_PUBLIC_DEMO_LOGIN=1` for quick-fill buttons. Demo data contains **no leader name or photograph**: an administrator adds them in *Official portal → Settings*.

Tests: `pip install -r apps/api/requirements-dev.txt && pytest` from the repo root.

## Turning on real speech and AI

1. `STT_PROVIDER=sarvam` + `SARVAM_API_KEY=...` (best fit for Kannada), optionally `STT_FALLBACK_PROVIDER=openai`. Install **ffmpeg** (`brew install ffmpeg`): Sarvam's REST API accepts only 30 s per request, so recordings are converted and split automatically.
2. `LLM_PROVIDER=` `anthropic`, `openai`, `sarvam` (same Sarvam key) or `ollama` (a local model such as `qwen2.5:7b`, set `OLLAMA_MODEL`). Local/small models are validated by the same backend checks, but their Kannada quality must be measured before use.
3. `TTS_PROVIDER=sarvam` is strongly recommended: the hands-free flow depends on the assistant being heard, and many phones have no Kannada or Hindi voice.
4. Record real test audio per TESTING.md section "Real-speech acceptance test" **before** go-live. Do not assume any provider is accurate for Kannada until you measure it.

## Production

`DEPLOYMENT.md`. The API refuses to start in production with a missing/short `SECRET_KEY` or wildcard CORS, and demo data is forced off.

## Documents

Root records: `PROJECT_BRIEF.md` · `MASTER_PLAN.md` · `CURRENT_STATUS.md` · `TASKS.md` · `REQUIREMENTS.md` · `DECISIONS.md` · `ARCHITECTURE.md` · `SETUP.md` · `TESTING.md` · `SECURITY.md` · `DEPLOYMENT.md` · `KNOWN_ISSUES.md` · `QUALITY_CHECKLIST.md` · `CHANGELOG.md` · `AI_AGENT_LOG.md` · `AGENTS.md`. Detail: `docs/CONVERSATION_DESIGN.md` · `docs/API.md` · `docs/VOICE_IVR.md` · `docs/IMPLEMENTATION_REPORT.md` · `docs/AI_API_INVENTORY.md` · `docs/PBL_PROGRESS_REPORT.md` · `docs/prompts/`

## Known limitations (read before relying on the system)

* S-04: language-identification accuracy for Kannada, Hindi, English and mixed speech is unmeasured; run `scripts/eval_asr.py` on your recordings. A speech-service failure files the recording for an officer instead of asking the citizen to repeat.
* S-03: browsers only play sound after a tap, so the citizen taps the microphone once; everything after is hands-free. Silence detection may cut off quiet speakers or fail in noisy villages (the Done button remains). Kannada digit/number-word recognition and AI department accuracy are unmeasured. A citizen who gives no mobile number gets no updates and cannot use the owner tracking view. The starter blocked-words list (Kannada especially) needs native-speaker review. Reading a mobile number aloud in a public place is a privacy risk.

* No real-browser run, no real Kannada/Hindi speech test, no live STT/LLM call, and no SMS/telephony gateway could be tested in the build environment (no browser, no provider keys, restricted network). The code paths are tested with fakes/mocks only.
* SMS is **not sent**: notifications are stored with status `NOT_SENT_NO_PROVIDER`. WhatsApp/email are not implemented.
* Citizens are not phone-verified (no login by design). Public tracking needs the ticket number plus the last 4 digits of the mobile, rate-limited.
* Telephony recording download (Twilio/Exotel) is not integrated; `/telephony/recording` returns 501. The transcript webhook works with provider STT text.
* Rate limiting is per process (one API worker). Use Redis if you scale out.
* Audio secure deletion overwrites then unlinks; it cannot guarantee erasure on SSDs/journaled or snapshotted volumes.
* Official tokens live in `sessionStorage` (tab-scoped) with server-side revocation; HttpOnly cookies were not implemented.
* Duplicate detection is token/landmark similarity, not embeddings.
