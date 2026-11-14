"""Replaceable speech-to-text, text-to-speech and LLM providers.

Nothing here fabricates output: when a provider is not configured or fails, it returns an
explicit failure that the caller must handle (retry, fallback provider, manual review).
"""
import base64
import json
import logging
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

import httpx

from app.core.config import settings

logger = logging.getLogger("GramSetu.AI")

LANG_BCP47 = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}


@dataclass
class STTResult:
    ok: bool
    text: str = ""
    language: Optional[str] = None
    confidence: Optional[float] = None
    provider: str = ""
    error: Optional[str] = None


class STTProvider:
    name = "base"

    async def transcribe(self, audio: bytes, mime_type: str, language: str) -> STTResult:  # pragma: no cover
        raise NotImplementedError


class NullSTT(STTProvider):
    name = "none"

    async def transcribe(self, audio, mime_type, language):
        return STTResult(ok=False, provider=self.name, error="No speech recognition provider configured")


class SarvamSTT(STTProvider):
    """Sarvam AI Saarika - built for Indian languages including Kannada.
    Endpoint/params follow Sarvam's public REST docs; verify against your account before go-live."""
    name = "sarvam"
    URL = "https://api.sarvam.ai/speech-to-text"

    async def transcribe(self, audio, mime_type, language):
        if not settings.SARVAM_API_KEY:
            return STTResult(ok=False, provider=self.name, error="SARVAM_API_KEY missing")
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    self.URL,
                    headers={"api-subscription-key": settings.SARVAM_API_KEY},
                    files={"file": ("audio", audio, mime_type)},
                    data={"model": settings.SARVAM_STT_MODEL, "language_code": LANG_BCP47.get(language, "unknown")},
                )
            if r.status_code != 200:
                return STTResult(ok=False, provider=self.name, error=f"HTTP {r.status_code}")
            body = r.json()
            text = (body.get("transcript") or "").strip()
            lang = (body.get("language_code") or "")[:2] or None
            return STTResult(ok=bool(text), text=text, language=lang, confidence=body.get("language_probability"),
                             provider=self.name, error=None if text else "EMPTY")
        except Exception as e:  # network, timeout, JSON
            logger.warning("Sarvam STT failed: %s", type(e).__name__)
            return STTResult(ok=False, provider=self.name, error=type(e).__name__)


class OpenAISTT(STTProvider):
    name = "openai"
    URL = "https://api.openai.com/v1/audio/transcriptions"

    async def transcribe(self, audio, mime_type, language):
        if not settings.OPENAI_API_KEY:
            return STTResult(ok=False, provider=self.name, error="OPENAI_API_KEY missing")
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    self.URL,
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    files={"file": ("audio", audio, mime_type)},
                    data={"model": settings.OPENAI_STT_MODEL, "language": language if language in ("kn", "hi", "en") else None,
                          "response_format": "json"},
                )
            if r.status_code != 200:
                return STTResult(ok=False, provider=self.name, error=f"HTTP {r.status_code}")
            text = (r.json().get("text") or "").strip()
            return STTResult(ok=bool(text), text=text, language=language, provider=self.name, error=None if text else "EMPTY")
        except Exception as e:
            logger.warning("OpenAI STT failed: %s", type(e).__name__)
            return STTResult(ok=False, provider=self.name, error=type(e).__name__)


_STT_REGISTRY = {"sarvam": SarvamSTT, "openai": OpenAISTT, "none": NullSTT}
_stt_override: Optional[List[STTProvider]] = None  # tests / runtime swap


def get_stt_chain() -> List[STTProvider]:
    if _stt_override is not None:
        return _stt_override
    chain = []
    for key in (settings.STT_PROVIDER, settings.STT_FALLBACK_PROVIDER):
        cls = _STT_REGISTRY.get((key or "none").lower(), NullSTT)
        if cls is not NullSTT or not chain:
            if not any(isinstance(p, cls) for p in chain):
                chain.append(cls())
    return chain


def set_stt_chain(chain: Optional[List[STTProvider]]):
    global _stt_override
    _stt_override = chain


async def transcribe_with_fallback(audio: bytes, mime_type: str, language: str) -> STTResult:
    last = STTResult(ok=False, provider="none", error="No provider")
    for provider in get_stt_chain():
        res = await provider.transcribe(audio, mime_type, language)
        if res.ok:
            return res
        last = res
    return last


# ------------------------------------------------------------------ TTS
async def synthesize_speech(text: str, language: str) -> Optional[Dict[str, Any]]:
    """Returns {"audio_base64","mime_type","provider"} or None when the browser should speak."""
    if settings.TTS_PROVIDER != "sarvam" or not settings.SARVAM_API_KEY:
        return None
    speaker = {"kn": "anushka", "hi": "anushka", "en": "anushka"}.get(language, "anushka")
    try:
        async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
            r = await client.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": settings.SARVAM_API_KEY, "Content-Type": "application/json"},
                json={"inputs": [text[:500]], "target_language_code": LANG_BCP47.get(language, "en-IN"),
                      "speaker": speaker, "model": settings.SARVAM_TTS_MODEL},
            )
        if r.status_code != 200:
            return None
        audios = r.json().get("audios") or []
        if not audios:
            return None
        return {"audio_base64": audios[0], "mime_type": "audio/wav", "provider": "sarvam"}
    except Exception as e:
        logger.warning("TTS failed: %s", type(e).__name__)
        return None


# ------------------------------------------------------------------ LLM
class LLMProvider:
    name = "base"
    available = False

    async def complete_json(self, system: str, user: str) -> Optional[str]:  # pragma: no cover
        raise NotImplementedError


class NullLLM(LLMProvider):
    name = "none"
    available = False

    async def complete_json(self, system, user):
        return None


class AnthropicLLM(LLMProvider):
    name = "anthropic"

    @property
    def available(self):
        return bool(settings.ANTHROPIC_API_KEY)

    async def complete_json(self, system, user):
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
                             "content-type": "application/json"},
                    json={"model": settings.ANTHROPIC_LLM_MODEL, "max_tokens": 1200, "temperature": 0,
                          "system": system, "messages": [{"role": "user", "content": user}]},
                )
            if r.status_code != 200:
                logger.warning("Anthropic LLM HTTP %s", r.status_code)
                return None
            blocks = r.json().get("content", [])
            return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        except Exception as e:
            logger.warning("Anthropic LLM failed: %s", type(e).__name__)
            return None


class OpenAILLM(LLMProvider):
    name = "openai"

    @property
    def available(self):
        return bool(settings.OPENAI_API_KEY)

    async def complete_json(self, system, user):
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={"model": settings.OPENAI_LLM_MODEL, "temperature": 0,
                          "response_format": {"type": "json_object"},
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                )
            if r.status_code != 200:
                return None
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            logger.warning("OpenAI LLM failed: %s", type(e).__name__)
            return None


_llm_override: Optional[LLMProvider] = None


def get_llm() -> LLMProvider:
    if _llm_override is not None:
        return _llm_override
    return {"anthropic": AnthropicLLM, "openai": OpenAILLM}.get((settings.LLM_PROVIDER or "none").lower(), NullLLM)()


def set_llm(provider: Optional[LLMProvider]):
    global _llm_override
    _llm_override = provider
