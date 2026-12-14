# Known issues

Severity: P1 = loses or misrepresents citizen data / blocks the core flow; P2 = required feature missing or unreliable; P3 = limitation or minor.

| ID | Sev | Issue | Workaround | Fix planned |
|---|---|---|---|---|
| KI-01 | P1 | ~~In a multi-turn conversation only the last recording was linked to the complaint~~ **FIXED in S-05** (all clips linked, first is primary). Complaints registered before S-05 through several turns still have only one clip | Older complaints: officers use the transcript | Fixed (S-05) |
| KI-02 | P1 | ~~Two consecutive empty recordings filed a complaint~~ **FIXED in S-05** (silence pauses the conversation; nothing is filed) | | Fixed (S-05) |
| KI-03 | P2 | Abusive words are deleted token by token; sentences can break; no meaning, name or allegation checks; ordinary words matching the list are removed; Kannada starter list unreviewed | Officers read the original transcript and audio | S-06 |
| KI-04 | P2 | Officers see only an English translation, not Kannada or Hindi | Original transcript is shown | S-06 |
| KI-05 | P2 | The citizen cannot see the assigned officer's name or phone | | S-07 |
| KI-06 | P2 | Admin analytics cards are not clickable; employee form missing from the page; photo delete / default icon missing; detail panel does not scroll independently | Use Complaints tab filters; create employees through the API | S-09 |
| KI-07 | P3 | The Panchayat `state` field cannot be edited (form and API omit it) | | S-09 |
| KI-08 | P2 | No Taluk role; all admin queries cover the whole database (single Panchayat design) | | S-11 |
| KI-09 | P2 | Hands-free loop, silence detection, autoplay, logo, layout, overlap and orientation have never run in a real browser by the developer; the owner reported overlapping icons on an earlier build | Owner tests in Chrome and on a phone | S-07, S-12 |
| KI-10 | P2 | Speech and language accuracy for Kannada, Hindi, English and mixed speech is unmeasured | `scripts/eval_asr.py` | S-12 (owner) |
| KI-11 | P2 | A Sarvam API key was pasted into chat and must be treated as exposed | Rotate it at the provider; keep keys only in `apps/api/.env` | Owner action |
| KI-12 | P3 | SMS/WhatsApp/email are not sent (records saved as `NOT_SENT_NO_PROVIDER`) | | Backlog |
| KI-13 | P3 | Telephony recording download returns 501 (provider not integrated) | | Backlog |
| KI-14 | P3 | Rate limiter is per process (one API worker) | Use Redis when scaling | Backlog |
| KI-15 | P3 | Official tokens live in `sessionStorage`; server-side revocation exists; no HttpOnly cookie | | Backlog |
| KI-16 | P3 | Duplicate detection is lexical, not semantic | Humans review | Backlog |
| KI-17 | P3 | Downgrading migration 0003 fails if complaints without phone or village exist | Do not downgrade production | Documented |
| KI-18 | P3 | Python 3.14 is not supported by the installed packages; use 3.12 (`venv312`) | | Documented in `SETUP.md` |
| KI-19 | P3 | Silence and slow-speaker thresholds (2 s, 3.5 s until 3 s of speech, 8 s no-speech wait) are reasoned defaults, not measured with real villagers | Adjust in `recorder.ts` after testing | S-12 |
| KI-20 | P3 | Silent/empty clips are kept as unlinked drafts until the 30-day retention purge | `python -m app.cli purge-audio` | Documented |
| KI-21 | P3 | Junk checks rely on simple rules (filler, repetition, keyboard patterns, letters) plus the AI's intent; clever gibberish transcribed as plausible words can still reach an officer's review queue (never auto-routed) | Officers close it | S-06 |
| KI-22 | P3 | The git history (the bundle) contains the original demo database and demo images from the zip the owner supplied (`gramsetu.db`, `media_uploads/`): demo data only, not in the zip packages | Do not publish the bundle; a history rewrite needs approval | Owner decision |
| KI-23 | P3 | Short statements (5 words or fewer) with no problem word the AI or the keyword list recognises are asked about again; an unusual genuine short complaint may need a second attempt | Say it a little longer | Tune from real recordings (S-12) |
| KI-24 | P1 | (S-05.3: the owner's later Dev Tools report shows the API answering 200 with TRANSCRIPTION_FAILED; the likely cause is the unreliable speech detector letting noise-only clips through, now replaced; NOT yet verified with a real recording) Earlier: live Sarvam speech-to-text returned HTTP 400 for every recording on the owner's machine, so every complaint is filed for officer review with "voice service not available". The exact reason is not yet known; S-05.2 now logs and stores Sarvam's message and retries without key terms | Owner runs the diagnostic command and sends the message | S-05.2 / next |
| KI-25 | P2 | The citizen screen is not yet a chat-style conversation and admin analytics cards are not clickable (owner request, approved plan) | | S-07, S-09 |
| KI-26 | P2 | The phone-call (IVR) area has no audio recording; it still works from text transcripts only. Owner request: give calls the same recording feature | | Proposal after the speech error is confirmed fixed |

## Update after S-06 to S-12 (code written; NOT yet verified in a browser or with real AI)
| ID | New state |
|---|---|
| KI-03 | Improved: AI rewrite keeps meaning; word removal only as fallback. Kannada starter list still unreviewed (owner) |
| KI-04 | Code done: translation endpoint. Needs a real AI key to verify |
| KI-05 | Code done: officer name/phone on verified tracking |
| KI-06 / KI-07 | Code done on the API side; front-end work is with the front-end agent |
| KI-08 | Decided (D-13): taluk is text-based and read-only |
| KI-24 | Cause found on the owner's machine: `SARVAM_API_KEY` was missing. Use `GET /admin/diagnostics` to see this directly |
| KI-26 | Code done: IVR recording upload / allow-listed download. Needs a provider to verify end to end |
| KI-27 | P3 | Appointments: Sundays are closed and 40 per day by default (`APPOINTMENTS_PER_DAY`); no public-holiday calendar |
| KI-28 | P3 | A taluk officer cannot play audio or change anything (read-only by design) |

## Update: KI-12 to KI-16 code written (NOT verified against real services)
| ID | New state |
|---|---|
| KI-12 | Code done for Twilio (SMS, WhatsApp) and a generic webhook. Needs your Twilio/gateway account and, for Indian SMS, DLT registration. Tested only with a fake gateway |
| KI-13 | Code done: allow-listed host + basic auth. Not tested with a real Twilio/Exotel call |
| KI-14 | Code done: Redis counters with memory fallback. Tested with a fake Redis, not a real server |
| KI-15 | Backend done: HttpOnly cookie + CSRF header. The front end still stores the token itself until the front-end agent switches to cookies |
| KI-16 | Code done: concept/triple/English-summary matching. The synonym list is small; extend `CONCEPTS` in `services/duplicate_service.py` as real complaints show gaps |

## Update: S-13 (code written; NOT yet verified with real speech, microphone or phone)
| ID | State |
|---|---|
| KI-29 | Language auto-detect, finish word, cancel-discard, camera, voice choice, IVR audio are written and tested with a fake speech service. Real Sarvam accuracy for Kannada/Hindi finish words is unmeasured: add words with `FINISH_WORDS_EXTRA` |
| KI-30 | Outdoor silence detection (5 s of quiet with noise) lives in the front-end recorder; the backend only supplies the numbers (`capture-config`) |
| KI-31 | Voice catalogue names depend on the Sarvam account; the preview shows Sarvam's own error if a name is not offered |

## Free deployment and PostgreSQL (2026-12)
| ID | Sev | Issue | Workaround | Fix planned |
|---|---|---|---|---|
| KI-32 | High for real use | Render free has no persistent disk: original audio files and photos (`private_audio`, `media_uploads`) are lost on restart, redeploy or sleep. Database rows (text, tickets, audio records) stay in Neon. | Demo only, fake data. | Paid Render disk, Oracle free VM, or object-storage provider (new code) |
| KI-33 | Medium | Render free sleeps after 15 idle minutes; first request takes about 1 minute. The in-process SLA worker is not running while the service sleeps. | Open `/api/v1/ready` before a demo. | Paid instance |
| KI-34 | Medium | The demo runs with `ENV=development` and demo data because `ENV=production` refuses demo users. Demo logins (`Password@123`) are public. | Fake data only; change passwords in the UI before sharing widely. | Production bootstrap of a first admin |
| KI-35 | Medium | Backend tests run on SQLite only; two PostgreSQL-only bugs (timezone-aware timestamps, `DISTINCT` on JSON) were found only at deploy. The S-13c bundle had no `tests/helpers.py`; the older `helpers.py` on `main` has no `say`, so the S-06 to S-13 test files may not import from a clean checkout. | PostgreSQL run done manually once (contract check 75 OK). | PostgreSQL test run in CI; restore the full `tests/helpers.py` |
| KI-36 | Low | Neon: the direct (non-pooled) connection string must be used; the pooled string was not tested with this driver. | Turn "Connection pooling" off when copying the string. | Test or document the pooled setup |
| KI-37 | Medium | Sarvam credits are a one-time signup grant (docs say 100 rupees; other pages say 1,000), never expire, do not refill. When exhausted the API answers 402 and voice features fail. | Keep tests short; top up before an evaluation. | n/a |
| KI-38 | Low | 45 lint warnings remain (unused variables, `<img>` instead of `next/image`). | None needed. | Clean up with approval |

