import json
import os
from datetime import datetime, timedelta, timezone
import httpx
import pytest

REAL_CLIENT = httpx.AsyncClient
from sqlalchemy import select
from conftest import FakeSTT, FakeLLM, WEBM, login
from helpers import confirm_by_voice, complete_contact, say
from app.providers import ai
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.entities import AudioRecording, Complaint, GramPanchayat, Employee, User
from app.services.audio_service import audio_service

API = "/api/v1"
UTTER = "Drainage water is overflowing onto the road near the government school in Belur and there is a bad smell"


def llm_ok():
    ai.set_llm(FakeLLM({"language": "en", "intent": "register_complaint", "category": "DRAINAGE_SEWAGE", "original_transcript": UTTER,
                        "cleaned_description": "Drainage water is overflowing onto the road near the Government School, causing an unpleasant smell.",
                        "description_en": "Drainage water is overflowing near the Government School.", "village": "Belur", "landmark": "government school",
                        "urgency": "normal", "missing_fields": [], "needs_clarification": False, "multiple_issues": [], "confidence": 0.93}))


# ===================================================================== END TO END (stage 5.6)
async def test_e2e_citizen_to_resolution_with_audio(client):
    ai.set_stt_chain([FakeSTT(UTTER)])
    llm_ok()
    # 1 homepage shows configured identity + 3 languages
    home = (await client.get(f"{API}/panchayat/public", params={"village_code": "BEL"})).json()
    assert home["configured"] and set(home["languages"]) == {"kn", "hi", "en"} and home["selected_village"]["name"] == "Belur"
    # 2 language selection, 3-4 record + STT + AI
    s = (await client.post(f"{API}/conversation/session", json={"language": "kn", "village_code": "BEL"})).json()
    tok = s["session_token"]
    assert "ನಮಸ್ಕಾರ" in s["system_response"]                                   # Kannada greeting
    r = (await client.post(f"{API}/conversation/audio", data={"session_token": tok, "consent": "true", "duration_seconds": "7"},
                           files={"file": ("a.webm", WEBM, "audio/webm")})).json()
    # 5 only what is missing is asked (village known from the page): name, mobile; 6 summary, 7 read-back in Kannada
    assert r["missing_fields"] == ["name"] and "ಹೆಸರು" in r["system_response"]
    r = await complete_contact(client, tok, r)
    assert r["current_state"] == "CONFIRMATION" and "ಗ್ರಾಮ" in r["system_response"] and "Belur" in r["system_response"]
    assert "ಇಲಾಖೆ" in r["system_response"]                                     # department announced in Kannada
    # 8 switch language before submission: prompt regenerates
    r = (await client.post(f"{API}/conversation/language", json={"session_token": tok, "language": "hi"})).json()
    assert "गाँव" in r["system_response"]
    # 9 confirm
    r = await say(client, tok, "yes")                                          # spoken yes registers it (language is now Hindi: 'yes' still works)
    ticket, cid = r["ticket_id"], r["complaint_id"]
    assert ticket.startswith("GS-")
    # 10 department assignment + audio attached
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{cid}", headers=admin)).json()
    assert "Sanitation" in c["department_name"] and c["employee_name"] and c["audio"]["transcription_status"] == "SUCCEEDED"
    assert c["audio"]["transcript_original"] == UTTER and c["original_transcript"] == UTTER and c["ai_summary"] == c["clean_description"]
    # 11 employee plays original audio
    async with AsyncSessionLocal() as db:
        cc = (await db.execute(select(Complaint).where(Complaint.id == cid))).scalars().first()
        e = (await db.execute(select(Employee).where(Employee.id == cc.assigned_employee_id))).scalars().first()
        uname = (await db.execute(select(User).where(User.id == e.user_id))).scalars().first().username
    emp = await login(client, uname)
    play = await client.get(f"{API}/audio/{c['audio']['id']}/stream", headers=emp)
    assert play.status_code == 200 and play.content == WEBM
    # 12-13 status updates and resolution evidence
    assert (await client.patch(f"{API}/complaints/{cid}/status", headers=emp, json={"new_status": "IN_PROGRESS", "notes": "On site"})).status_code == 200
    ev = (await client.post(f"{API}/attachments/evidence", headers=emp, files={"file": ("e.png", b"\x89PNG\r\n\x1a\n" + b"2" * 40, "image/png")})).json()
    res = await client.patch(f"{API}/complaints/{cid}/status", headers=emp, json={"new_status": "RESOLVED", "resolution_notes": "Drain cleaned and flowing", "evidence_urls": [ev["file_url"]]})
    assert res.status_code == 200
    # 14 citizen tracking (public-safe + owner view)
    pub = (await client.get(f"{API}/public/track/{ticket}")).json()
    assert pub["status"] == "RESOLVED"
    own = (await client.post(f"{API}/public/track/{ticket}/verify", json={"phone_last4": "1111"})).json()
    assert own["resolution_notes"] == "Drain cleaned and flowing"
    # full audit trail
    full = (await client.get(f"{API}/complaints/{cid}", headers=admin)).json()
    assert [e["new_status"] for e in full["events"] if e["event_type"] in ("CREATED", "STATUS_CHANGE")] == ["ASSIGNED", "IN_PROGRESS", "RESOLVED"]


