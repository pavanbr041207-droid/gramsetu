# Current status

**Baseline.** `main` on GitHub (https://github.com/pavanbr041207-droid/gramsetu) at PR #3 (S-13 backend `S13c`, migration 0007, plus the final front end, the 5 lint-error fixes, the free-deploy files and two PostgreSQL fixes). Earlier records in this folder that mention `feature/s05-3-audio-capture` or `master` are history: the default branch is `main` and the owner merges pull requests.

**Deployed (free demo, 2026-12).** Front end https://gramsetu-opal.vercel.app (Vercel Hobby, root `apps/web`). Backend https://gramsetu-api-b3y6.onrender.com (Render free, Docker, ffmpeg). Database: Neon free PostgreSQL (direct, non-pooled connection string). Runs with `ENV=development` and demo data (the production mode refuses demo users), so the demo logins are public: use fake data only. Speech and understanding: Sarvam (`saaras:v4`, `sarvam-105b`). Spoken replies: the browser's own voice (`TTS_PROVIDER=browser`, no Sarvam voice cost). `/api/v1/health` on the live backend reported: database connected, Sarvam key present, ffmpeg available.

**What exists.** Everything in `docs/` and `CHANGELOG.md`: voice conversation with automatic language identification, AI department choice, finish words, cancel-discard, camera photos, voice choice and preview, themed home page, tracking with officer details and visit booking, officer dashboards and reports, taluk read-only role, IVR simulator and phone audio path, translation, duplicates by meaning, security and audit log.

**Evidence.** Backend: 306 tests pass (SQLite; reported at the S-13 merge). Front end on the owner's Mac: `tsc --noEmit` 0 errors, `npm run build` OK, `npm run test:vad` 9 of 9, `npm run lint` 0 errors (45 warnings). Contract check (`scripts/contract_check.py`): 75 OK, 0 mismatch, 2 skipped, run on SQLite and again on a real PostgreSQL 16 database (found and fixed two PostgreSQL-only bugs, see CHANGELOG). 91 of 91 front-end API calls match a backend route.

**Owner-tested.** On 2026-12-14 the owner reported that the live site works end to end in Chrome, tested with different kinds of users (for example an elderly user and a child). Eight screenshots of the live site are in `docs/screenshots/` and are shown in `README.md`. The agent did not observe these tests.

**Not verified.** Phone-sized layouts (360/768 px; no phone screenshots yet), real Kannada/Hindi speech accuracy, finish-word accuracy, outdoor noise, real phone calls, SMS/WhatsApp, Redis, AI translation output, native-speaker review of Kannada and Hindi wording, the Sarvam credit balance, running the backend on Render with real audio (the free plan has 512 MB of memory).

**Limits of the free demo (see KNOWN_ISSUES KI-32 to KI-37).** Audio and photo files are on Render's temporary disk and are lost on restart or sleep; text data stays in Neon. The backend sleeps after 15 idle minutes (about 1 minute to wake). Sarvam credits do not refill.

**Open decisions.** D-16 (Gemini). Recorder change (5 s noise-adaptive silence stop, finish-word check) needs the owner's approval to edit the frozen `recorder.ts` and `vad.ts`.

**Owner actions.** Check the Sarvam credit balance before any evaluation; rotate the exposed Sarvam key if not done (KI-11); keep the Neon connection string and keys out of GitHub.

**Recommended next task.** F7 (recorder) and F6 (voice-preview error shown to the admin) if approved, then persistent audio storage if real citizens will use it.
