# BACKEND INTEGRATION REPORT

Front end merged: `GramSetu_Frontend_Final.zip` (48 files, all under `apps/web`) over the S-13 backend. Backend: migration 0007, **306 backend tests pass**.
Method: unzipped, `npm install`, ran the four front-end checks, started the real API (fresh database, demo data), compared every front-end call and response with `types.ts`, and ran a live smoke of the main flows. Browser checks were not possible in this environment (no browser): they are listed as NOT TESTED.

## 1. Front-end tool output (real)

| Command | Result |
|---|---|
| `npm install` | OK: 365 packages, no errors (eslint 9.39.5 deprecation warning only) |
| `npx tsc --noEmit` | **OK: 0 errors** |
| `npm run build` | **OK** (Next 16.4.3, Turbopack, production build completed) |
| `npm run test:vad` | **OK: 9 of 9 passed** |
| `npm run lint` | **5 errors, 8 warnings** (details in section 4; nothing fixed in `apps/web`) |

## 2. Contract table

Method: `scripts/contract_check.py` (new, in the zip) calls the live API and compares each response with the interfaces in `types.ts`: **75 OK, 0 MISMATCH, 2 SKIP** (the 2 skips were covered separately, see below). All **91 distinct API calls** in `api.ts` match a backend route by path and method (`/work` route check; 3 calls with a variable last segment were confirmed by hand: `POST|DELETE /admin/panchayats/{id}/logo|leader-photo`, `POST /appointments/{id}/confirm|complete|cancel`).

| Area | Result |
|---|---|
| CORS for `http://localhost:3000` and `http://127.0.0.1:3000` (preflight with Authorization + Content-Type, POST/PUT/PATCH/DELETE) | OK |
| `POST /auth/login`: `role`, `full_name`, `must_change_password`; `taluk` for TALUK_OFFICER | OK |
| Error bodies carry `code` and `params`; every code the UI uses exists: LOGIN_INVALID, LOGIN_LOCKED (+`retry_after_seconds`), RATE_LIMITED, PASSWORD_WEAK, PASSWORD_SAME_AS_OLD, AUTH_EXPIRED, FORBIDDEN_ROLE, FORBIDDEN_TALUK, TICKET_NOT_FOUND, TICKET_LAST4_MISMATCH, SESSION_NOT_FOUND, SESSION_EXPIRED, AUDIO_TOO_LARGE, AUDIO_UNSUPPORTED, IMAGE_TOO_LARGE, IMAGE_UNSUPPORTED, THEME_VERSION_CONFLICT, THEME_LOW_CONTRAST, THEME_LANG_INCOMPLETE | OK (live: each code produced and checked; IMAGE_TOO_LARGE with a 6 MB photo, AUDIO_TOO_LARGE with a 26 MB clip and a too-long clip) |
| `GET /panchayat/public` (selected_village, categories, villages, languages, stt_available, theme), `GET /theme/public` | OK |
| `POST /conversation/session` with `language:"auto"`, `language_hint`, `lock_language`; session has `turns[]`, `speech_segments`, `photo_count` | OK |
| `POST /conversation/photo` -> `{id, file_size, count}`; `DELETE /conversation/photo/{id}?session_token=` -> `{count}` | OK |
| `GET /public/track/{ticket}` fields, no personal data | OK |
| `POST /public/track/{ticket}/verify` adds officer name, designation, phone | OK (live: Pooja Patil, SANITATION Field Officer, phone) |
| Appointments (citizen): shape, 422 bad date, 409 full day | OK (422 live; 409 full-day covered by pytest) |
| `POST /public/track/{ticket}/photo`: 400 no consent, 409 over 3 | OK |
| `GET /panchayat/hierarchy` | OK |
| `GET /registry` | **Prompt text is wrong, code is right.** The path is `GET /public/registry` (backend and `api.ts` agree). `GET /registry` is 404. No change needed. |
| IVR `POST /telephony/simulate-call` DIAL: `step, system_speech, speech_segments[], recording_notice, session_token, twiml_xml` | OK (`IVRStepResult` is declared in `api.ts`, not `types.ts`, so the script skipped it; fields checked by hand) |
| IVR `POST /telephony/recording-upload` -> `{call_sid, turn_result, twiml_xml}`, `turn_result` has the 6 fields | OK |
| `GET /complaints` filters `search, priority, escalated, status`; `GET /complaints/{id}/translation?lang=` | OK (translation returns 503 without an AI provider; shape not testable here) |
| Cards `total, pending, resolved, overdue, review, department:<id>, employee:<id>`; `department_workloads[].department_id`, `employee_performance[].employee_id` | OK |
| SUPERVISOR: `GET /admin/employees`, `GET /appointments`, `GET /appointments/admin-desk` | OK |
| Admin endpoints list (reports, form options, taluk officers, active/reset password, notifications, retry, diagnostics, photo/audio purge, photo/logo delete, voices, preview, voice, theme GET/PUT/reset/history, `state` on panchayat PUT) | OK: routes exist with the right methods. Preview/notifications/translation need real services (see not verified) |
| Taluk: `/taluk/names`, `/summary`, `/tree`; TALUK_OFFICER read only and limited to the taluk | OK (live: status change 403, admin analytics 403, own complaint readable) |
| Official opens a citizen photo (URL built as the UI does: `/api/v1/attachments/files/...` with Bearer) | OK (200 image/png; anonymous 401) |

