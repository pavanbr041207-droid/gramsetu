# GramSetu - project progress report (for the PBL coordinator)

*Prepared at the end of session S-01. Every status is evidence-based; "not verified" means it could not be run in the build environment (no browser, no live provider access, no real recordings).*

## 1. What GramSetu is
A voice-first complaint system for Gram Panchayats. A citizen speaks a problem in Kannada, Hindi or English; the system keeps the original recording as evidence, understands the complaint, reads a cleaned summary back, and registers it only after the citizen says yes. Officials receive it, listen to the original audio, resolve it with evidence, and every step is audited. Core rule: even if the system cannot understand a voice, it must not lose what the citizen said.

## 2. Where the project stands
| Area | Status |
|---|---|
| Citizen conversation (hands-free microphone loop, spoken questions, spoken confirmation) | Implemented; backend tested; the loop itself not yet verified in a browser |
| Languages (automatic identification of Kannada/Hindi/English, mixed speech kept as spoken) | Implemented and tested with mocks; real accuracy not yet measured |
| AI understanding (department chosen from the Panchayat's own responsibilities, location validated against the database, nothing invented) | Tested with a fake AI; live model unverified |
| Evidence (private, hashed, immutable audio; officer playback; access log; retention) | Tested |
| Administration (routing, assignment, SLA escalation, duplicate suggestions, resolution evidence, dashboards) | Tested |
| Security (official login by username or mobile, lockout, role-based access, public pages without personal data) | Tested |
| Database upgrades (migrations 0001-0005) | Verified on the original project database: 41 complaints and 15 users preserved |

**Numbers.** 225 automated backend tests pass. 61 tracked requirements: 25 tested-pass, 5 implemented-not-verified, 11 partial, 16 planned, 4 not tested (see `REQUIREMENTS.md`).

## 3. Major improvements completed
Real multilingual speech recognition (Sarvam) replacing a mock; AI understanding with strict validation; automatic language identification; fully voice-driven flow with spoken name and mobile; original audio kept as evidence with officer review; secure role-based officer portal; automatic department assignment; database migrations that preserve existing data; deployment files; documentation and governance records.

## 4. Minor improvements completed
Public tracking by ticket and last four digits of the mobile; officer notification feed; manual-review queue; admin-editable departments, categories, routing, blocked words; Kannada/Hindi/English text throughout.

## 5. Gaps found in the latest review (owner's four-page notes and five-page specification)
* **P1 data-integrity bugs, fixed in S-05:** only the last recording of a multi-turn conversation was linked to the complaint; two silent recordings could file an empty complaint. Edit-one-answer, junk and silence prevention and spoken reminders were also added in S-05.
* **Required features not built yet:** animated logo, menu drawer with Admin/Employee/Taluk logins, language globe, single-screen layout, officer phone in tracking, hierarchy chart; Taluk role and monitoring; employee appointments and forwarding to admin; clickable analytics cards; photo delete/restore default; edit-one-answer by voice; strict abusive-language rewrite; officer translation to Kannada/Hindi/English; complainant photo.

## 6. Remaining work (approved order)
S-06 abusive-language rewrite and officer translation, S-07 citizen screen, S-08 complainant photo, S-09 admin portal, S-10 employee workflow, S-11 Taluk, S-12 end-to-end testing. Each session needs a recorded approval and ends with a test report.

## 7. Risks and what only the project owner can do
* Real-device testing (Chrome and phones, portrait and landscape) and real Kannada/Hindi/English recordings are needed to prove accuracy; a ready evaluation script exists (`scripts/eval_asr.py`).
* Personal data (voice, mobile numbers, planned photos) needs a data-protection review before real use; speech providers are paid and receive the audio.
* One provider key was exposed in chat and must be rotated.

## 8. Evidence locations
`REQUIREMENTS.md`, `TESTING.md`, `KNOWN_ISSUES.md`, `CHANGELOG.md`, `docs/AI_API_INVENTORY.md`, `docs/IMPLEMENTATION_REPORT.md`, `docs/prompts/` (source specifications).