async def test_e2e_when_transcription_fails_nothing_is_lost(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="ConnectError")])
    s = (await client.post(f"{API}/conversation/session", json={"language": "kn", "village_code": "RAM"})).json()
    tok = s["session_token"]
    r = (await client.post(f"{API}/conversation/audio", data={"session_token": tok, "consent": "true", "duration_seconds": "4", "speech_detected": "true"},
                           files={"file": ("a.webm", WEBM, "audio/webm")})).json()
    assert r["current_state"] == "SUCCESS" and r["needs_review"] is True          # speech service down: filed for the officer straight away
    admin = await login(client, "admin")
    full = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert full["status"] == "PENDING_VERIFICATION" and full["audio"]["transcription_status"] == "FAILED"
    assert (await client.get(f"{API}/audio/{full['audio']['id']}/stream", headers=admin)).content == WEBM
    assert full["village_name"] == "Rampur"


async def test_typed_text_fallback_works_when_microphone_unavailable(client):
    llm_ok()
    s = (await client.post(f"{API}/conversation/session", json={"language": "en", "village_code": "BEL"})).json()
    r = (await client.post(f"{API}/conversation/message", json={"session_token": s["session_token"], "user_speech_text": UTTER})).json()
    assert r["audio_id"] is None
    r = await confirm_by_voice(client, s["session_token"], r)
    assert r["ticket_id"]


async def test_ivr_call_flow_through_conversation_engine(client):
    llm_ok()
    call = {"call_sid": "CA1"}
    started = await client.post(f"{API}/telephony/inbound", json={"call_sid": "CA1", "caller_number": "9000033333", "called_number": "1800"})
    assert started.status_code == 200, started.text
    r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": UTTER})).json()
    assert r["turn_result"]["current_state"] in ("CONFIRMATION", "ASKING_CLARIFICATION")
    for _ in range(3):
        st = r["turn_result"]
        if st["current_state"] != "ASKING_CLARIFICATION":
            break
        r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": "government school" if st["missing_fields"] == ["landmark"] else "Belur"})).json()
    assert r["turn_result"]["current_state"] == "CONFIRMATION"
    r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": "yes"})).json()
    assert r["turn_result"]["current_state"] == "SUCCESS" and r["turn_result"]["ticket_id"]


# ===================================================================== PROVIDERS with mocked HTTP
def mock_client(handler):
    real = REAL_CLIENT
    return lambda *a, **k: real(*a, transport=httpx.MockTransport(handler), **{x: y for x, y in k.items() if x != "transport"})


async def _no_ffmpeg(*a, **k):
    return None


async def test_sarvam_stt_request_shape_and_parsing(monkeypatch):
    from app.providers import audio_prep
    monkeypatch.setattr(audio_prep, "to_wav_chunks", _no_ffmpeg)
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["key"], seen["body"] = str(req.url), req.headers.get("api-subscription-key"), req.content
        return httpx.Response(200, json={"transcript": "ಬೇಲೂರಿನಲ್ಲಿ ಚರಂಡಿ ಕಟ್ಟಿದೆ", "language_code": "kn-IN"})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.SARVAM_API_KEY = "k123"
    res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")
    settings.SARVAM_API_KEY = ""
    assert res.ok and res.text.startswith("ಬೇಲೂರಿನಲ್ಲಿ") and res.language == "kn"
    assert seen["url"] == "https://api.sarvam.ai/speech-to-text" and seen["key"] == "k123" and b"kn-IN" in seen["body"]
    assert b"saaras:v4" in seen["body"] and b"transcribe" in seen["body"]          # current documented model + mode