## 3. Smoke list

| # | Check | Result |
|---|---|---|
| 1 | Citizen registers (name, mobile, village, complaint), gets a ticket; turns in order | **PASS** through the API with typed answers (ticket issued, turns alternate assistant/citizen in order). Real voice: NOT TESTED |
| 2 | Cancel before registration deletes everything | **PASS** via API: state CANCELLED, photos 0, one turn left. **Bug found and fixed**, see section 5 |
| 3 | Track: officer line, book a visit, add a photo | **PASS** via API. Screens: NOT TESTED |
| 4 | Admin saves theme; bad contrast refused; second admin gets conflict | **PASS** via API (200, 422 THEME_LOW_CONTRAST, 409 THEME_VERSION_CONFLICT). "Home page changes after reload": NOT TESTED in a browser; see section 4 item F4 (cache) |
| 5 | Admin picks a voice after hearing the sample | List and choose: **PASS**. Preview: **NOT TESTED** (needs `TTS_PROVIDER=sarvam` and a key; without them the API answers 503 with the reason, which the UI should display) |
| 6 | Employee confirms, completes, forwards; supervisor assigns | **PASS** via API (all five transitions) |
| 7 | Taluk officer lands on the read-only taluk page, cannot open the dashboard | API side **PASS**. Routing: NOT TESTED |
| 8 | IVR page: dial, three-language greeting, record, ticket | Dial/greeting/typed flow **PASS** (ticket issued). Recording upload accepted (HTTP 200). Real recorded sentence: NOT TESTED |
| - | Browser checks at 360, 768, 1280 px | NOT TESTED |

## 4. Front-end changes needed (nothing edited in `apps/web`)

| # | File | What is wrong | Exact change |
|---|---|---|---|
| F1 | `src/components/SLAProgressBar.tsx` lines 32 and 36 | Lint error `react-hooks/purity`: `Date.now()` is called during render (twice) | Read the clock once with `const [now] = React.useState(() => Date.now())` (or `useMemo`) and use `now` on both lines. If the bar should tick, update it in a `useEffect` interval |
| F2 | `src/components/VoiceComplaintFlow.tsx` lines 115, 122, 134 | Lint error `react-hooks/refs`: a ref `.current` is read during render | Read the ref inside an effect or event handler, or copy the value into state; do not touch refs in the render body |
| F3 | `src/components/VoiceComplaintFlow.tsx` line 263 | Warning `exhaustive-deps`: `applySession` missing from the effect dependencies | Add `applySession` (wrap it in `useCallback`) or move it inside the effect |
| F4 | `src/lib/api.ts` `getThemePublic()` | `GET /theme/public` is cacheable for 60 s, so a theme saved by the admin may take up to a minute to show on a reload | Call it with `fetch(..., { cache: 'no-cache' })` so the browser revalidates every time (the ETag makes it a cheap 304). Backend alternative already added: set `THEME_CACHE_SECONDS=0` in `apps/api/.env` |
| F5 | `src/app/official/dashboard/page.tsx:247`, `src/app/official/settings/page.tsx:89,141`, `src/components/PanchayatHeader.tsx:67`, `src/lib/speech.ts:66` | Warnings: unused variables (`review`, `_drop`, `e`) and two unused `eslint-disable` lines | Remove the unused variables and the two stale `eslint-disable` comments |
| F6 | `api.ts` / voice-preview screen | `GET /admin/voices/preview` answers 503 or 502 with a `detail` explaining why (no Sarvam key, or Sarvam's own message) | Show `detail` to the admin instead of a generic failure |
| F7 | Recorder (`recorder.ts`, `vad.ts`) | Known gap, not a bug: silence stop is about 2 s, not the owner's 5 s noise-adaptive rule; no finish-word check | Needs the owner's approval to edit the frozen files. Use `GET /conversation/capture-config` and `POST /conversation/finish-check` as described in `FRONTEND_MERGE_NOTE.md` |

Also noted, no change needed: the UI does not reference `SESSION_EXPIRED` by name (it relies on status 410), which still works. Backend `MAX_AUDIO_SECONDS` is 300 while `capture-config` says 120; the recorder follows neither yet.

## 5. Backend changes made during the merge

1. **Cancel left the citizen's own cancel sentence in the saved text** (found by the live smoke; the unit test did not catch it because database autoflush is off). `discard()` now flushes first. Result: after "never mind" exactly one turn remains, the cancel notice. New regression test.
2. **`THEME_CACHE_SECONDS`** setting (default 60, the written spec). `0` sends `Cache-Control: no-cache` so a saved theme shows on the next reload. New test.
3. **`scripts/contract_check.py`**: the repeatable front-end/back-end contract check described above. Run it with the backend up: `python scripts/contract_check.py`.

No front-end-visible field, status code or `detail` string changed.

## 6. Not verified anywhere

Real Sarvam audio, finish-word accuracy, outdoor noise, real microphone and browser behavior, real phone calls, SMS/WhatsApp, Redis, voice preview audio, AI translation output, native-speaker review of the Kannada and Hindi wording, the 360/768/1280 px layouts.
