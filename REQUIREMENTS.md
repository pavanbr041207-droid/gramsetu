# Requirements and evidence

IDs are stable. **Source:** P1-P5 = pages of `docs/prompts/SPEC_4_...`; N1-N4 = `docs/prompts/SPEC_3_...`; S1-S8 = stages in `docs/prompts/SPEC_2_...` and the first master specification; S-03/S-04 = approved sessions. **Class:** CORE, MANDATORY SAFEGUARD, APPROVED ENHANCEMENT, FUTURE BACKLOG, OUT OF SCOPE. **Status** uses evidence-only words (see `AGENTS.md`). "Evidence" states what was actually run. Updated: S-05 (baseline = S-05 code).

| ID | Requirement | Source | Priority | Class | Status | Evidence / gap | Session | Decision |
|---|---|---|---|---|---|---|---|---|
| CIT-01 | Minimise screen touching; most of the process by voice | P1.1, N1.1 | Critical | CORE | PARTIAL | S-03 hands-free loop after taps; two taps today (consent + mic); not browser-verified | S-07 (single tap), S-12 | D-09 |
| CIT-02 | Wait for speech; one or two voice reminders; then pause/terminate safely; retry/resume; never silently reject a genuine complaint | P1.2, P5.4 | Critical | CORE | IMPLEMENTED — NOT VERIFIED | Backend pause/resume, no filing of silence, 10-minute resume window TESTED — PASS; two spoken reminders then pause are in the page code (build/lint only) | S-05; verify S-12 | D-09 |
| CIT-03 | Active audio monitoring; auto-send when finished; thinking state; next question automatically | P1.3, N1.3 | Critical | CORE | IMPLEMENTED — NOT VERIFIED | `recorder.ts` silence detection, `VoiceComplaintFlow.tsx`; typecheck/build only | S-03; verify in S-12 | |
| CIT-04 | Opening voice instruction: choose language, then use the mic (short) | P1.4, N1.4 | High | CORE | PARTIAL | Greeting spoken after first tap; no "choose language" instruction; browsers cannot speak before a tap | S-07 | D-10 |
| CIT-05 | Tidy navigation, globe/language button, no overlap, fit the page without scrolling | P1.5, N1.5 | High | CORE | NOT TESTED | Owner reported overlapping icons on an earlier build; no layout work done; cannot test here | S-07 | |
| CIT-06 | Animated Gram Setu logo on open and reload, then go to the complaint page | P2.1, N2.1 | High | CORE | PLANNED | No logo exists | S-07 | D-11 |
| CIT-07 | Unique complaint ID | P2.2 | Critical | CORE | TESTED — PASS | Backend tests (random 6-digit ticket numbers) | | |
| CIT-08 | Complaint tracking and status | P2.2 | Critical | CORE | TESTED — PASS | `public.py` tests (API); page not browser-verified | | |
| CIT-09 | Assigned officer's contact number, with privacy controls | P2.2 | Critical | CORE | PLANNED | Owner view hides officer today | S-07 | D-12 |
| CIT-10 | Appointment details visible to the citizen | P3.A.3 | High | CORE | PLANNED | | S-10 | |
| CIT-11 | Hierarchy State > District > Taluk > Gram Panchayat > Gram Setu shown | N2, P2.3 | High | CORE | PLANNED | District/taluk/state are text fields only | S-07 (display), S-11 (entities) | D-13 |
| CIT-12 | Menu icon top-left opening a vertical drawer: Admin, Office Employee, Taluk login | P2.4, N2 | High | CORE | PLANNED | One login page for all official roles | S-07 | |
| CIT-13 | Complainant photo capture before the complaint, with consent, alternative, restricted access, retention | P5.5 | High | APPROVED ENHANCEMENT | PLANNED | | S-08 | D-14 |
| CIT-14 | Citizen identity of the Panchayat on the homepage (name, village, leader, photo, languages) | S1 | Critical | CORE | TESTED — PASS | Stage 1 tests (API) | | |
| AI-01 | Real speech-to-text (no mock) via replaceable providers | S2, P5.1 | Critical | CORE | IMPLEMENTED — NOT VERIFIED | Sarvam saaras:v4 with OpenAI fallback; request shapes tested against mocked HTTP; owner reported live output on earlier defaults | | D-01 |
| AI-02 | Automatic language identification; manual selection respected | S2.2, P5.1 | Critical | CORE | IMPLEMENTED — NOT VERIFIED | S-04 tests with mocks (23 cases); real accuracy NOT TESTED | S-04 | D-02, D-03, D-04 |
| AI-03 | Mixed-language speech preserved and understood | S2.3, P5.1 | High | CORE | PARTIAL | Kept verbatim and understood with a fake AI; real accuracy NOT TESTED; codemix mode undecided | `scripts/eval_asr.py` | D-05 |
| AI-04 | AI understanding with strict validation, never invents location/category | S2, S3 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Stage 2 and S-03 tests with fake AI; live model unverified | | |
| AI-05 | Department chosen by AI from configured responsibilities; automatic assignment | N: dept | Critical | CORE | TESTED — PASS | S-03 tests (fake AI) | S-03 | D-07 |
| AI-06 | Follow-up questions only when information is missing | S3.2 | High | CORE | TESTED — PASS | Tests | | |
| AI-07 | Read-back and explicit confirmation before registration | S3.2, S3.5 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Tests: no registration without a spoken/button yes | | |
| AI-08 | Preserve the first original recording; never overwrite; link to complaint | P5.2 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Every speech-bearing clip of a conversation is linked in order; first complaint clip is primary; silent clips stay unlinked drafts; access control and retention tested; admin screen lists every clip labelled by purpose and highlights the corrected problem statement (S-05, S-05.1) | S-05 |  |
| AI-09 | Original transcript and corrected transcript stored separately | P5.2 | High | MANDATORY SAFEGUARD | TESTED — PASS | Stage 3 tests | | |
| AI-10 | Edit one previously given answer, keep the rest, no duplicate complaint | P5.3 | Critical | CORE | TESTED — PASS | Spoken or button edit of problem, village, landmark, name or number; other answers kept; one complaint only; Kannada/Hindi/English field words (API tests; page chips not browser-verified) | S-05 |  |
| AI-11 | Junk, silence and accidental input are not registered; more retries; resume | P5.4 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Silence, accidental clips, filler, repetition and gibberish never registered; retries; pause and resume; speech that cannot be used goes to an officer; brief genuine speech accepted; a few words naming no problem are asked about again (API tests; S-05, S-05.1) | S-05 | D-09 |
| AI-12 | Strict multilingual abusive-language detection and respectful rewrite with safeguards | P5.6 | Critical | MANDATORY SAFEGUARD | PARTIAL | AI told to drop abusive words; admin word list deletes tokens (breaks sentences); no meaning/allegation checks or uncertainty flags (KI-03) | S-06 | D-08 |
| AI-13 | Complaints readable by officials in Kannada, Hindi or English | P2.2, N2 | Critical | CORE | PARTIAL | English translation only (`summary_translation_en`) | S-06 | |
| AI-14 | Spoken name and mobile with digit-by-digit read-back | S-03 | High | APPROVED ENHANCEMENT | TESTED — PASS | Parser tests; real Kannada digit recognition NOT TESTED | | D-06 |
| AI-15 | Server voice (text to speech) for the assistant | S-03 | High | APPROVED ENHANCEMENT | IMPLEMENTED — NOT VERIFIED | Sarvam bulbul:v3 request shape tested with mocks | | |
| AI-16 | Speech-service failure is explained honestly and the recording is kept | S-04 | High | MANDATORY SAFEGUARD | TESTED — PASS | Tests | | |
| ADM-01 | Panchayat name, leader name and photo, district, taluk shown to citizens | P2.5 | High | CORE | TESTED — PASS | Stage 1 tests | | |
| ADM-02 | State configurable | P2.5 | Medium | CORE | PLANNED | Column exists; admin form/API omit it (KI-08) | S-09 | |
| ADM-03 | Photo management: add, replace, delete, restore default icon, error handling | P4.3 | Medium | CORE | PARTIAL | Add and replace tested; delete/default missing | S-09 | |
| ADM-04 | Add employee with name, phone, department; validation | P4.1 | Critical | CORE | PARTIAL | API tested; no form on the page | S-09 | |
| ADM-05 | Seven analytics cards clickable with matching filtered lists | P4.2 | Critical | CORE | PLANNED | Cards are static; Audio failure and SLA lists need new filters | S-09 | |
| ADM-06 | Department-wise reports and statistics | P2.5 | High | CORE | PARTIAL | Workload table only; no lists/export | S-09 | |
| ADM-07 | Independent scrolling for complaint list and detail | P4.4 | High | CORE | PARTIAL | List scrolls; detail panel does not | S-09 | |
| ADM-08 | Appointment desk with dates and times | P2.5 | High | CORE | PLANNED | | S-10 | |
| ADM-09 | List of complaints forwarded by employees, with reasons | P2.5, P3.A.4 | High | CORE | PLANNED | | S-10 | |
| ADM-10 | Configurable departments, categories, routing rules, villages, wards | S4 | Critical | CORE | TESTED — PASS | Tests | | |
| ADM-11 | Manual review queue for unclear complaints | S3 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Tests | | |
| ADM-12 | Duplicate suggestions (humans decide) | S4.8 | Medium | APPROVED ENHANCEMENT | TESTED — PASS | Tests | | |
| EMP-01 | Employee sees only complaints for their department/assignment | P3.A.1 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Ownership tests | | |
| EMP-02 | Written resolution, status updates, preserved history | P3.A.2 | Critical | CORE | TESTED — PASS | Lifecycle and audit tests | | |
| EMP-03 | Appointments: auto date/time/serial, no duplicates, reschedule/cancel | P3.A.3 | High | CORE | PLANNED | | S-10 | |
| EMP-04 | Forward complicated complaint to Admin with mandatory reason and history | P3.A.4 | High | CORE | PLANNED | | S-10 | |
| EMP-05 | Officer plays the original audio inside the complaint | P5.2 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | API tests; panel not browser-verified | | |
| TAL-01 | Taluk role with jurisdiction-limited access | P3.B.1 | High | CORE | PLANNED | No Taluk role; all queries are single-Panchayat | S-11 | D-13 |
| TAL-02 | Monitor all Panchayats under the Taluk | P3.B.1 | High | CORE | PLANNED | | S-11 | |
| TAL-03 | Overall and department-wise totals and resolved counts, with lists | P3.B.2 | High | CORE | PLANNED | | S-11 | |
| SEC-01 | Official login by username or mobile, lockout, revocation, password policy | S5 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | 34 security tests | | |
| SEC-02 | Role-based access for Admin and Employee; Taluk added later | P-tech | Critical | MANDATORY SAFEGUARD | PARTIAL | Admin, Supervisor, Employee tested; Taluk missing | S-11 | |
| SEC-03 | Audio private, authenticated playback, access log, retention, secure delete | S3, S5 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Tests | | |
| SEC-04 | Public pages without personal data or audio | S5 | Critical | MANDATORY SAFEGUARD | TESTED — PASS | Tests | | |
| SEC-05 | Audit trail for changes, forwarding, resolution | P-tech | High | MANDATORY SAFEGUARD | PARTIAL | Status/assignment/review audited; forwarding and appointments not built | S-10 | |
| SEC-06 | Secrets only in environment variables; none in code or packages | P-tech | Critical | MANDATORY SAFEGUARD | TESTED — PASS | `git grep` scan and zip check each session | | |
| SEC-07 | Photo: consent, restricted access, retention, no face recognition | P5.5 | High | MANDATORY SAFEGUARD | PLANNED | | S-08 | D-14 |
| QA-01 | Backend automated tests | P-tech | Critical | CORE | TESTED — PASS | 158 tests pass | | |
| QA-02 | Real-browser and device testing (voice loop, layout, orientation) | P-tech | Critical | CORE | NOT TESTED | No browser in the build environment | S-12 (owner) | |
| QA-03 | Real Kannada/Hindi/English speech accuracy measurement | S8 | Critical | CORE | NOT TESTED | `scripts/eval_asr.py` ready; needs owner recordings | S-12 (owner) | |
| QA-04 | Responsive and orientation testing | S7 | High | CORE | NOT TESTED | | S-07, S-12 | |

## Summary

Counts are derived from the table above and must be refreshed every session.

| Status | Count |
|---|---|
| TESTED — PASS | 25 |
| PLANNED | 16 |
| PARTIAL | 11 |
| IMPLEMENTED — NOT VERIFIED | 5 |
| NOT TESTED | 4 |
| **Total** | **61** |
