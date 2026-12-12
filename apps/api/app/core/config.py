import os
import secrets
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from typing import List, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings

_DEV_SECRET = "dev-only-" + secrets.token_hex(16)  # random per process; never a fixed string in code


class Settings(BaseSettings):
    PROJECT_NAME: str = "GramSetu"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"

    ENV: str = "development"  # development | test | production
    DEBUG: bool = False
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # Comma separated list in env: BACKEND_CORS_ORIGINS=https://gp.example.in,https://admin.example.in
    BACKEND_CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite+aiosqlite:///./gramsetu.db"

    # Security
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8
    BCRYPT_ROUNDS: int = 12
    MAX_FAILED_LOGINS: int = 5
    LOCKOUT_MINUTES: int = 15
    MIN_PASSWORD_LENGTH: int = 10
    RATE_LIMIT_ENABLED: bool = True
    SEED_DEMO_DATA: bool = False  # demo users/complaints; forced off in production

    # Storage (private, never served statically)
    STORAGE_PROVIDER: str = "local"
    LOCAL_STORAGE_DIR: str = "./media_uploads"          # evidence photos, leader photos
    PRIVATE_AUDIO_DIR: str = "./private_audio"          # original citizen recordings
    MAX_AUDIO_BYTES: int = 15 * 1024 * 1024
    MAX_IMAGE_BYTES: int = 5 * 1024 * 1024
    MAX_AUDIO_SECONDS: int = 300
    AUDIO_RETENTION_DAYS: int = 730
    DRAFT_AUDIO_RETENTION_DAYS: int = 30   # recordings never linked to a complaint

    # Speech / AI providers (all replaceable)
    STT_PROVIDER: str = "none"       # sarvam | openai | none
    STT_FALLBACK_PROVIDER: str = "none"
    TTS_PROVIDER: str = "browser"    # sarvam | browser (browser = client speechSynthesis)
    LLM_PROVIDER: str = "none"       # anthropic | openai | sarvam | ollama | none
    SARVAM_API_KEY: str = ""
    SARVAM_STT_MODEL: str = "saaras:v4"   # recommended by Sarvam; v4 is required for key terms. saaras:v3 still works, saarika is legacy
    SARVAM_STT_MODE: str = "transcribe"   # transcribe | codemix | verbatim ... (codemix keeps English words in English; decide with scripts/eval_asr.py)
    STT_KEYTERMS_MAX: int = 40
    STT_DENOISE: bool = True              # mild noise reduction on the COPY sent to the speech service (the saved original is never changed)
    STT_MIN_PEAK_DB: float = -50.0        # a recording whose loudest moment is quieter than this is treated as silence            # place/department names given to the recogniser (v4 only)
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TTS_SPEAKER: str = "shubh"
    SARVAM_TTS_VOICES: str = ""   # optional comma list that replaces the built-in voice catalogue shown to the admin
    SARVAM_LLM_MODEL: str = "sarvam-105b"   # sarvam-30b is listed as deprecated by Sarvam
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = ""                 # e.g. qwen2.5:7b  (any model shown by `ollama list`)
    OLLAMA_TIMEOUT_SECONDS: int = 240
    STT_CHUNK_SECONDS: int = 25            # Sarvam REST accepts at most 30 s per request
    OPENAI_API_KEY: str = ""
    OPENAI_STT_MODEL: str = "whisper-1"
    OPENAI_LLM_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_LLM_MODEL: str = "claude-sonnet-5-5"
    LLM_MIN_CONFIDENCE: float = 0.6
    PROVIDER_TIMEOUT_SECONDS: int = 60

    DEFAULT_LANGUAGE: str = "en"
    AUTO_LANGUAGE_DEFAULT: str = "kn"   # language used for prompts before the first utterance is identified (no phone hint)
    LANGUAGE_MIN_PROBABILITY: float = 0.6
    SESSION_IDLE_MINUTES: int = 10        # a paused conversation can be resumed for this long
    MAX_UNCLEAR_ATTEMPTS: int = 4         # unclear/meaningless attempts before an officer takes over
    SUPPORTED_LANGUAGES: List[str] = ["en", "hi", "kn"]
    TELEPHONY_WEBHOOK_SECRET: str = ""
    # IVR audio (S-12/KI-26): comma separated host names a telephony provider may serve recordings from, e.g. "api.exotel.com,recordings.exotel.com".
    # Empty = the server never downloads a recording by URL (the upload endpoint still works).
    TELEPHONY_RECORDING_HOSTS: str = ""
    TELEPHONY_MAX_RECORDING_BYTES: int = 10 * 1024 * 1024
    TELEPHONY_PROVIDER_USER: str = ""       # KI-13: HTTP basic-auth user for downloading recordings (Twilio: account SID, Exotel: API key)
    TELEPHONY_PROVIDER_PASSWORD: str = ""   # Twilio: auth token, Exotel: API token
    APPOINTMENTS_PER_DAY: int = 40          # S-10
    CITIZEN_PHOTO_RETENTION_DAYS: int = 90  # S-08
    MAX_CITIZEN_PHOTOS_PER_COMPLAINT: int = 3

    # KI-12: citizen messages (SMS / WhatsApp). none = nothing is sent and records say NOT_SENT_NO_PROVIDER.
    SMS_PROVIDER: str = "none"              # none | twilio | webhook
    NOTIFY_CHANNELS: str = "sms"            # comma list: sms, whatsapp  (whatsapp needs twilio)
    SMS_DEFAULT_COUNTRY_CODE: str = "+91"
    SMS_TIMEOUT_SECONDS: int = 8
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_SMS_FROM: str = ""               # e.g. +1415XXXXXXX or a messaging service sender
    TWILIO_WHATSAPP_FROM: str = ""          # e.g. whatsapp:+14155238886 (Twilio sandbox)
    MESSAGING_WEBHOOK_URL: str = ""         # any gateway (MSG91, Fast2SMS ...) behind a small adapter: POST {to, message, template_code, channel}
    MESSAGING_WEBHOOK_TOKEN: str = ""

    THEME_CACHE_SECONDS: int = 60                   # how long browsers may keep GET /theme/public; 0 = always revalidate (a saved theme shows on the next reload)

    # Capture and language behaviour (owner request, S-13)
    DETECT_LANGUAGE_FOR_ALL_SESSIONS: bool = True   # the spoken language is identified from the audio even when the page was opened in another language
    CAPTURE_SILENCE_SECONDS: float = 5.0            # outdoors: stop and send after this much quiet (only background noise)
    CAPTURE_MAX_SECONDS: int = 120
    FINISH_WORDS_EXTRA: str = ""                    # extra "I am done" words, comma separated, any language
    FINISH_CHECK_MAX_BYTES: int = 1_500_000         # the short tail clip used to hear a finish word while recording
    MAX_SESSION_PHOTOS: int = 3

    # KI-14: shared rate limiting across several server processes. Empty = per-process memory (fine for one server).
    REDIS_URL: str = ""                     # e.g. redis://localhost:6379/0

    # KI-15: sign-in cookie (HttpOnly) in addition to the Authorization header
    AUTH_COOKIE_ENABLED: bool = True
    AUTH_COOKIE_NAME: str = "gs_session"

    # KI-16: duplicate detection by meaning
    DUPLICATE_THRESHOLD: float = 0.45
    DUPLICATE_LLM_JUDGE: bool = False       # ask the AI model about borderline pairs (costs one AI call per borderline pair)

    # SLA background worker
    SLA_WORKER_ENABLED: bool = True
    SLA_WORKER_INTERVAL_SECONDS: int = 300

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalise_database_url(cls, v: str) -> str:
        """Accept the URL exactly as Neon/Render/Heroku show it: postgres:// or postgresql:// become the async driver,
        and sslmode=... becomes ssl=... (asyncpg does not know sslmode; libpq-only options are dropped)."""
        v = (v or "").strip()
        for old in ("postgres://", "postgresql://"):
            if v.startswith(old):
                v = "postgresql+asyncpg://" + v[len(old):]
        if v.startswith("postgresql+asyncpg://"):
            parts = urlsplit(v)
            query = []
            for key, val in parse_qsl(parts.query, keep_blank_values=True):
                if key == "sslmode":
                    query.append(("ssl", val))
                elif key in ("channel_binding", "options", "target_session_attrs"):
                    continue
                else:
                    query.append((key, val))
            v = urlunsplit(parts._replace(query=urlencode(query)))
        return v

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

    @property
    def telephony_recording_hosts(self) -> List[str]:
        return [h.strip().lower() for h in self.TELEPHONY_RECORDING_HOSTS.split(",") if h.strip()]

    @property
    def notify_channels(self) -> List[str]:
        return [c.strip().lower() for c in self.NOTIFY_CHANNELS.split(",") if c.strip().lower() in ("sms", "whatsapp")]

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.BACKEND_CORS_ORIGINS.split(",") if o.strip()]

    def finalize(self) -> "Settings":
        """Resolve secrets and refuse unsafe production configuration."""
        if not self.SECRET_KEY:
            if self.is_production:
                raise RuntimeError("SECRET_KEY must be set when ENV=production")
            object.__setattr__(self, "SECRET_KEY", _DEV_SECRET)
        if self.is_production:
            problems = []
            if len(self.SECRET_KEY) < 32:
                problems.append("SECRET_KEY must be at least 32 characters")
            if "*" in self.cors_origins:
                problems.append("BACKEND_CORS_ORIGINS must not contain '*'")
            if not self.TELEPHONY_WEBHOOK_SECRET:
                # telephony endpoints simply stay disabled without a secret; not fatal
                pass
            if problems:
                raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))
            object.__setattr__(self, "SEED_DEMO_DATA", False)
        return self


settings = Settings().finalize()
