# Conversation design

```
Homepage (Panchayat identity, 3 language buttons)  ->  consent  ->  record (MediaRecorder)  ->  review/playback
   -> POST /conversation/audio  (ORIGINAL AUDIO COMMITTED FIRST, then transcription)
        |-- transcription OK ----> understanding -> clarification (only what is missing) -> CONFIRMATION (read-back)
        |-- FAILED / EMPTY ------> TRANSCRIPTION_FAILED: retry | type | re-record | send to office as-is
   -> citizen confirms (button or spoken yes) + name + mobile  -> complaint registered, audio linked, routed
```

## States
`LISTENING → ASKING_CLARIFICATION → CONFIRMATION → SUCCESS`, plus `TRANSCRIPTION_FAILED` and `CANCELLED`.

## What the AI does and does not do
1. STT returns raw text (`transcript_original`, never edited).
2. LLM returns JSON validated by Pydantic (`ComplaintUnderstanding`): language, intent, category, cleaned_description, description_en, village, ward, landmark, urgency, missing_fields, follow_up_question, multiple_issues, contradictions, confidence.
3. The backend validates every field (see SECURITY.md "AI safety") and may discard it. Rejected/ungrounded values become questions, not guesses.
4. `cleaned_description` is in the citizen's own language; `description_en` is an optional translation for officials. Original transcript, AI summary and the citizen-approved text are stored in three separate fields.

## Questions
Asked in order, only if missing: village (skipped when the page URL fixed it) → category (buttons, when unclear/ambiguous) → landmark (once, skippable) → at most one AI follow-up (e.g. "only when it rains?"). A question is never repeated.

## Special cases
* Several problems in one recording: the main one is registered; the citizen is told to report the others separately.
* A question or chit-chat ("what are the office hours") is not registered as a complaint.
* Corrections: voice correction during read-back is re-understood with the previous data; "Edit" lets the citizen type the final wording (citizen-authored text always wins over the AI summary).
* Spoken confirmation uses whole-word matching in 3 languages; long sentences are never treated as "yes"; "ಸರಿಯಿಲ್ಲ" is not "ಸರಿ".
* Language can be changed mid-conversation; prompts and read-back regenerate.

## No AI configured
Conservative keyword matching (word-start, so the Kannada locative suffix `ನಲ್ಲಿ` no longer matches "tap") proposes at most one category; the description is the citizen's own words minus fillers; the complaint is flagged `needs_review`. Nothing is invented.

## Manual review
Triggers: no routing rule, recording not transcribed (status `PENDING_VERIFICATION`, no department/employee guessed), or low AI confidence/AI unavailable (routed but flagged). An officer plays the recording, corrects category/village/ward/description, may add a verified transcript, and releases it (`POST /complaints/{id}/review`).
