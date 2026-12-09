# Conversation design (S-03 voice-driven, S-04 automatic language)

Most citizens cannot read or type, so the whole complaint is a spoken conversation. Typing and buttons exist only as an
optional extra ("Other ways to answer").

```
Tap the microphone once (browsers block sound before a tap)  ->  spoken consent notice  ->  "I agree"
  -> assistant greets (spoken)  ->  microphone opens by itself  ->  citizen speaks  ->  stops after ~2 s of silence
  -> recording uploaded (ORIGINAL AUDIO COMMITTED FIRST)  ->  transcription  ->  AI understanding
  -> only what is missing is asked, aloud:  village -> landmark -> (one AI follow-up) -> name -> mobile (read back digit by digit)
  -> read-back: cleaned statement + village + landmark + "I will send this to the <department> department. Shall I register it?"
  -> citizen says "yes"  ->  registered, ticket number spoken
```

## Who decides what
| Item | Decided by | Citizen is asked? |
|---|---|---|
| Department | AI, using the responsibilities text the administrator wrote for each department; configured routing rules turn it into department + least-busy officer | Never. Announced in the read-back. If the AI cannot tell, the complaint is filed under OTHER and flagged for an officer (no guessing) |
| Village | One configured village: automatic. A `?v=CODE` link: automatic. Several: from the speech, else asked aloud | Only if unknown |
| Landmark | AI extracts it from the speech (must appear in what was said) | Only if missing; "no" skips it |
| Name, mobile | Spoken answers | Yes; the number is read back digit by digit and must be confirmed |
| Registration | The citizen's spoken yes (or the optional Yes button) | Always required |

## Cleaned statement
The AI removes filler words and abusive language; a deterministic filter using the admin-editable `blocked_words` list is the
backstop. The cleaned text is what is spoken back and stored as the complaint description. The original transcript and audio
are never altered (`original_transcript`, `audio_recordings.transcript_original`, the recording itself).

## Voice failure handling
* First failed/empty recording: "Sorry, I could not hear you well. Please speak again" and the microphone reopens.
* Second consecutive failure: the recording is filed for an officer (`PENDING_VERIFICATION`, no guessed village/department/phone); the citizen hears the ticket number. Nothing is lost and nobody loops forever.
* Two silent rounds in a row: the loop pauses and shows a large "Tap to talk" button; no empty complaint is filed.
* Mobile declined or not understood twice: the complaint is registered without a number (no updates and no owner tracking for that citizen). Name not understood twice: the honest label "Name not given" is stored.

## Corrections by voice
Spoken "no" during the read-back asks "What should I change?"; the next utterance is re-understood together with the earlier details. Unclear answers never register.

## Officer side
Every complaint view shows a "Listen to what the citizen said" panel first (authenticated playback, replay, duration, language, transcription status/error, original transcript). Visible only inside the complaint view to the assigned employee, supervisors and administrators; never on public pages; every play is logged.

## No AI configured
Keyword fallback proposes at most one department; the complaint is flagged `needs_review`; nothing is invented.


## Automatic language identification (S-04)
* **No language choice is required.** A session starts in `auto` mode. Before anything is said the greeting is spoken in all three languages, the phone's language first. The language buttons are an optional "Change language" control; choosing a language makes the session `manual`.
* **Identification.** In auto mode every recording is sent with `language_code=unknown`; the speech engine returns the language and a probability. The first utterance sets the conversation language; the assistant, read-back, department name, ticket announcement and the on-screen text follow it. The original transcript stays in the language spoken.
* **Not silently assumed.** If the language is missing, unsupported (for example Tamil), or below `LANGUAGE_MIN_PROBABILITY`, the assistant says in all three languages "Please say it again in Kannada, Hindi or English". After two unclear attempts it continues in the phone's language rather than looping. When the speech engine and the AI disagree about the language of the first utterance, it asks once.
* **Stays consistent.** Later utterances never change the language on a weak signal. It switches only after two consecutive turns in another supported language, or when the citizen chooses a language.
* **Typed text** is identified by script (Kannada, Devanagari, Latin).
* **Mixed speech** ("ನಮ್ಮ street ನಲ್ಲಿ drainage problem ಇದೆ") is kept exactly as transcribed; the AI understands it. `SARVAM_STT_MODE=codemix` is available; use `scripts/eval_asr.py` on your recordings to decide.
* **Place names.** Village, ward, department and recent landmark names are sent to the speech engine as key terms (Saaras v4).
* **Speech service failures** (missing key, network, decoder) are not reported as "I could not hear you": temporary faults are retried once, then the recording is filed for an officer and the citizen is told the service is not working and the recording is safe. Silence or empty audio still asks the citizen to speak again (twice, then filed).
* **Trade-off.** Auto mode never pins the language for the engine (needed to notice a switch). If accuracy is better with a fixed language, choose it manually; measure with `scripts/eval_asr.py --language auto,specified`.


