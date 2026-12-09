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
    language: Optional[str] = None            # detected: 'kn' | 'hi' | 'en' | other 2-letter code | None
    confidence: Optional[float] = None
    language_probability: Optional[float] = None
    provider: str = ""
    error: Optional[str] = None


class STTProvider:
    name = "base"

    async def transcribe(self, audio: bytes, mime_type: str, language: str, hints: Optional[List[str]] = None) -> STTResult:  # pragma: no cover
        raise NotImplementedError


class NullSTT(STTProvider):
    name = "none"

    async def transcribe(self, audio, mime_type, language, hints=None):
        return STTResult(ok=False, provider=self.name, error="No speech recognition provider configured")


def _error_text(r) -> str:
    """The provider's error message from a failed response (safe to log and store: it contains no credentials)."""
    try:
        body = r.json()
        err = body.get("error", body) if isinstance(body, dict) else body
        msg = err.get("message") if isinstance(err, dict) else None
        return str(msg or err)[:180]
    except Exception:
        return (r.text or "")[:180]


class SarvamSTT(STTProvider):
    """Sarvam AI speech-to-text (Saaras). Built for Indian languages including Kannada.
    language='auto' sends language_code=unknown so the model identifies the language (returned with a probability).
    The REST endpoint accepts <= 30 s per request, so recordings are converted to 16 kHz WAV and split into chunks (needs ffmpeg).
    `hints` (village/ward/department names) are sent as key terms; Sarvam supports them only on saaras:v4."""
    name = "sarvam"
    URL = "https://api.sarvam.ai/speech-to-text"

    async def _one(self, client: httpx.AsyncClient, data: bytes, mime: str, filename: str, language: str, hints):
        code = "unknown" if language in (None, "", "auto") else LANG_BCP47.get(language, "unknown")
        form = {"model": settings.SARVAM_STT_MODEL, "language_code": code}
        if settings.SARVAM_STT_MODEL.startswith("saaras"):
            form["mode"] = settings.SARVAM_STT_MODE
        if hints and settings.SARVAM_STT_MODEL.startswith("saaras:v4"):
            terms = [h.strip() for h in hints if h and h.strip()][: settings.STT_KEYTERMS_MAX]
            if terms:
                form["keyterms"] = json.dumps(terms, ensure_ascii=False)   # JSON array in one multipart field (per Sarvam docs)
        return await client.post(self.URL, headers={"api-subscription-key": settings.SARVAM_API_KEY},
                                 files={"file": (filename, data, mime)}, data=form)

    async def transcribe(self, audio, mime_type, language, hints=None):
        if not settings.SARVAM_API_KEY:
            return STTResult(ok=False, provider=self.name, error="SARVAM_API_KEY missing")
        from app.providers.audio_prep import to_wav_chunks
        try:
            chunks = await to_wav_chunks(audio)
        except RuntimeError as e:
            return STTResult(ok=False, provider=self.name, error=str(e)[:200])
        pieces = [(c, "audio/wav", f"part{i}.wav") for i, c in enumerate(chunks)] if chunks else [(audio, mime_type, "audio")]
        parts = []   # (text, lang2, probability)
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                for data, mime, fname in pieces:
                    r = await self._one(client, data, mime, fname, language, hints)
                    if r.status_code == 400 and hints:
                        # 400 = Sarvam rejected the request. The key terms are optional help, so try once without them.
                        logger.warning("Sarvam STT 400 with key terms (%s); retrying without them", _error_text(r))
                        r = await self._one(client, data, mime, fname, language, None)
                    if r.status_code != 200:
                        hint = " (install ffmpeg: recording may be over 30 s or in an unsupported format)" if (r.status_code == 422 and not chunks) else ""
                        detail = _error_text(r)
                        logger.warning("Sarvam STT HTTP %s: %s", r.status_code, detail)   # the provider's own message, never the key
                        return STTResult(ok=False, provider=self.name, error=f"HTTP {r.status_code}{hint}: {detail}"[:240])
                    body = r.json()
                    code = (body.get("language_code") or "")[:2] or None
                    prob = body.get("language_probability")
                    parts.append(((body.get("transcript") or "").strip(), code, float(prob) if prob is not None else None))
        except Exception as e:  # network, timeout, JSON
            logger.warning("Sarvam STT failed: %s", type(e).__name__)
            return STTResult(ok=False, provider=self.name, error=type(e).__name__)
        text = " ".join(t for t, _, _ in parts if t).strip()
        # the predominant language across chunks (by amount of text); its weakest probability is reported
        weight = {}
        for t, code, _ in parts:
            if code and t:
                weight[code] = weight.get(code, 0) + len(t)
        lang = max(weight, key=weight.get) if weight else None
        probs = [p for t, code, p in parts if code == lang and p is not None and t]
        prob = min(probs) if probs else None
        return STTResult(ok=bool(text), text=text, language=lang, confidence=prob, language_probability=prob,
                         provider=self.name, error=None if text else "EMPTY")


