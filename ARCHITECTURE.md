# Architecture

```
Next.js 16 (React 19, Tailwind)  --HTTPS-->  nginx  -->  FastAPI (async SQLAlchemy)  -->  SQLite (dev) / PostgreSQL
 citizen pages + official dashboard                         |-- providers/ai.py   STT, TTS, LLM (replaceable)
                                                             |-- services/         conversation, understanding, audio,
                                                             |                     complaint, routing, escalation, duplicates, review
                                                             |-- private_audio/    original recordings (0600, hashed)
                                                             `-- Alembic migrations (run at startup)
```

## Backend layout (`apps/api/app`)
| Path | Responsibility |
|---|---|
| `api/v1/endpoints/` | HTTP only: auth, panchayat (public identity), conversation, audio, public (tracking), complaints, employee, admin, attachments, telephony, health |
| `services/conversation_service.py` | State machine, explicit confirmation, no registration without citizen consent |
| `services/understanding.py` | LLM prompt, strict schema, DB-grounded validation, safe keyword fallback |
| `services/audio_service.py` | Validation, private storage, hashing, transcription, access log, retention, secure delete |
| `services/complaint_service.py` | Creation with validation, routing, lifecycle, access control, assignment history, reopen, feedback |
| `services/escalation_service.py` | SLA warning, level-1 (supervisor) and level-2 (administrator) escalation; never resolves |
| `services/duplicate_service.py` | Suggests duplicate pairs; humans link/dismiss |
| `services/review_service.py` | Manual review release |
| `providers/ai.py` | `SarvamSTT`, `OpenAISTT`, fallback chain, `SarvamTTS`, `AnthropicLLM`, `OpenAILLM`; explicit failures, no mocks |
| `db/migrate.py`, `migrations/` | 0001 original schema, 0002 this upgrade; legacy databases are stamped 0001 |

## Data model additions (migration 0002)
`gram_panchayats`, `complaint_categories`, `audio_recordings`, `audio_access_logs`, `assignment_history`, `sla_escalations`, `in_app_notifications`, `complaint_duplicate_links`; new columns on `users` (lockout, token_version, must_change_password), `villages` (GP link, Kannada/Hindi names, aliases, active), `complaints` (review flag/reason, ai_summary, ai_confidence, audio_id, escalation, feedback, verification), `conversation_sessions` (audio, locked village).

## Frontend (`apps/web/src`)
`app/page.tsx` citizen home · `components/VoiceComplaintFlow.tsx` recorder + conversation · `lib/recorder.ts` MediaRecorder hook · `lib/pendingUploads.ts` IndexedDB safety copy · `app/track` · `app/complaints` (public register) · `app/official/{login,dashboard,settings}` · `lib/ui.ts` three-language strings.


## Updates since the first version (S-03 / S-04)
| Path | Responsibility |
|---|---|
| `services/conversation_service.py` | Spoken question order (problem, village, landmark, one follow-up, name, mobile with digit read-back, read-back with department), spoken yes/no, automatic language identification and two-turn switch, speech-service failure handling |
| `services/numbers.py` | Spoken numbers (English/Hindi/Kannada words and numerals), names, "no" answers |
| `services/profanity.py`, `blocked_words` table | Abusive-word filter (to be replaced by an AI rewrite in S-06) |
| `providers/audio_prep.py` | ffmpeg conversion and 25 s chunking for Sarvam's REST limit |
| `scripts/eval_asr.py` | Accuracy measurement on the owner's recordings |
| Migrations | 0003 adds department names/responsibilities, `blocked_words`, optional phone and village on complaints |
| Frontend | `recorder.ts` hands-free recording with silence detection; `VoiceComplaintFlow.tsx` conversation screen; `useLang.ts` automatic/manual language |

Trust boundaries are unchanged: citizens use a session token only; officials use Bearer tokens checked against the database; audio is served only through authenticated endpoints.