async def test_stt_http_errors_timeouts_and_empty_become_explicit_failures(monkeypatch):
    from app.providers import audio_prep
    monkeypatch.setattr(audio_prep, "to_wav_chunks", _no_ffmpeg)
    settings.SARVAM_API_KEY = "k"
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: httpx.Response(500)))
    assert (await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")).error.startswith("HTTP 500")

    def boom(r): raise httpx.ConnectTimeout("t")
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(boom))
    assert (await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")).ok is False
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: httpx.Response(200, json={"transcript": "  "})))
    res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")
    settings.SARVAM_API_KEY = ""
    assert res.ok is False and res.error == "EMPTY"
    assert (await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")).error == "SARVAM_API_KEY missing"


async def test_fallback_provider_used_when_primary_fails():
    a, b = FakeSTT(ok=False, error="down"), FakeSTT("recovered text")
    ai.set_stt_chain([a, b])
    res = await ai.transcribe_with_fallback(WEBM, "audio/webm", "en")
    assert res.ok and res.text == "recovered text" and a.calls == 1 and b.calls == 1


async def test_openai_stt_and_anthropic_llm_request_shapes(monkeypatch):
    seen = {}

    def handler(req: httpx.Request):
        seen[req.url.host] = (req.headers, req.content)
        if req.url.host == "api.openai.com":
            return httpx.Response(200, json={"text": "hello there"})
        return httpx.Response(200, json={"content": [{"type": "text", "text": "{\"intent\":\"unclear\"}"}]})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.OPENAI_API_KEY, settings.ANTHROPIC_API_KEY = "ok", "ak"
    r = await ai.OpenAISTT().transcribe(WEBM, "audio/webm", "en")
    out = await ai.AnthropicLLM().complete_json("sys", "user")
    settings.OPENAI_API_KEY = settings.ANTHROPIC_API_KEY = ""
    assert r.ok and r.text == "hello there" and out == "{\"intent\":\"unclear\"}"
    h, body = seen["api.anthropic.com"]
    assert h["x-api-key"] == "ak" and h["anthropic-version"] == "2023-06-01" and json.loads(body)["model"] == settings.ANTHROPIC_LLM_MODEL


async def test_llm_http_failure_returns_none_and_system_degrades(client, monkeypatch):
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: httpx.Response(503)))
    settings.ANTHROPIC_API_KEY = "ak"
    ai.set_llm(ai.AnthropicLLM())
    try:
        s = (await client.post(f"{API}/conversation/session", json={"language": "en"})).json()
        r = (await client.post(f"{API}/conversation/message", json={"session_token": s["session_token"], "user_speech_text": "Drainage is blocked in Belur near temple"})).json()
        assert r["collected_data"]["degraded"] and r["collected_data"]["needs_review"]
    finally:
        settings.ANTHROPIC_API_KEY = ""


async def test_tts_falls_back_to_browser_when_not_configured(client):
    s = (await client.post(f"{API}/conversation/session", json={"language": "kn"})).json()
    r = (await client.post(f"{API}/conversation/tts", json={"session_token": s["session_token"], "text": "ನಮಸ್ಕಾರ", "language": "kn"})).json()
    assert r["provider"] == "browser" and r["language"] == "kn"


# ===================================================================== RETENTION
async def test_retention_purge_removes_expired_draft_audio_only(client):
    ai.set_stt_chain([FakeSTT(UTTER)])
    llm_ok()
    s1 = (await client.post(f"{API}/conversation/session", json={"language": "en", "village_code": "BEL"})).json()
    await client.post(f"{API}/conversation/audio", data={"session_token": s1["session_token"], "consent": "true"}, files={"file": ("a.webm", WEBM, "audio/webm")})
    s2 = (await client.post(f"{API}/conversation/session", json={"language": "en", "village_code": "BEL"})).json()
    r2 = (await client.post(f"{API}/conversation/audio", data={"session_token": s2["session_token"], "consent": "true"}, files={"file": ("b.webm", WEBM + b"1", "audio/webm")})).json()
    await confirm_by_voice(client, s2["session_token"], r2)
    async with AsyncSessionLocal() as db:
        for r in (await db.execute(select(AudioRecording))).scalars().all():
            r.retention_until = datetime.now(timezone.utc) - timedelta(days=1) if r.complaint_id is None else r.retention_until
        await db.commit()
        assert await audio_service.purge_expired(db) == 1
        rows = (await db.execute(select(AudioRecording))).scalars().all()
        assert sorted(bool(r.deleted_at) for r in rows) == [False, True]
        linked = next(r for r in rows if r.complaint_id)
        assert linked.retention_until.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc) + timedelta(days=365)   # long policy once linked


