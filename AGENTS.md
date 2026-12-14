# AGENTS.md - instructions for contributors and AI agents

Read first: `docs/prompts/UNIVERSAL_MASTER_PROMPT.md` (the prompt in force: governance + credit-efficient), `OWNER_INSTRUCTIONS.txt` (the owner's standing instructions), `CURRENT_STATUS.md`, `TASKS.md`, `REQUIREMENTS.md`, `DECISIONS.md`. The full operating rules are in `docs/prompts/GOVERNANCE_PROMPT.md`; this file is the short version.

## Credit-efficient rules (mandatory; owner instruction "Use this from now")
* Read the governing files once per session; inspect only what the approved work needs; reuse existing code and valid results; group related edits; no speculative debugging; concise notes and reports; no long dumps.
* **No test or verification command is run by default.** Before any, show the exact command, what it checks and why; wait for explicit approval; propose the smallest non-overlapping set; never rerun passing checks on unchanged code. Unapproved work is reported NOT TESTED.
* Statuses: IMPLEMENTED, VERIFIED, NOT TESTED, BLOCKED, KNOWN ISSUE.
* State at session start when the final ZIP is expected; before packaging state contents and exclusions; verify only that the zip exists, opens and contains the intended files.

## Session workflow (mandatory)
1. Inspect the repo and records (read-only).
2. Present a **session proposal**: ID and baseline, tasks and requirement IDs, approach and files, assumptions and external services, risks, whether migrations/credentials/paid services/notifications/deployment are involved, tests, deliverables and verification limits.
3. **Wait for explicit approval.** Approval covers only the proposed scope. Ask again before: destructive data operations, production migrations, credential or access-policy changes, paid-service activation, real notifications, deployment, force-push or history rewrite.
4. Work on a feature branch (`feature/sNN-name`); create a checkpoint branch first for substantial work. **Never merge to `master`; the owner merges.**
5. Cycle: inspect, implement, fix clear errors, then propose (do not run) the smallest useful verification and wait for approval; document.
6. End of session: update records (`CURRENT_STATUS.md`, `TASKS.md`, `REQUIREMENTS.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md`, `TESTING.md`, `AI_AGENT_LOG.md`), run tests and the secret scan, package, then stop and report. The next session needs its own approval.

## Status words (evidence only)
Current: `IMPLEMENTED`, `VERIFIED`, `NOT TESTED`, `BLOCKED`, `KNOWN ISSUE` (`PLANNED` for work not started). Older records use `TESTED — PASS` (= VERIFIED), `IMPLEMENTED — NOT VERIFIED` (= IMPLEMENTED + NOT TESTED), `PARTIAL` (= IMPLEMENTED + KNOWN ISSUE). Never claim more than the evidence shows. A passing build is not a working user journey.

## Coding standards
* Backend: Python 3.12, FastAPI, async SQLAlchemy, Pydantic validation, Alembic migrations for every schema change (test upgrade on a copy of real data). Services hold logic; endpoints are thin. Every endpoint has server-side authorisation and a test.
* Frontend: Next.js 16 (read `apps/web/node_modules/next/dist/docs/` before using new APIs), React 19, TypeScript, Tailwind. `tsc` clean and `eslint` 0 errors before reporting. All text in three languages (`lib/ui.ts`).
* Tests: `pytest` from the repo root (fakes/mocks for AI providers, real ffmpeg where installed). Never delete or weaken a test to pass; never replace real behaviour with a mock.
* AI output is a recommendation: validate against the database, never invent locations/categories/facts, never register without the citizen's confirmation.
* Original audio and original transcripts are evidence: never modified, never silently replaced.

## Safety rules
* Secrets only in environment variables / local `.env` (git-ignored). Never print, log, commit or document a key. A key pasted in chat is compromised: tell the owner to rotate it.
* Scan before packaging (`git grep` for key patterns; check the zip). Exclude `.env`, databases, `node_modules`, virtual environments, `private_audio/`, `media_uploads/`.
* No fake functionality, placeholder buttons or invented data. Be explicit about what could not be verified here (no real browser, no provider keys, no real recordings).

## Working with the owner (mandatory, added 2026-12)
* **Answer the question that was asked first.** A yes/no question gets a yes or a no, then a short explanation. Do not start editing files because the answer reveals work to do.
* **Propose, then wait.** Before changing or creating any file, state what will change and what will not, and wait for the owner's explicit approval. Approval covers only the proposed scope. This applies to documentation as much as to code.
* Quote evidence, not hopes: say what was checked here and what the owner reported (the agent has no real browser, microphone or phone).

## Branches and hosting (added 2026-12)
* The GitHub default branch is **`main`** (older text above says `master`). Work on a `feature/...` branch and open a pull request; the owner merges.
* Free demo deployment: front end on Vercel (root `apps/web`, `NEXT_PUBLIC_API_URL`), backend on Render free (Docker, `render.yaml`), database on Neon (use the **direct**, non-pooled connection string). Steps: `docs/DEPLOY_FREE.md`. Live: https://gramsetu-opal.vercel.app.
* The free backend has no persistent disk (audio and photo files are lost on restart) and sleeps when idle (KI-32, KI-33). The demo runs with `ENV=development` and demo data (KI-34). Never put keys, connection strings or recovery codes in the repository or in chat.
* The backend test suite uses SQLite. After changing models or queries, also run `scripts/contract_check.py` against a PostgreSQL database (see `TESTING.md`).
* Public name in the README and documents: **GramSetu Complaint Portal**.
