# Tasks (priority order)

| ID | Task | Requirements | Depends on | Status | Verification needed |
|---|---|---|---|---|---|
| T-01 | Link every recording of a conversation to its complaint, first complaint clip primary (migration 0004) | AI-08, KI-01 | | DONE (S-05) | API tests; migration test on real DB copy |
| T-02 | Edit one earlier answer by voice; keep the others; no duplicate complaint | AI-10 | | DONE (S-05) | API tests in three languages |
| T-03 | Junk/silence/accidental input checks; speech-heard flag from the browser; pause and resume instead of filing silence; two reminders | AI-11, CIT-02, KI-02 | | DONE (S-05) | API tests; owner Chrome test |
| T-04 | AI rewrite of abusive language with safeguards and a test set; evaluation script | AI-12, KI-03 | T-02, T-03 | S-06 | Fake-AI tests; owner runs real-AI evaluation |
| T-05 | Translate complaints for officials into Kannada, Hindi, English on demand (cached, original kept) | AI-13, KI-04 | | S-06 | Tests; real-AI check by owner |
| T-06 | Animated logo, drawer menu (3 logins), globe, one-screen layout, single-tap start, hierarchy chart | CIT-01, 04, 05, 06, 11, 12 | | S-07 | Owner browser/phone test |
| T-07 | Tracking: officer name and phone for verified citizens | CIT-09, KI-05 | | S-07 | API tests |
| T-08 | Complainant photo capture (optional, consent, private, 90-day retention) | CIT-13, SEC-07 | | S-08 | API tests; owner device test |
| T-09 | Admin: clickable analytics cards with exact filtered lists, employee form, photo delete/default, state field, scrolling panels, department reports | ADM-02..07, KI-06, KI-07 | | S-09 | API tests; owner browser test |
| T-10 | Appointments (unique serial numbers per day), forward to admin with reason, admin desk, citizen view | EMP-03, EMP-04, ADM-08, ADM-09, CIT-10 | migration | S-10 | Concurrency tests |
| T-11 | Taluk role, hierarchy entities, jurisdiction scoping, Taluk statistics | TAL-01..03, SEC-02, CIT-11 | migration; decision D-13 | S-11 | Role tests; migration on real DB |
| T-12 | Full regression, owner browser and phone matrix, real-speech evaluation, final report | QA-02..04 | all | S-12 | Owner devices and recordings |
| T-13 | Rotate the exposed Sarvam key | KI-11 | | Owner | n/a |
| T-14 | Decide Gemini scope and data policy | D-16 | | Owner | |

## S-06 to S-12 status (code written; owner browser/real-AI checks outstanding)
| ID | Result |
|---|---|
| T-04 | CODE DONE: AI rewrite with safeguards + word-removal fallback (`services/profanity.py`) - tested with fake AI; real-AI check by owner |
| T-05 | CODE DONE: `GET /complaints/{id}/translation` cached, original kept (`services/translation_service.py`) |
| T-07 | CODE DONE: officer name/designation/phone on the verified tracking view |
| T-08 | CODE DONE: optional citizen photo with consent, private, 90-day retention |
| T-09 | CODE DONE: clickable card lists, department reports, employee form helpers, photo delete, editable state, user enable/reset |
| T-10 | CODE DONE: appointments with per-day unique serial numbers, forward-with-reason, admin desk |
| T-11 | CODE DONE: TALUK_OFFICER role, jurisdiction scoping, taluk summary (decision D-13) |
| KI-26 | CODE DONE: IVR recording upload / allow-listed download, "call is recorded" notice |
| T-12 | PARTIAL: 248 backend tests pass, `/admin/diagnostics` added; owner browser + phone matrix and real-speech evaluation remain |

| KI-12..16 | CODE DONE (see KNOWN_ISSUES): messaging providers, provider download auth, Redis rate limit, cookie login, duplicates by meaning |
| CIT-11 | CODE DONE: `GET /panchayat/hierarchy` (display is front end) |

| S-13 | CODE DONE (backend): auto language, finish words, cancel-discard, camera, voice choice + preview, IVR audio in 3 languages, CR#1-#4. Front end and real-device checks outstanding |

| FE-LINT | DONE: 5 front-end lint errors fixed (PR #1); lint 0 errors | | | DONE (2026-12) | Owner ran tsc, lint, build, test:vad on Mac: all pass |
| DEP-01 | DONE (demo): free deployment on Vercel + Render + Neon; PostgreSQL fixes (PR #2, #3) | | FE-LINT | DONE (2026-12) | Live `/api/v1/health` healthy; owner browser test of the live site still to do |
| DEP-02 | DONE (owner-reported): owner tested the live site in Chrome with different kinds of users; screenshots in `docs/screenshots/` | | DEP-01 | DONE (2026-12-14) | Owner browser test; not observed by the agent |
| DOC-01 | DONE: professional `README.md` (live link at the top, problem statement, 8 screenshots, demo logins, architecture, run and deploy steps); `AGENTS.md` updated | | | DONE (2026-12-14) | Owner reviews on GitHub |
| F6 | OPEN: show the server's reason when voice preview fails (503/502 `detail`) | | | OPEN | Owner browser test |
| F7 | OPEN: recorder 5 s noise-adaptive silence stop and finish-word check (uses `capture-config`, `finish-check`) | KI-30 | | OPEN - needs owner approval to edit frozen `recorder.ts`, `vad.ts` | Owner browser and noise test |
| DEP-03 | OPEN (only if real citizens will use it): persistent storage for audio and photos | KI-32 | DEP-01 | OPEN | Needs new storage code or a paid disk/VM |

