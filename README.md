<div align="center">

# GramSetu Complaint Portal

**A voice-first, conversational complaint system for Gram Panchayats.**
Speak your village problem in Kannada, Hindi or English. Get a ticket. Track it to the end.

[![Live demo](https://img.shields.io/badge/%E2%96%B6%20Try%20the%20live%20demo-gramsetu--opal.vercel.app-166534?style=for-the-badge)](https://gramsetu-opal.vercel.app)

![Languages](https://img.shields.io/badge/languages-Kannada%20%7C%20Hindi%20%7C%20English-F4A259)
![Backend](https://img.shields.io/badge/backend-FastAPI%20%C2%B7%20Python%203.12-009688)
![Frontend](https://img.shields.io/badge/frontend-Next.js%2016%20%C2%B7%20React%2019-000000)
![Database](https://img.shields.io/badge/database-PostgreSQL-336791)

<a href="https://gramsetu-opal.vercel.app"><img src="docs/screenshots/01-home.png" alt="GramSetu Complaint Portal home page with the microphone button" width="860"></a>

</div>

> **Try it first.** Open **https://gramsetu-opal.vercel.app**, allow the microphone, tap the green button and describe a problem in your own words.
> This is a free demo: the first load can take up to a minute while the server wakes up. Use demo data only, never real personal details.

---

## The problem

Many village citizens cannot easily use forms, typing or English. Complaints are given verbally or on paper, get lost, have no ticket number, and nobody can see who is responsible or whether a deadline was missed. Officials receive unstructured requests with no routing, no deadlines and no proof of what the citizen actually said.

## The solution

GramSetu lets a citizen simply **talk**. The assistant listens, asks only for what is missing, reads a clean summary back, and registers the complaint **only after the citizen says yes**. The original recording is kept as private evidence. The complaint is routed to the right department and officer, a deadline (SLA) starts, and the citizen can track progress with a ticket number, without ever creating an account.

> **Core principle:** even if the system cannot understand a citizen's voice, it must not lose what the citizen said.

---

## Screenshots

All screenshots are from the live demo and show demo data only.

### For citizens (no login)

| | |
|---|---|
| **1. Home: tap the microphone and speak** <br> Three language buttons, the Panchayat's name, and a one-tap start. <br><br> <img src="docs/screenshots/01-home.png" alt="Home page" width="420"> | **2. Consent first** <br> The citizen is told the voice is recorded as proof and heard only by officers. A "who is responsible" chart follows. <br><br> <img src="docs/screenshots/02-consent.png" alt="Consent dialog" width="420"> |
| **3. A spoken conversation** <br> Greeting in Kannada and Hindi with "Hear again", then live listening with a waveform and timer. <br><br> <img src="docs/screenshots/03-conversation.png" alt="Conversation and listening state" width="420"> | **4. Track a complaint** <br> Status, due date, timeline, an escalation notice, and no personal details shown. <br><br> <img src="docs/screenshots/04-track.png" alt="Track complaint page" width="420"> |
| **5. Telephone helpline (IVR)** <br> For people without a smartphone: the same pipeline over a phone call, with a test dialer for demos. <br><br> <img src="docs/screenshots/05-ivr.png" alt="IVR helpline simulator" width="420"> | **6. Official login** <br> Only Panchayat staff sign in. Citizens never need an account. <br><br> <img src="docs/screenshots/06-official-login.png" alt="Official login" width="420"> |

### For officials

**7. Dashboard.** Clickable cards (total, pending, resolved, overdue, manual review), a 14-day trend, and breakdowns by village and category.

<img src="docs/screenshots/07-dashboard.png" alt="Officer dashboard" width="860">

**8. Complaint detail.** Search and filters, the citizen-approved final text, an escalation banner with an overdue bar, a one-tap translation (Kannada, Hindi, English) and a status update.

<img src="docs/screenshots/08-complaint-detail.png" alt="Complaint detail with escalation and translation" width="860">

---

## Try it in two minutes

**As a citizen**
1. Open https://gramsetu-opal.vercel.app and tap the microphone.
2. Say the problem, for example: *"There is a drainage problem near the school in Rampur."*
3. Answer the assistant's short questions, confirm the summary, and note your **ticket number** (for example `GS-2026-…`).
4. Open **Track Complaint** and enter the ticket.

**As an official** (demo accounts, fake data only)

| Role | Username | Password |
|---|---|---|
| Panchayat admin | `admin` | `Password@123` |
| Supervisor | `supervisor` | `Password@123` |
| Employee (sanitation) | `emp_sanitation1` | `Password@123` |
| Employee (water) | `emp_water1` | `Password@123` |

Sign in at `/official/login`. These demo logins are public by design. Do not enter real citizen information.

---

## Features

**Citizens**
- Fully voice-driven, hands-free conversation in **Kannada, Hindi and English** with automatic language identification and a three-language greeting.
- Registers a complaint only after the citizen **confirms** a read-back summary. Edit one earlier answer by voice without starting over.
- Junk, silence and accidental input are never registered as complaints. Abusive words are rewritten out of the official text while the original audio stays untouched.
- Optional photos (up to three), cancel at any time (everything is deleted), no account needed.
- Track by ticket number. After verifying the last four digits of the mobile number: officer name and phone, book a site visit, add a photo, give feedback, reopen within 14 days.

**Officials**
- Role-based dashboards for employees, supervisors, Panchayat admins, system admins and read-only taluk officers.
- Automatic routing to a department and officer, assignment history, status lifecycle, and **SLA deadlines with two-level automatic escalation**.
- Every recording is labelled and playable, with an access log. On-demand translation of any complaint. Possible duplicates are suggested by meaning, never merged automatically.
- Reports and analytics, appointments desk, manual review queue for complaints the AI could not understand, and a system check page.

**Admin**
- Appearance editor (colours, font size, layout, text in three languages) with a **contrast safeguard**, version history and reset.
- Panchayat identity, leader photo, logo, assistant voice picker with preview, user management.

**Phone channel (IVR)**
- A caller speaks in any of the three languages and the complaint goes through the same pipeline as the website.

**Trust and security**
- Original audio is private, hashed, never modified, and every play or delete is logged. Consent is recorded before anything is saved.
- Lockout after repeated failed logins, token revocation on logout, role-scoped access, production start-up safeguards, no transcripts or full phone numbers in logs.

---

## How it works

```mermaid
flowchart LR
  A["Citizen speaks<br/>Kannada, Hindi or English"] --> B["Original audio saved<br/>as private evidence"]
  B --> C["Speech to text<br/>Sarvam AI"]
  C --> D["AI understands the problem<br/>validated against the database"]
  D --> E["Assistant reads a clean summary back"]
  E -->|"Citizen says yes"| F["Ticket issued<br/>routed to department and officer"]
  E -->|"Not right"| A
  F --> G["SLA clock and automatic escalation"]
  G --> H["Citizen tracks with the ticket number"]
```

## Architecture

```mermaid
flowchart TB
  U["Citizen browser or phone call"] --> W["Next.js 16 front end<br/>Vercel"]
  T["Telephony webhooks"] --> API
  W --> API["FastAPI backend (Docker)<br/>Render"]
  API --> DB[("PostgreSQL<br/>Neon")]
  API --> AUD[("Private audio store")]
  API --> AI["Sarvam AI<br/>speech and understanding"]
```

| Layer | Technology |
|---|---|
| Front end | Next.js 16 (Turbopack), React 19, TypeScript, Tailwind, browser recorder with noise cancellation and a custom voice-activity detector |
| Backend | Python 3.12, FastAPI, async SQLAlchemy, Alembic migrations (7), bcrypt, ffmpeg, background SLA worker |
| Database | PostgreSQL (SQLite for local development), 26 tables |
| AI | Sarvam AI (`saaras:v4` speech to text, `sarvam-105b` understanding); replaceable providers with explicit failures |
| Hosting (free demo) | Vercel (front end), Render free (backend), Neon free (database) |

---

## Run it locally

Prerequisites: Python 3.12, Node 20+, ffmpeg, Git.

```bash
# 1. Backend: creates the virtual environment, installs, migrates, checks the setup and starts the API
cp .env.example apps/api/.env        # set SEED_DEMO_DATA=true and, for real speech, SARVAM_API_KEY
bash scripts/RUN_ALL.sh              # add --test to run the backend tests first

# 2. Front end (second terminal)
cd apps/web && npm ci && npm run dev  # http://localhost:3000 (use localhost so the microphone works)
```

Details: [`SETUP.md`](SETUP.md). Real speech needs a Sarvam API key (`STT_PROVIDER=sarvam`, `LLM_PROVIDER=sarvam`). Without any AI key the system still runs, keeps every recording, and flags complaints for manual review.

## Deploy it free

Vercel + Render + Neon, no card needed: follow [`docs/DEPLOY_FREE.md`](docs/DEPLOY_FREE.md).

---

## Quality

| Check | Result |
|---|---|
| Backend automated tests | 306 passing (SQLite; reported at the S-13 merge) |
| Front end | `tsc` 0 errors, production build OK, 9 of 9 voice-detector tests, `eslint` 0 errors |
| Front end to backend contract | 91 of 91 API calls matched a backend route; contract check 75 OK, 0 mismatch, 2 skipped, also run against a real PostgreSQL 16 |
| Live demo | Tested end to end in Chrome by the project owner |

## Status and honest limits

- The free demo is for demonstration, not for real citizens. The free server **sleeps when idle**, and **original audio and photos are stored on a temporary disk** and are lost on restart; complaint text, tickets and users stay in the database. Real use needs persistent storage.
- Demo logins are public and the demo runs in development mode with demo data.
- Not yet verified: real-world Kannada and Hindi speech accuracy, outdoor noise, real phone calls and SMS, native-speaker review of the Kannada and Hindi wording, phone-sized layouts.
- Planned: a 5-second noise-adaptive silence stop with a finish-word check in the recorder, persistent audio storage, SMS and WhatsApp notifications in production.

Full detail: [`CURRENT_STATUS.md`](CURRENT_STATUS.md), [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md), [`TASKS.md`](TASKS.md).

## Documentation

[`PROJECT_BRIEF.md`](PROJECT_BRIEF.md) · [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`SETUP.md`](SETUP.md) · [`DEPLOYMENT.md`](DEPLOYMENT.md) · [`docs/DEPLOY_FREE.md`](docs/DEPLOY_FREE.md) · [`SECURITY.md`](SECURITY.md) · [`TESTING.md`](TESTING.md) · [`REQUIREMENTS.md`](REQUIREMENTS.md) · [`DECISIONS.md`](DECISIONS.md) · [`CHANGELOG.md`](CHANGELOG.md) · [`docs/API.md`](docs/API.md) · [`docs/CONVERSATION_DESIGN.md`](docs/CONVERSATION_DESIGN.md) · [`docs/VOICE_IVR.md`](docs/VOICE_IVR.md)

## Credits

Built at **GM Institute of Technology** as a Computer Science Engineering project, maintained by [@pavanbr041207-droid](https://github.com/pavanbr041207-droid). Speech recognition and understanding by [Sarvam AI](https://www.sarvam.ai). The project grew from a basic complaint portal and was extended in staged sessions (see [`CHANGELOG.md`](CHANGELOG.md)).
