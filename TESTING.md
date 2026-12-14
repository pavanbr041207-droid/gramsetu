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
| Migrations (original schema + data, no model drift, downgrade round-trip, 0003, 0004 and 0005 data preservation) | 6 | pass |
| S-03 voice flow (number words in 3 languages, names, abusive-word filter and admin list, AI department with responsibilities, localized department name, single/multi village, landmark, name/phone retries and skips, spoken yes/no, two-failure filing, officer audio access) | 20 | pass |
| S-04 automatic language (greeting in three languages, per-language detection, key terms, low confidence/unsupported/missing, AI disagreement, two-turn switch, manual override, typed script, mixed speech, service-failure wording per language, health diagnostics, Sarvam request shape, evaluation metrics) | 23 | pass |
| S-05 / S-05.1 conversation core (all clips linked, ordered and labelled, corrected-problem clip kept, primary, silent drafts, speech flags, silence/pause/resume, junk and non-problem words, brief genuine speech, edit one answer in three languages, one complaint only, expiry, mid-conversation silence) | 57 | pass |
| **Total** | **225** | **all pass (about 70 s)** |

Also executed: frontend `tsc --noEmit` clean, `eslint src` 0 errors, `next build` succeeds; real `uvicorn` start-up with Alembic + seed + a real multipart upload against the running server; upgrade of the original project's `gramsetu.db` (41 complaints, 15 users preserved).

## End-to-end coverage (spec 5.6)
`test_e2e_citizen_to_resolution_with_audio`: homepage → language → recording → STT → AI understanding → read-back → language switch → confirm → registration → audio attached → department/employee assignment → employee plays original audio → status updates → resolution evidence → citizen tracking → audit trail.
`test_e2e_when_transcription_fails_nothing_is_lost`: STT down → audio preserved → submit for review → officer plays audio → corrects → routed.

## What was NOT tested here (be honest before go-live)
1. **No real browser**: hands-free loop (assistant speaks, then the microphone opens), silence auto-stop thresholds, autoplay after the first tap, speaking digits in Kannada, officer audio panel,  MediaRecorder, waveform, consent UI, IndexedDB resume, speechSynthesis voices, mobile layout. Only typecheck/build/lint.
2. **No real speech or AI provider**: Sarvam/OpenAI/Anthropic/Ollama calls are verified only against mocked HTTP (request shapes follow the providers' current public documentation: Sarvam `saaras:v3` + `mode`, 30-second REST limit handled by real ffmpeg splitting, `bulbul:v3` TTS). Confirm with your keys.
3. **No real Kannada/Hindi/English recordings**, so STT accuracy, category accuracy, village/landmark extraction accuracy and meaning preservation are **unmeasured**.
4. No SMS/WhatsApp/telephony gateway, no load or penetration test, no accessibility audit with real users.

## Real-speech acceptance test (do this with your keys)
Collect ≥30 recordings per language from different speakers: accents/local Kannada, background noise, poor microphone, short and long, several problems at once, wrong village names, unclear landmarks, a corrected answer, a cancelled complaint, and a flight-mode/network-drop upload.
For each record in a sheet: WER of `transcript_original` vs a human transcript; correct category (Y/N); village/landmark correct (Y/N); did the summary keep the meaning (human 1-5); was the follow-up relevant (Y/N); audio preserved and playable by the assigned employee (Y/N); registered record correct (Y/N).
Suggested go-live bar (set your own): audio preserved 100%; category ≥ 90%; village correct or asked ≥ 98%; summary meaning ≥ 4/5 average; zero invented locations. Compare Sarvam vs OpenAI on the same set before choosing the primary provider.


## Measuring speech accuracy on your own recordings (S-04 script)
From `apps/api` with the venv active and your keys in `.env`:
```bash
python ../../scripts/eval_asr.py --folder ~/gramsetu_samples --modes transcribe,codemix --language auto,specified --keyterms "Belur,Rampur,Shivpur"
```
`manifest.csv` in that folder has the columns `filename,language,reference` (language `kn`, `hi` or `en`; reference = what a human heard, in the spoken script). The script prints, per language and setting, failures, mean WER, mean CER and how often the language was identified correctly, and saves `eval_results.csv`. Use test recordings only (they are sent to the provider). This replaces guessing: pick the mode (`transcribe` or `codemix`) and `auto` versus a fixed language from the numbers.


## Audio checks the owner can run (S-05.3)
Detector logic (no microphone needed): `cd apps/web && npm run test:vad` (9 scenarios).
Latest recordings and what Sarvam says about them: `cd apps/api && source venv312/bin/activate && python ../../scripts/diagnose_audio.py` (add `--no-sarvam` to only inspect the audio).

## PostgreSQL check (2026-12)
The backend tests use SQLite. To check PostgreSQL: start the API with `DATABASE_URL` pointing at a PostgreSQL database (Neon: the direct string, host without `-pooler`), then run `python scripts/contract_check.py` (expected: 75 OK, 0 MISMATCH, 2 SKIP). Also run `tests/test_deploy_database_url.py` and `tests/test_postgres_compat.py`.

