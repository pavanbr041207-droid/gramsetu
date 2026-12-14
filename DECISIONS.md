# Decisions

Owner = the project owner (Pavan). "Approved" means stated in conversation; exact dates were not recorded for the earliest ones (recorded as 2026-11 = November 2026).

| ID | Decision | Options considered | Consequences | Status |
|---|---|---|---|---|
| D-01 | Sarvam AI is the primary provider for speech (saaras:v4), understanding (sarvam-105b) and optional voice (bulbul:v3); OpenAI/Anthropic/Ollama are replaceable fallbacks | Sarvam, OpenAI Whisper, Google STT, Gemini, local Qwen | Best fit for Kannada/Hindi; paid; audio leaves the device. Providers stay swappable (`providers/ai.py`). Qwen via Ollama can only do the text step. | Approved 2026-11 |
| D-02 | Automatic language identification is the default; a manual language choice is optional and overrides it | Mandatory selector; auto only; auto + manual | Better for low-literacy users; accuracy unmeasured (needs `scripts/eval_asr.py`) | Approved 2026-11 (S-04) |
| D-03 | First greeting is spoken in all three languages, phone language first | Phone language only | Slightly longer greeting; no wrong-language start | Approved 2026-11 (S-04) |
| D-04 | Conversation language switches only after two consecutive turns in another language, or on manual choice | Switch on every turn; never switch | Avoids flip-flop; a real switch is delayed by one turn | Approved 2026-11 (S-04) |
| D-05 | Mixed speech: start with Sarvam `transcribe` mode; decide `codemix` from evaluation on owner recordings | codemix now; transcribe now | Default is the known-good mode; revisit after data | Approved 2026-11 (S-04); revisit |
| D-06 | Mobile number is asked aloud with digit read-back but may be skipped (declined or failed twice); complaint then has no number | Required; optional | Never loses a complaint; those citizens get no SMS and no owner tracking | Approved 2026-11 (S-03) |
| D-07 | The AI chooses the department from admin-written responsibilities; the citizen is never asked to choose; undecidable cases go to OTHER and officer review | Ask citizen; keyword rules | Needs good responsibilities text; accuracy unmeasured | Approved 2026-11 (S-03) |
| D-08 | Abusive language is handled by an AI rewrite with safeguards (meaning, names, allegations preserved; uncertainty flagged; citizen confirms); the word list is only a detection hint | Delete listed words; AI rewrite | Deleting words breaks sentences and can alter meaning. Needs a real LLM and a test set; quality unverifiable offline. | Approved 2026-11; implement in S-06 |
| D-09 | Silence handling: two spoken reminders, then pause with resume; session kept 10 minutes; nothing deleted or filed from silence. Speech that cannot be transcribed is filed for an officer only when speech was actually heard | Auto-reject; auto-file | Protects slow speakers; supersedes the earlier "auto reject" note and the S-03 "two empty clips are filed" rule | Approved 2026-11; implement in S-05 |
| D-10 | Browsers cannot speak before a user tap, so the spoken "choose language / use the mic" instruction plays after the first tap and is also shown as text | Autoplay (blocked by Chrome) | One unavoidable tap | Accepted 2026-11; implement in S-07 |
| D-11 | Original logo drawn by the assistant (a bridge joining village houses and a speech wave; green and saffron) unless the owner supplies one | Owner logo; assistant logo | Replaceable asset | Approved 2026-11; implement in S-07 |
| D-12 | The assigned officer's name and phone are shown only to a citizen who has verified with ticket + last 4 digits | Never; to anyone with the ticket | Privacy of officers; citizens without a number cannot see it | Approved 2026-11; implement in S-07 |
| D-13 | Taluk monitoring needs real separation between Panchayats (tenancy) | Aggregate view only; full scoping | Large change with migration; decide details in S-11 | Open (S-11 proposal) |
| D-14 | Complainant photo is optional, skippable by voice, consent recorded, private storage, officers only, 90-day retention, no face recognition | Mandatory; optional | Sensitive personal data; legal review (DPDP) before production | Approved 2026-11 (retention 90 days); implement in S-08 |
| D-15 | Records live at the repository root as required by the governance prompt; long-form docs stay in `docs/` | | | Approved 2026-11 (S-01) |
| D-16 | S-02a (Gemini as first provider) is deferred until the owner chooses scope (speech and/or understanding) and a data policy (free tier must not be used for real citizens) | | | Open |
| D-17 | Branches: one feature branch per session from the previous session; the owner merges to `master` | | | Approved 2026-11 |
| D-18 | Slow or brief genuine speech is never rejected: junk rules are hard (filler, repetition, gibberish, no letters) or soft (a single unexplained word); two content words or one clear problem word pass; the browser's own speech-detected flag decides whether a clip counts as speech | Minimum word counts; AI only | Fewer false rejections; some noise may reach officer review | Implemented S-05 |
| D-19 | Officers see every recording of a conversation, expanded and labelled by purpose; a corrected problem statement is highlighted with its own player; the final complaint text is the citizen-approved one | Show only the first clip; collapsed list | Longer panel (scrolling fix planned in S-09) | Implemented S-05.1 (owner feedback) |
| D-20 | Deliver ONE zip file (`GramSetu.zip`, the complete project, same name every time) instead of separate patch zips and bundles; it never contains `.env`, databases, recordings, dependencies | Patch zips + full zip + git bundle | Unzipping over the project is safe; no git history is delivered | Approved 2026-11 (owner instruction, `OWNER_INSTRUCTIONS.txt` A5) |
| D-21 | Noise handling: the browser's own noise cancellation + speech-band voice detection against the room's noise level for the auto-stop; the stored original is never filtered; a mild denoised COPY goes to the speech service; clips whose peak is below -50 dB are silence and are not transcribed | Filter the recording itself; rely on the provider | Original stays evidence; some very quiet genuine speech (< -50 dB peak) would be treated as silence | Implemented S-05.3 (owner request: noise cancellation) |
| D-22 | `docs/prompts/UNIVERSAL_MASTER_PROMPT.md` (governance + credit-efficient prompt) is the prompt in force. Tests/verification only after the owner approves the exact command; statuses IMPLEMENTED, VERIFIED, NOT TESTED, BLOCKED, KNOWN ISSUE; ZIP plan stated at session start and contents/exclusions before packaging | Keep running the suite every session | Less assurance per session, lower cost; unapproved work stays NOT TESTED | Approved 2026-11 (owner instruction A7) |