# ===================================================================== Sarvam chunking (real ffmpeg when installed)
import shutil
import subprocess
import tempfile

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_audio(seconds, fmt="webm", codec="libopus"):
    d = tempfile.mkdtemp()
    out = os.path.join(d, f"t.{fmt}")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", codec, out], check=True)
    return open(out, "rb").read()


@needs_ffmpeg
async def test_long_recording_is_split_into_30s_safe_wav_chunks():
    from app.providers.audio_prep import to_wav_chunks
    chunks = await to_wav_chunks(make_audio(70))
    assert len(chunks) == 3 and all(c[:4] == b"RIFF" for c in chunks)
    import wave, io
    lens = [wave.open(io.BytesIO(c)).getnframes() / 16000 for c in chunks]
    assert max(lens) <= 26 and abs(sum(lens) - 70) < 1                      # each part < Sarvam's 30 s limit, nothing lost


@needs_ffmpeg
async def test_sarvam_stt_sends_each_chunk_and_joins_text(monkeypatch):
    sent = []

    def handler(req: httpx.Request):
        sent.append(req.content)
        return httpx.Response(200, json={"transcript": f"part{len(sent)}", "language_code": "kn-IN", "language_probability": 0.9 - 0.1 * len(sent)})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.SARVAM_API_KEY = "k"
    res = await ai.SarvamSTT().transcribe(make_audio(60), "audio/webm", "kn")
    settings.SARVAM_API_KEY = ""
    assert res.ok and res.text == "part1 part2 part3" and len(sent) == 3 and res.language == "kn"
    assert all(b"RIFF" in c and b"audio/wav" in c for c in sent) and abs(res.confidence - 0.6) < 1e-6   # worst chunk reported


async def test_sarvam_without_ffmpeg_long_audio_fails_explicitly_with_hint(monkeypatch):
    from app.providers import audio_prep
    monkeypatch.setattr(audio_prep, "to_wav_chunks", _no_ffmpeg)
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: httpx.Response(422)))
    settings.SARVAM_API_KEY = "k"
    res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")
    settings.SARVAM_API_KEY = ""
    assert res.ok is False and "ffmpeg" in res.error


async def test_undecodable_audio_is_explicit_failure_not_crash():
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    settings.SARVAM_API_KEY = "k"
    res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn")      # fake header, not real audio
    settings.SARVAM_API_KEY = ""
    assert res.ok is False and "ffmpeg" in res.error.lower()


# ===================================================================== LLM providers: Sarvam and local Ollama
async def test_ollama_local_qwen_request_shape_and_json_mode(monkeypatch):
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, json={"message": {"content": "<think>reasoning {not json}</think>{\"intent\": \"unclear\"}"}})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.OLLAMA_MODEL = "qwen2.5:7b"
    llm = ai.OllamaLLM()
    out = await llm.complete_json("sys", "usr")
    settings.OLLAMA_MODEL = ""
    assert llm.name == "ollama" and out == '{"intent": "unclear"}'                   # reasoning tags stripped
    assert seen["url"] == "http://localhost:11434/api/chat" and seen["body"]["model"] == "qwen2.5:7b"
    assert seen["body"]["format"] == "json" and seen["body"]["stream"] is False and seen["body"]["options"]["temperature"] == 0
    assert ai.OllamaLLM().available is False                                        # no model configured -> not available


async def test_ollama_down_returns_none_and_system_degrades(client, monkeypatch):
    def boom(r): raise httpx.ConnectError("refused")
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(boom))
    settings.OLLAMA_MODEL = "qwen2.5:7b"
    ai.set_llm(ai.OllamaLLM())
    try:
        s = (await client.post(f"{API}/conversation/session", json={"language": "en"})).json()
        r = (await client.post(f"{API}/conversation/message", json={"session_token": s["session_token"], "user_speech_text": "Drainage is blocked in Belur near temple"})).json()
        assert r["collected_data"]["degraded"] and r["collected_data"]["needs_review"]   # model offline -> safe fallback, flagged
    finally:
        settings.OLLAMA_MODEL = ""


