# Security and privacy

## Roles and what each can do
| Role | Access |
|---|---|
| Citizen (no login) | Start a conversation (session token), upload own recording, confirm own complaint, track by ticket + last 4 digits of mobile |
| Employee | Only complaints **assigned to them**: read, status updates, work notes, evidence, recording playback |
| Supervisor | All complaints, reassign, manual review, duplicate review, close, analytics |
| Panchayat Admin / System Admin | Everything above + Panchayat identity, villages, wards, categories, departments, routing rules, employees, SLA run, audio deletion, audio access log |

## Authentication (officials only)
* Login by **username or 10-digit mobile** + password; same error for unknown user and wrong password; constant-time check against a dummy hash.
* 5 failed attempts lock the account 15 minutes (configurable); per-IP rate limit and nginx limit on the login URL.
* Citizen OTP and the universal OTP were **removed**. Citizen role cannot log in.
* bcrypt hashes. Policy: ≥10 characters, upper+lower case, digit. Admin-created users must change the password at first login.
* Tokens are checked against the database on every request: logout, password change or deactivation revokes them immediately (`token_version`).

## Complaint privacy
* All complaint, employee, admin and audio endpoints require a login; employees are restricted to assigned complaints (enforced in the service layer and tested).
* Public pages (`/public/track`, `/public/registry`) return ticket, category, village, status and generic timeline only: no names, phones, descriptions, officer names or audio.
* Citizen owner view requires ticket + last 4 digits; attempts are rate-limited per ticket and IP.

## Audio
* Stored under `PRIVATE_AUDIO_DIR` with random names, mode `0600`, never mounted as static files; type validated by magic bytes (not the client's MIME), size/duration limits, SHA-256 stored and verified on every read.
* Consent is mandatory and recorded (`consent_given`, `consent_at`) before anything is stored.
* Playback only through `GET /audio/{id}/stream` (Bearer, authorised, `Cache-Control: private, no-store`); each PLAY/DENIED/DELETE is logged in `audio_access_logs`.
* Retention: `AUDIO_RETENTION_DAYS` for linked recordings, `DRAFT_AUDIO_RETENTION_DAYS` for never-linked ones; `python -m app.cli purge-audio` (schedule daily) or admin endpoint. Deletion overwrites with zeros then unlinks and keeps metadata plus a DELETE log row.
* Original audio is never modified; transcripts are separate fields (`transcript_original`, `transcript_verified`).

## AI safety
* The LLM only recommends. Category must exist in the configured list; village/ward must exist in the database; a village is accepted only if the citizen's words contain it; landmarks must be grounded in the transcript; wards are never invented; no default village.
* A complaint exists only after the citizen's explicit confirmation (button or spoken yes during read-back).

## Production configuration
* `ENV=production` refuses to start with missing/short `SECRET_KEY` or wildcard CORS; demo seeding is forced off; OpenAPI docs are disabled; HSTS sent.
* No secrets in the repository. Docker compose requires `POSTGRES_PASSWORD` and reads `.env`.
* Logs never contain message text, transcripts or full phone numbers (SMS log shows `90******11`). nginx log format omits query strings.
* Telephony webhooks require `X-Webhook-Secret`; disabled in production without it.

## Residual risks
See README "Known limitations". Penetration testing and a data-protection review (DPDP Act) are still required before production.


## S-03 additions
* Abusive-language filter: admin-editable `blocked_words`; removes words only from the spoken/stored cleaned text. Evidence (audio, original transcript) is never modified.
* A complaint may now exist without a citizen mobile number or village (held for officer review). No SMS is queued without a number; owner tracking is refused for such complaints.
* The mobile number is spoken and read back aloud: a privacy risk in public places. The citizen can decline.
