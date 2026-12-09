# Project brief - GramSetu

**Purpose.** A voice-first complaint system for Gram Panchayats in Karnataka. Citizens speak a problem in Kannada, Hindi or English; the system keeps the original recording as evidence, understands the complaint, reads a cleaned summary back, and registers it only after the citizen says yes. Officials receive it, listen to the original audio, resolve it with evidence, and everything is audited. Core principle: even if the system cannot understand a voice, it must not lose what the citizen said.

**Users.** Citizens (many with limited literacy; no login), Panchayat employees, supervisors, Panchayat administrators, Taluk-level authorities (planned).

**Origin.** A basic version (FastAPI + Next.js, mock speech recognition, keyword rules) was built by a friend of the owner for a community / PBL project. It was upgraded in staged sessions (see `CHANGELOG.md`).

**Original objectives (carried into `REQUIREMENTS.md`).**
1. Panchayat-specific citizen homepage configured by an administrator (name, village, leader, photo, languages).
2. Real multilingual speech recognition and AI understanding with validation; automatic language detection; mixed-language speech.
3. Original audio preserved as evidence even when transcription fails; officer review; citizen-approved summary; explicit confirmation before registration.
4. Administration: routing, assignment, status lifecycle, SLA escalation, duplicates, resolution evidence, dashboards.
5. Security and privacy: official-only login, role-based access, private audio, public pages without personal data, production configuration guard.
6. Fully voice-driven conversation (S-03) and automatic language identification (S-04).
7. 2026-11 modification spec (five pages): citizen screen polish and animated logo, navigation drawer, Taluk hierarchy and login, employee appointments and forwarding, admin improvements, edit-one-answer, junk prevention, complainant photo, strict multilingual abusive-language cleanup, officer translation.

**Constraints.** Rural, low-literacy users; slow networks; Kannada first; paid AI providers (Sarvam primary); personal data (voice, mobile numbers, photos) under privacy obligations (India's DPDP Act: legal review required before production); no deployment or real SMS yet.

**Stack.** FastAPI, SQLAlchemy (SQLite dev / PostgreSQL production), Alembic, Next.js 16 / React 19 / Tailwind, Sarvam AI (speech, language model, voice), optional OpenAI / Anthropic / Ollama, ffmpeg.

Source documents: `docs/prompts/`.
