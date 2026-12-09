# Testing

Run: `pip install -r apps/api/requirements-dev.txt && pytest` (repo root). Frontend: `cd apps/web && npx tsc --noEmit && npx eslint src && npx next build`.

## Result in the build environment
| Suite | Tests | Result |
|---|---|---|
| Stage 1 identity/configuration | 6 | pass |
| Stage 2 understanding (fake LLM, no-LLM fallback, validation, confirmation classifier) | 18 | pass |
| Stage 3 audio (consent, validation, privacy, failure paths, review, access control, deletion) | 17 | pass |
| Stage 4 workflow (routing, lifecycle, evidence, ownership, SLA, duplicates, reopen, analytics) | 14 | pass |
| Stage 5 security (login, lockout, revocation, authorisation, public privacy, config, rate limits, webhooks) | 34 | pass |
| End-to-end, provider HTTP (mocked), real ffmpeg chunking, Sarvam/Ollama/Anthropic request shapes, TTS, IVR, retention | 21 | pass |
| Migrations (original schema + data, no model drift, downgrade round-trip) | 3 | pass |
| **Total** | **113** | **all pass (about 25 s)** |

Also executed: frontend `tsc --noEmit` clean, `eslint src` 0 errors, `next build` succeeds; real `uvicorn` start-up with Alembic + seed + a real multipart upload against the running server; upgrade of the original project's `gramsetu.db` (41 complaints, 15 users preserved).

## End-to-end coverage (spec 5.6)
`test_e2e_citizen_to_resolution_with_audio`: homepage → language → recording → STT → AI understanding → read-back → language switch → confirm → registration → audio attached → department/employee assignment → employee plays original audio → status updates → resolution evidence → citizen tracking → audit trail.
`test_e2e_when_transcription_fails_nothing_is_lost`: STT down → audio preserved → submit for review → officer plays audio → corrects → routed.

## What was NOT tested here (be honest before go-live)
1. **No real browser**: MediaRecorder, waveform, consent UI, IndexedDB resume, speechSynthesis voices, mobile layout. Only typecheck/build/lint.
2. **No real speech or AI provider**: Sarvam/OpenAI/Anthropic/Ollama calls are verified only against mocked HTTP (request shapes follow the providers' current public documentation: Sarvam `saaras:v3` + `mode`, 30-second REST limit handled by real ffmpeg splitting, `bulbul:v3` TTS). Confirm with your keys.
3. **No real Kannada/Hindi/English recordings**, so STT accuracy, category accuracy, village/landmark extraction accuracy and meaning preservation are **unmeasured**.
4. No SMS/WhatsApp/telephony gateway, no load or penetration test, no accessibility audit with real users.

## Real-speech acceptance test (do this with your keys)
Collect ≥30 recordings per language from different speakers: accents/local Kannada, background noise, poor microphone, short and long, several problems at once, wrong village names, unclear landmarks, a corrected answer, a cancelled complaint, and a flight-mode/network-drop upload.
For each record in a sheet: WER of `transcript_original` vs a human transcript; correct category (Y/N); village/landmark correct (Y/N); did the summary keep the meaning (human 1-5); was the follow-up relevant (Y/N); audio preserved and playable by the assigned employee (Y/N); registered record correct (Y/N).
Suggested go-live bar (set your own): audio preserved 100%; category ≥ 90%; village correct or asked ≥ 98%; summary meaning ≥ 4/5 average; zero invented locations. Compare Sarvam vs OpenAI on the same set before choosing the primary provider.