class OpenAISTT(STTProvider):
    name = "openai"
    URL = "https://api.openai.com/v1/audio/transcriptions"

    async def transcribe(self, audio, mime_type, language, hints=None):
        if not settings.OPENAI_API_KEY:
            return STTResult(ok=False, provider=self.name, error="OPENAI_API_KEY missing")
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    self.URL,
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    files={"file": ("audio", audio, mime_type)},
                    data={"model": settings.OPENAI_STT_MODEL, "language": language if language in ("kn", "hi", "en") else None,   # auto -> OpenAI detects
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


async def transcribe_with_fallback(audio: bytes, mime_type: str, language: str, hints: Optional[List[str]] = None) -> STTResult:
    last = STTResult(ok=False, provider="none", error="No provider")
    for provider in get_stt_chain():
        res = await provider.transcribe(audio, mime_type, language, hints)
        if res.ok:
            return res
        last = res
    return last


# ------------------------------------------------------------------ TTS
# S-13: voices the admin can pick. The names are Sarvam speaker ids; the live preview calls Sarvam, so a name the account does not
# offer fails there with Sarvam's own message. Replace the list with SARVAM_TTS_VOICES in .env (comma separated) if your account differs.
DEFAULT_VOICES = [
    ("shubh", "male"), ("aditya", "male"), ("rahul", "male"), ("rohan", "male"), ("amit", "male"), ("dev", "male"), ("varun", "male"),
    ("ritu", "female"), ("priya", "female"), ("neha", "female"), ("pooja", "female"), ("simran", "female"), ("kavya", "female"), ("ishita", "female"), ("shreya", "female"),
]


def voice_catalogue() -> list:
    names = [v.strip() for v in (settings.SARVAM_TTS_VOICES or "").split(",") if v.strip()]
    if names:
        return [{"id": n, "label": n.capitalize(), "gender": "unknown"} for n in names]
    return [{"id": n, "label": n.capitalize(), "gender": g} for n, g in DEFAULT_VOICES]


async def synthesize_speech(text: str, language: str, voice: Optional[str] = None, strict: bool = False) -> Optional[Dict[str, Any]]:
    """Returns {"audio_base64","mime_type","provider"} or None when the browser should speak.
    `voice` = the speaker chosen by the admin (default: SARVAM_TTS_SPEAKER). With strict=True a Sarvam error is raised as RuntimeError
    so the admin preview can show the real reason instead of silently falling back."""
    if settings.TTS_PROVIDER != "sarvam" or not settings.SARVAM_API_KEY:
        if strict:
            raise RuntimeError("TTS_PROVIDER is not sarvam or SARVAM_API_KEY is empty in apps/api/.env")
        return None
    base = {"text": text[:2500], "model": settings.SARVAM_TTS_MODEL, "speaker": (voice or settings.SARVAM_TTS_SPEAKER)}
    try:
        async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
            hdr = {"api-subscription-key": settings.SARVAM_API_KEY, "Content-Type": "application/json"}
            code = LANG_BCP47.get(language, "en-IN")
            r = await client.post("https://api.sarvam.ai/text-to-speech", headers=hdr, json={**base, "language_code": code})
            if r.status_code == 422:   # older accounts/docs name the field target_language_code
                r = await client.post("https://api.sarvam.ai/text-to-speech", headers=hdr, json={**base, "target_language_code": code})
        if r.status_code != 200:
            if strict:
                try:
                    why = str((r.json().get("error") or r.json()).get("message") if isinstance(r.json().get("error"), dict) else r.json())[:200]
                except Exception:
                    why = ""
                raise RuntimeError(f"Sarvam answered HTTP {r.status_code}. {why}".strip())
            return None
        audios = r.json().get("audios") or []
        if not audios:
            if strict:
                raise RuntimeError("Sarvam returned no audio")
            return None
        return {"audio_base64": "".join(audios), "mime_type": "audio/wav", "provider": "sarvam"}
    except RuntimeError:
        raise
    except Exception as e:
        logger.warning("TTS failed: %s", type(e).__name__)
        if strict:
            raise RuntimeError(type(e).__name__)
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


def _strip_think(text: Optional[str]) -> Optional[str]:
    import re
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip() if text else text


class SarvamLLM(LLMProvider):
    """Sarvam chat models (sarvam-30b / sarvam-105b), trained for Indian languages. OpenAI-style chat endpoint."""
    name = "sarvam"

    @property
    def available(self):
        return bool(settings.SARVAM_API_KEY)

    async def complete_json(self, system, user):
        try:
            async with httpx.AsyncClient(timeout=settings.PROVIDER_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    "https://api.sarvam.ai/v1/chat/completions",
                    headers={"api-subscription-key": settings.SARVAM_API_KEY, "Content-Type": "application/json"},
                    json={"model": settings.SARVAM_LLM_MODEL, "temperature": 0,
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            if r.status_code != 200:
                logger.warning("Sarvam LLM HTTP %s", r.status_code)
                return None
            return _strip_think(r.json()["choices"][0]["message"]["content"])
        except Exception as e:
            logger.warning("Sarvam LLM failed: %s", type(e).__name__)
            return None


class OllamaLLM(LLMProvider):
    """A model running on your own computer through Ollama (e.g. qwen2.5:7b). No data leaves the machine."""
    name = "ollama"

    @property
    def available(self):
        return bool(settings.OLLAMA_MODEL)

    async def complete_json(self, system, user):
        try:
            async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
                r = await client.post(
                    f"{settings.OLLAMA_URL.rstrip('/')}/api/chat",
                    json={"model": settings.OLLAMA_MODEL, "stream": False, "format": "json", "options": {"temperature": 0},
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            if r.status_code != 200:
                logger.warning("Ollama HTTP %s", r.status_code)
                return None
            return _strip_think(r.json().get("message", {}).get("content"))
        except Exception as e:
            logger.warning("Ollama failed: %s", type(e).__name__)
            return None


_llm_override: Optional[LLMProvider] = None


def get_llm() -> LLMProvider:
    if _llm_override is not None:
        return _llm_override
    return {"anthropic": AnthropicLLM, "openai": OpenAILLM, "sarvam": SarvamLLM, "ollama": OllamaLLM}.get((settings.LLM_PROVIDER or "none").lower(), NullLLM)()


def set_llm(provider: Optional[LLMProvider]):
    global _llm_override
    _llm_override = provider
