# AI / API inventory

Status words: **Live (owner-reported)** = the owner reported a working run; **Unverified** = implemented and tested only against mocks/fakes. The developer environment cannot reach these providers.

| Provider | Exact model / ID | Purpose | Called from | Environment variables | Status |
|---|---|---|---|---|---|
| Sarvam AI | `saaras:v4` (`mode=transcribe`; `codemix` optional; `language_code=unknown` for auto-detect; key terms) | Speech to text and spoken-language identification | `providers/ai.py` `SarvamSTT`; called by `services/audio_service.py` on every recording (`POST /conversation/audio`) | `STT_PROVIDER=sarvam`, `SARVAM_API_KEY`, `SARVAM_STT_MODEL`, `SARVAM_STT_MODE`, `STT_KEYTERMS_MAX`, `LANGUAGE_MIN_PROBABILITY` | Speech worked in the owner's earlier run (saaras:v3 default at the time); **v4 and key terms unverified** |
| Sarvam AI | `sarvam-105b` | Understanding the complaint: category, department, village, landmark, English translation, cleaned text, follow-up question | `providers/ai.py` `SarvamLLM`; `services/understanding.py` on every utterance | `LLM_PROVIDER=sarvam`, `SARVAM_API_KEY`, `SARVAM_LLM_MODEL` | Unverified (earlier default `sarvam-30b` is deprecated) |
| Sarvam AI | `bulbul:v3`, speaker `shubh` | Assistant voice (text to speech) | `synthesize_speech()`; `POST /conversation/tts` | `TTS_PROVIDER=sarvam`, `SARVAM_API_KEY`, `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER` | Unverified |
| OpenAI | `whisper-1` | Fallback speech to text | `OpenAISTT` | `STT_FALLBACK_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_STT_MODEL` | Unverified; not configured by default |
| OpenAI | `gpt-4o-mini` | Optional understanding | `OpenAILLM` | `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_LLM_MODEL` | Unverified; not configured |
| Anthropic | `claude-sonnet-5-5` | Optional understanding | `AnthropicLLM` | `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY`, `ANTHROPIC_LLM_MODEL` | Unverified; not configured |
| Ollama (local) | owner's model, e.g. `qwen2.5:7b` | Optional understanding on the owner's computer | `OllamaLLM` | `LLM_PROVIDER=ollama`, `OLLAMA_URL`, `OLLAMA_MODEL` | Unverified; not configured; Kannada quality unknown |
| Browser | `speechSynthesis` | Fallback assistant voice | `VoiceComplaintFlow.tsx` | none | Built in; many phones lack Kannada/Hindi voices |
| ffmpeg (local tool) | n/a | Convert recordings to 16 kHz WAV and split into 25 s parts (Sarvam REST limit 30 s) | `providers/audio_prep.py` | none | **Tested with real audio** |
| Gemini | not integrated | Proposed first provider (S-02a) | | `GEMINI_API_KEY` is saved in the owner's `.env` but **not read by the code** | Deferred (D-16) |

**Language detection:** done inside the Sarvam speech request (no separate model). **Translation:** produced by the understanding model (`description_en`), no separate translation API yet (S-06). **Mock providers:** none remain (the old fixed-transcript mock was deleted); tests use fakes only.

Missing/optional environment variables (names only): `SARVAM_API_KEY` (required for speech), `SECRET_KEY` (required in production), `POSTGRES_PASSWORD` (docker), `TELEPHONY_WEBHOOK_SECRET` (telephony), `OPENAI_API_KEY`/`ANTHROPIC_API_KEY`/`OLLAMA_MODEL` (optional providers).