## D-13 (decided, S-11): Taluk design
A taluk is NOT a separate table. It is the `taluk` text of a village or Gram Panchayat. A `TALUK_OFFICER` account carries that text in `users.taluk` (case-insensitive match) and gets a READ-ONLY view of every complaint in the taluk. One database, one code path, no data migration. Reason: the project serves one Panchayat today; a full hierarchy (taluk > panchayat > village entities) can be added later without breaking this. Owner can revisit.

## D-17 (S-12): Speech failures are diagnosed by the server
`GET /admin/diagnostics` reports provider settings, whether a key is set (never the key) and the last 24 hours of transcription errors with plain-language hints. Reason: the owner lost time to a missing `SARVAM_API_KEY` that looked like an audio fault.

## D-23 (2026-12): Free demo hosting on Vercel + Render + Neon
Front end on Vercel Hobby (root `apps/web`), backend on Render free (Docker, `render.yaml`), database on Neon free PostgreSQL. Reason: no cost and no card for a college submission. Consequences: KI-32 to KI-34. Not suitable for real citizens (no persistent audio storage, sleeps when idle). The Vercel "multi-service" import is not used; the backend is not hosted on Vercel.

## D-24 (2026-12): Timestamps are stored as naive UTC
A `DateTime` type decorator converts timezone-aware values to naive UTC before saving, instead of changing 38 columns and writing a migration. Reason: PostgreSQL (asyncpg) rejects aware values for `TIMESTAMP WITHOUT TIME ZONE`. Values read back stay naive UTC, as on SQLite.

## D-25 (2026-12): Demo spoken replies use the browser voice
`TTS_PROVIDER=browser` on the deployment so spoken replies cost nothing; Sarvam is used only for speech recognition and understanding. Switch to `sarvam` to use the chosen Bulbul voice (paid per character).

## D-26 (2026-12): Public name in the README and documents
The README and documents call the project **GramSetu Complaint Portal** (conversational UI). The application's own screens still say "GramSetu" (a front-end change needs the owner's approval). The live demo link is shown at the top of the README, and the demo logins are listed there because the demo holds fake data only.