async def test_local_model_output_still_goes_through_backend_validation(client, monkeypatch):
    """A weak local model that hallucinates must not be able to invent a village or category."""
    bad = {"language": "kn", "intent": "register_complaint", "category": "NOT_A_CATEGORY", "cleaned_description": "x y z problem here",
           "village": "Atlantis", "landmark": "Eiffel Tower", "ward": 99, "confidence": 0.99}

    def handler(req): return httpx.Response(200, json={"message": {"content": json.dumps(bad)}})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.OLLAMA_MODEL = "qwen2.5:7b"
    ai.set_llm(ai.OllamaLLM())
    try:
        s = (await client.post(f"{API}/conversation/session", json={"language": "kn"})).json()
        d = (await client.post(f"{API}/conversation/message", json={"session_token": s["session_token"], "user_speech_text": "ನಮ್ಮ ಊರಿನಲ್ಲಿ ಸಮಸ್ಯೆ ಇದೆ"})).json()["collected_data"]
        assert not d.get("village_id") and not d.get("landmark") and not d.get("ward_id")
        assert d.get("category") != "NOT_A_CATEGORY" and not d.get("cleaned_description")   # invented values rejected; a vague short sentence is asked about again
    finally:
        settings.OLLAMA_MODEL = ""


async def test_sarvam_llm_request_shape(monkeypatch):
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["key"], seen["body"] = str(req.url), req.headers.get("api-subscription-key"), json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"intent\":\"unclear\"}"}}]})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.SARVAM_API_KEY = "sk"
    out = await ai.SarvamLLM().complete_json("sys", "usr")
    settings.SARVAM_API_KEY = ""
    assert out == '{"intent":"unclear"}' and seen["url"] == "https://api.sarvam.ai/v1/chat/completions" and seen["key"] == "sk"
    assert seen["body"]["model"] == settings.SARVAM_LLM_MODEL and seen["body"]["messages"][0]["role"] == "system"


async def test_provider_registry_selects_ollama_and_sarvam():
    for name, cls in (("ollama", ai.OllamaLLM), ("sarvam", ai.SarvamLLM), ("anthropic", ai.AnthropicLLM), ("none", ai.NullLLM)):
        settings.LLM_PROVIDER = name
        try:
            assert isinstance(ai.get_llm(), cls)
        finally:
            settings.LLM_PROVIDER = "none"


# ===================================================================== Sarvam TTS
async def test_sarvam_tts_request_decode_and_422_retry(monkeypatch):
    calls = []

    def handler(req: httpx.Request):
        body = json.loads(req.content)
        calls.append(body)
        if "language_code" in body:
            return httpx.Response(422)
        return httpx.Response(200, json={"audios": ["UklG", "Rg=="]})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.TTS_PROVIDER, settings.SARVAM_API_KEY = "sarvam", "k"
    try:
        r = await ai.synthesize_speech("ನಮಸ್ಕಾರ", "kn")
    finally:
        settings.TTS_PROVIDER, settings.SARVAM_API_KEY = "browser", ""
    assert r["audio_base64"] == "UklGRg==" and r["mime_type"] == "audio/wav"
    assert calls[0]["model"] == "bulbul:v3" and calls[0]["language_code"] == "kn-IN" and calls[1]["target_language_code"] == "kn-IN"


# ===================================================================== Sarvam 400 handling (owner's live log showed HTTP 400 on every recording)
async def test_sarvam_400_with_key_terms_is_retried_without_them(monkeypatch):
    from app.providers import audio_prep
    sent = []

    async def no_chunks(*a, **k): return None
    monkeypatch.setattr(audio_prep, "to_wav_chunks", no_chunks)

    def handler(req: httpx.Request):
        sent.append(req.content)
        if b"keyterms" in req.content:
            return httpx.Response(400, json={"error": {"message": "keyterms invalid", "code": "invalid_request_error"}})
        return httpx.Response(200, json={"transcript": "drain is blocked", "language_code": "en-IN", "language_probability": 0.9})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.SARVAM_API_KEY = "k"
    try:
        res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "auto", ["Belur", "ಬೇಲೂರು"])
    finally:
        settings.SARVAM_API_KEY = ""
    assert res.ok and res.text == "drain is blocked" and len(sent) == 2 and b"keyterms" in sent[0] and b"keyterms" not in sent[1]


async def test_sarvam_persistent_400_reports_the_providers_own_message(monkeypatch):
    from app.providers import audio_prep

    async def no_chunks(*a, **k): return None
    monkeypatch.setattr(audio_prep, "to_wav_chunks", no_chunks)
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: httpx.Response(400, json={"error": {"message": "Unsupported audio codec", "code": "invalid_request_error"}})))
    settings.SARVAM_API_KEY = "secret-key-value"
    try:
        res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "auto", None)
    finally:
        settings.SARVAM_API_KEY = ""
    assert res.ok is False and "HTTP 400" in res.error and "Unsupported audio codec" in res.error and "secret-key-value" not in res.error
