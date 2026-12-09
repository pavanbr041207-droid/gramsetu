# Current status

**Baseline.** Code = S-05.3 on `feature/s05-3-audio-capture` (built on S-05.2, S-05.1, S-05, S-01 records, S-04, S-03). Nothing merged to `master`.

**What exists.** A working backend (FastAPI) and frontend (Next.js) with: Panchayat identity, voice conversation with automatic language identification, AI department/location choice, spoken name and mobile, cleaned summary with spoken confirmation, private immutable audio with officer playback, manual review, routing and assignment, SLA escalation, duplicates, resolution evidence, official login by username or mobile, role-based access, public tracking without personal data, migrations 0001-0003, Docker/nginx files.

**Evidence.** 225 backend tests pass (plus 9 voice-detector tests) (fake/mocked AI and real ffmpeg). Frontend `tsc`, `eslint` (0 errors) and `next build` pass. Real server start-up with migrations and a scripted conversation work. The original database (41 complaints, 15 users) upgrades with data intact. The owner has run earlier builds on a Mac and reported a working voice flow (Sarvam).

**Not verified by the developer.** Everything in a real browser (hands-free loop, silence detection, autoplay, layout, overlap), real Kannada/Hindi/English speech accuracy, live Sarvam v4/105b calls, SMS, telephony.

**Requirements summary** (`REQUIREMENTS.md`): 61 items - 25 TESTED — PASS, 5 IMPLEMENTED — NOT VERIFIED, 11 PARTIAL, 16 PLANNED, 4 NOT TESTED.

**Open decisions.** D-13 (Taluk tenancy design), D-16 (Gemini).

**Owner actions.** Test S-03/S-04 in Chrome and report; rotate the exposed Sarvam key; collect test recordings for `scripts/eval_asr.py`.

**Recommended next task.** Owner browser test of S-03/S-04/S-05, then S-06 (abusive-language rewrite and officer translation). Already approved.