## Conversation core (S-05)
* **Every recording is kept with the complaint.** All clips of a conversation that contain speech are linked in order (`sequence`); the first clip with speech (preferably transcribed) is the primary, original complaint recording; officers see it first and can open the others. Silent or accidental clips stay unlinked drafts until the retention purge.
* **Editing one answer by voice.** After the read-back a spoken "no" asks "Which would you like to change: the problem, the village, the landmark, your name, or your mobile number?". The citizen names one; only that question is asked again; every other answer is kept; the read-back is repeated; no new complaint is created, and "yes" registers once. A full sentence instead of a field name is taken as the correction itself. A village fixed by the page link cannot be edited. The same edit is available by buttons (`POST /conversation/edit-field`).
* **Silence and accidents.** The browser reports whether speech was detected; a clip with no speech, or shorter than 0.8 s, is never sent for transcription. The page reminds twice by voice (after about 8 s each), then pauses with a "Tap to talk" button. After three silent attempts the server also pauses. Silence is never registered or filed. The conversation can be resumed for 10 minutes (`SESSION_IDLE_MINUTES`); after that the page starts fresh.
* **Mid-conversation silence keeps its place.** An empty clip while a question is pending repeats the same question ("Please speak again. What is your name?").
* **Junk checks before a problem is accepted.** Filler only, repetition, keyboard-mash/gibberish and text without letters are not complaints; a single unexplained word is asked about. Two content words or one clear problem word pass, so slow or brief genuine speech ("ನೀರು ಬರುತ್ತಿಲ್ಲ") is accepted. Up to four gentle, varied retries; then: if real speech was heard the recording goes to an officer for review (never routed automatically); otherwise the conversation pauses.
* **Slow speakers.** Until about 3 seconds of speech have been heard the page waits 3.5 s of quiet (instead of 2 s) before sending.
* **Service faults.** If the speech service fails while the citizen did speak and no complaint has been started, the recording is filed for an officer and the citizen is told the service is not working and the recording is safe. A fault in the middle of a conversation repeats the question instead of discarding progress.


## Audio capture and noise (S-05.3)
* **What was wrong (found by reading the code and by the owner's Dev Tools report):** the recorder judged speech by averaging the browser's frequency display (a compressed dB scale) across the whole spectrum against a level learned in the first 0.6 s. Ordinary room noise could sit above that line, so "silence" was never detected, the recording did not stop, and a long noise-only clip was sent. Sarvam then answered HTTP 200 with no speech, which the app showed as a failed transcription. Not verified with a real microphone in the build environment.
* **Speech detection now (`vad.ts`):** loudness (RMS in dBFS) of the speech band only (150-3800 Hz), compared with a noise floor learned from the room and followed as it changes; speech must be 10 dB above the room, last 120 ms (clicks and taps are ignored) and is held through 300 ms gaps between words. Tested with synthetic quiet rooms, noisy rooms, rising hum, clicks, quiet and normal speakers (`npm run test:vad`).
* **Browser noise cancellation:** the microphone is opened with echo cancellation, noise suppression and automatic gain control on, mono. The recording stays the original microphone signal.
* **Server side:** every clip is measured (length, mean and peak dB) with ffmpeg. A clip whose peak is quieter than `STT_MIN_PEAK_DB` (-50 dB) is marked as silent and never sent to the speech service (it is kept). The copy sent to Sarvam gets a mild high-pass and FFT noise reduction (`STT_DENOISE`); the saved original is never changed. An empty result now records the length and loudness so the reason is visible to officers.
* **Diagnosis:** `scripts/diagnose_audio.py` shows, for the latest recordings, the codec, length, loudness, what the browser reported and what the backend stored, then sends the same audio to Sarvam four ways and prints each reply.
