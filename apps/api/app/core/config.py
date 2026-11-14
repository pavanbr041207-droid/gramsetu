import os
import secrets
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
    LLM_PROVIDER: str = "none"       # anthropic | openai | none
    SARVAM_API_KEY: str = ""
    SARVAM_STT_MODEL: str = "saarika:v2.5"
    SARVAM_TTS_MODEL: str = "bulbul:v2"
    OPENAI_API_KEY: str = ""
    OPENAI_STT_MODEL: str = "whisper-1"
    OPENAI_LLM_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_LLM_MODEL: str = "claude-sonnet-5-5"
    LLM_MIN_CONFIDENCE: float = 0.6
    PROVIDER_TIMEOUT_SECONDS: int = 60

    DEFAULT_LANGUAGE: str = "en"
    SUPPORTED_LANGUAGES: List[str] = ["en", "hi", "kn"]
    TELEPHONY_WEBHOOK_SECRET: str = ""

    # SLA background worker
    SLA_WORKER_ENABLED: bool = True
    SLA_WORKER_INTERVAL_SECONDS: int = 300

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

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
