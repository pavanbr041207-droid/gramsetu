# Quality checklist (definition of done)

A requirement is done only when all apply:
- [ ] Implemented in every layer (database, backend, frontend) - no placeholder controls or mocked behaviour
- [ ] Server-side validation and authorisation; safe errors; no secrets or personal data in logs
- [ ] Loading, empty, success and error states for every user-facing action; network-failure behaviour considered
- [ ] Original audio, transcripts and other evidence never modified or silently replaced
- [ ] Citizen-facing text exists in Kannada, Hindi and English
- [ ] Migration written, tested on a copy of real data, rollback or recovery noted
- [ ] Automated tests added (success, failure, access control); full suite green; no test weakened
- [ ] `tsc` clean, `eslint` 0 errors, `next build` passes
- [ ] The real product was run where possible; what could not be run is stated
- [ ] Accessibility: touch targets, contrast, keyboard focus, reduced motion
- [ ] Secret scan of tracked files and of the zip; `.env`, databases, audio and dependencies excluded
- [ ] Records updated: `REQUIREMENTS.md`, `TASKS.md`, `CURRENT_STATUS.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md`, `TESTING.md`, `AI_AGENT_LOG.md`
- [ ] Status stated with evidence words only

Release (production) additionally: provider keys rotated and set in the environment; real-speech acceptance test passed; real-device test matrix passed; penetration test; data-protection (DPDP) review; backup and restore drill; retention jobs scheduled.
