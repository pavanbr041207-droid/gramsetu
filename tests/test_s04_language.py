"""S-04: automatic language identification, key terms, service-failure wording, health diagnostics."""
import json
import httpx
import pytest
from conftest import FakeSTT, FakeLLM, WEBM, login
from helpers import say, complete_contact
from app.providers import ai
from app.core.config import settings

API = "/api/v1"
KN = "ನಮ್ಮ ಊರಿನಲ್ಲಿ ಚರಂಡಿ ಕಟ್ಟಿಕೊಂಡಿದೆ ಬೇಲೂರು"
HI = "बेलूर में नाली बंद है"
EN = "The drain is blocked in Belur near the school"
REAL = httpx.AsyncClient


def llm(language="en", **kw):
    base = {"language": language, "intent": "register_complaint", "category": "DRAINAGE_SEWAGE", "original_transcript": "",
            "cleaned_description": "Drain is blocked near the school.", "description_en": "Drain is blocked near the school.",
            "village": "Belur", "landmark": "school", "urgency": "normal", "missing_fields": [], "needs_clarification": False,
            "multiple_issues": [], "confidence": 0.9}
    base.update(kw)
    ai.set_llm(FakeLLM(base))


async def start(client, language="auto", hint=None):
    r = await client.post(f"{API}/conversation/session", json={"language": language, "language_hint": hint, "village_code": "BEL"})
    assert r.status_code == 200, r.text
    return r.json()


async def speak(client, tok, stt, n=0):
    ai.set_stt_chain([stt])
    r = await client.post(f"{API}/conversation/audio", data={"session_token": tok, "consent": "true", "duration_seconds": "3"},
                          files={"file": (f"a{n}.webm", WEBM + bytes([n]), "audio/webm")})
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ greeting and mode
async def test_auto_session_greets_in_all_three_languages_phone_language_first(client):
    s = await start(client, hint="hi")
    segs = s["speech_segments"]
    assert [x["language"] for x in segs] == ["hi", "kn", "en"]
    assert "नमस्ते" in segs[0]["text"] and "ನಮಸ್ಕಾರ" in segs[1]["text"] and "Namaste" in segs[2]["text"]
    assert s["language_mode"] == "auto" and s["language_detected"] is False and s["language"] == "hi"


async def test_auto_is_the_default_and_unknown_hint_falls_back_to_kannada(client):
    r = await client.post(f"{API}/conversation/session", json={})
    d = r.json()
    assert d["language_mode"] == "auto" and d["language"] == settings.AUTO_LANGUAGE_DEFAULT


async def test_explicit_language_is_manual_and_fixed(client):
    s = await start(client, language="kn")
    assert s["language_mode"] == "manual" and s["language_detected"] is True and s["speech_segments"] == []


# ------------------------------------------------------------------ detection from the first utterance
@pytest.mark.parametrize("code,text,marker", [("kn", KN, "ಗುರುತು"), ("hi", HI, "पहचान"), ("en", EN, "your name")])
async def test_first_utterance_sets_the_conversation_language(client, code, text, marker):
    llm(language=code)
    s = await start(client, hint="en")
    stt = FakeSTT(text, detected=code, prob=0.93)
    r = await speak(client, s["session_token"], stt)
    assert stt.last_language == "auto"                                                 # the engine was asked to identify it
    assert r["language"] == code and r["language_detected"] is True
    assert marker in r["system_response"]                                             # the next question (landmark) is in the spoken language
    assert r["transcript"] == text                                                     # original transcript kept in its own language


async def test_key_terms_are_sent_to_the_speech_engine(client):
    llm()
    s = await start(client)
    stt = FakeSTT(EN, detected="en")
    await speak(client, s["session_token"], stt)
    hints = stt.last_hints
    assert "Belur" in hints and "ಬೇಲೂರು" in hints and "बेलूर" in hints and "Rampur" in hints      # villages in every script
    assert any("ನೈರ್ಮಲ್ಯ" in h for h in hints)                                          # department names


# ------------------------------------------------------------------ low confidence / unsupported -> ask again by voice
async def test_low_confidence_first_utterance_is_asked_again_in_all_languages(client):
    llm()
    s = await start(client, hint="kn")
    r = await speak(client, s["session_token"], FakeSTT(EN, detected="en", prob=0.3))
    assert r["language_detected"] is False and r["current_state"] == "LISTENING"
    assert [x["language"] for x in r["speech_segments"]] == ["kn", "hi", "en"]
    assert "Kannada, Hindi or English" in r["speech_segments"][2]["text"]
    assert not r["collected_data"].get("cleaned_description")                         # nothing was guessed from an unclear utterance


async def test_unsupported_language_is_asked_again(client):
    llm()
    s = await start(client)
    r = await speak(client, s["session_token"], FakeSTT("வணக்கம் பிரச்சனை", detected="ta", prob=0.95))
    assert r["language_detected"] is False and r["speech_segments"]


async def test_missing_language_code_is_asked_again_then_proceeds_in_phone_language(client):
    llm()
    s = await start(client, hint="en")
    tok = s["session_token"]
    r = await speak(client, tok, FakeSTT(EN, detected=None, prob=None), 1)
    assert r["language_detected"] is False
    r = await speak(client, tok, FakeSTT(EN, detected=None, prob=None), 2)               # second time: never loop, carry on
    assert r["language_detected"] is True and r["language"] == "en" and r["collected_data"]["cleaned_description"]


async def test_speech_engine_and_ai_disagreement_triggers_one_confirmation(client):
    llm(language="hi")                                                                   # the AI heard Hindi
    s = await start(client, hint="en")
    tok = s["session_token"]
    r = await speak(client, tok, FakeSTT(EN, detected="en", prob=0.9), 1)                # the speech engine said English
    assert r["language_detected"] is False and r["speech_segments"] and r["collected_data"].get("language_cross_checked")
    r = await speak(client, tok, FakeSTT(HI, detected="hi", prob=0.9), 2)                # asked again: accepted, no second check
    assert r["language"] == "hi" and r["language_detected"] is True and r["collected_data"].get("cleaned_description")


# ------------------------------------------------------------------ consistency
async def test_language_stays_fixed_and_switches_only_after_two_consecutive_turns(client):
    llm(language="kn")
    s = await start(client, hint="en")
    tok = s["session_token"]
    r = await speak(client, tok, FakeSTT(KN, detected="kn"), 1)
    assert r["language"] == "kn"
    r = await speak(client, tok, FakeSTT("near the school", detected="en"), 2)            # one English turn: stays Kannada
    assert r["language"] == "kn"
    r = await speak(client, tok, FakeSTT("ಶಾಲೆ", detected="kn"), 3)                      # streak broken
    assert r["language"] == "kn"
    r = await speak(client, tok, FakeSTT("Ravi", detected="hi"), 4)
    r = await speak(client, tok, FakeSTT("रवि", detected="hi"), 5)                        # two in a row: switch
    assert r["language"] == "hi"


async def test_low_probability_later_turns_do_not_change_the_language(client):
    llm(language="kn")
    s = await start(client)
    tok = s["session_token"]
    await speak(client, tok, FakeSTT(KN, detected="kn"), 1)
    for n in (2, 3, 4):
        r = await speak(client, tok, FakeSTT("ok", detected="en", prob=0.2), n)
    assert r["language"] == "kn"


async def test_manual_choice_overrides_detection_and_is_sent_to_the_engine(client):
    llm(language="hi")
    s = await start(client)
    tok = s["session_token"]
    r = (await client.post(f"{API}/conversation/language", json={"session_token": tok, "language": "hi"})).json()
    assert r["language_mode"] == "manual" and r["language"] == "hi"
    stt = FakeSTT(HI, detected="kn", prob=0.99)                                           # engine disagrees: ignored in manual mode
    r = await speak(client, tok, stt)
    assert stt.last_language == "hi" and r["language"] == "hi"


async def test_typed_text_identifies_language_from_its_script(client):
    llm(language="kn")
    s = await start(client, hint="en")
    r = await say(client, s["session_token"], KN)
    assert r["language"] == "kn" and r["language_detected"] is True


async def test_mixed_kannada_english_sentence_is_understood_and_kept_as_spoken(client):
    mixed = "ನಮ್ಮ street ನಲ್ಲಿ drainage problem ಇದೆ"
    llm(language="kn", cleaned_description="ನಮ್ಮ ಬೀದಿಯಲ್ಲಿ ಚರಂಡಿ ಸಮಸ್ಯೆ ಇದೆ")
    s = await start(client)
    r = await speak(client, s["session_token"], FakeSTT(mixed, detected="kn", prob=0.8))
    assert r["transcript"] == mixed and r["collected_data"]["category"] == "DRAINAGE_SEWAGE"
    assert r["collected_data"]["original_transcript"] == mixed


# ------------------------------------------------------------------ service failures are not "I could not hear you"
@pytest.mark.parametrize("lang,word", [("en", "not working"), ("hi", "काम नहीं कर रही"), ("kn", "ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ")])
async def test_service_failure_message_in_each_language(client, lang, word):
    s = await start(client, language=lang)
    r = await speak(client, s["session_token"], FakeSTT(ok=False, error="HTTP 403"))
    assert word in r["system_response"] and r["ticket_id"] and r["needs_review"] is True


# ------------------------------------------------------------------ diagnostics
async def test_health_reports_provider_readiness_without_exposing_secrets(client):
    settings.SARVAM_API_KEY = "super-secret-value-123"
    try:
        h = (await client.get(f"{API}/health")).json()
    finally:
        settings.SARVAM_API_KEY = ""
    assert h["stt_key_present"]["sarvam"] is True and "ffmpeg_available" in h and h["stt_model"] == "saaras:v4"
    assert "super-secret-value-123" not in json.dumps(h)


# ------------------------------------------------------------------ Sarvam request shape for auto-detection
def mock_client(handler):
    return lambda *a, **k: REAL(*a, transport=httpx.MockTransport(handler), **{x: y for x, y in k.items() if x != "transport"})


async def test_sarvam_auto_detect_request_keyterms_and_chunk_language_majority(monkeypatch):
    from app.providers import audio_prep
    sent = []

    async def chunks(audio, chunk_seconds=None):
        return [b"RIFFaaaa", b"RIFFbbbb", b"RIFFcccc"]
    monkeypatch.setattr(audio_prep, "to_wav_chunks", chunks)
    replies = iter([("ನಮಸ್ಕಾರ ಚರಂಡಿ ಸಮಸ್ಯೆ", "kn-IN", 0.9), ("ok", "en-IN", 0.5), ("ಬೇಲೂರು", "kn-IN", 0.7)])

    def handler(req: httpx.Request):
        sent.append(req.content)
        t, c, p = next(replies)
        return httpx.Response(200, json={"transcript": t, "language_code": c, "language_probability": p})
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(handler))
    settings.SARVAM_API_KEY = "k"
    try:
        res = await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "auto", ["Belur", "ಬೇಲೂರು"])
    finally:
        settings.SARVAM_API_KEY = ""
    body = sent[0]
    assert b"unknown" in body and b"saaras:v4" in body and b"keyterms" in body and "ಬೇಲೂರು".encode() in body
    assert res.language == "kn" and abs(res.language_probability - 0.7) < 1e-9                  # predominant language, weakest probability
    assert res.text.startswith("ನಮಸ್ಕಾರ") and len(sent) == 3


async def test_key_terms_only_on_v4_and_capped(monkeypatch):
    from app.providers import audio_prep
    seen = []

    async def none_chunks(*a, **k): return None
    monkeypatch.setattr(audio_prep, "to_wav_chunks", none_chunks)
    monkeypatch.setattr(ai.httpx, "AsyncClient", mock_client(lambda r: (seen.append(r.content), httpx.Response(200, json={"transcript": "x", "language_code": "en-IN"}))[1]))
    settings.SARVAM_API_KEY = "k"
    try:
        await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "en", [f"term{i}" for i in range(100)])
        settings.SARVAM_STT_MODEL = "saaras:v3"
        await ai.SarvamSTT().transcribe(WEBM, "audio/webm", "kn", ["Belur"])
    finally:
        settings.SARVAM_API_KEY, settings.SARVAM_STT_MODEL = "", "saaras:v4"
    assert seen[0].count(b'"term') == settings.STT_KEYTERMS_MAX and b"en-IN" in seen[0]          # specific language when known, capped list
    assert b"keyterms" not in seen[1] and b"kn-IN" in seen[1]                                    # v3 does not get key terms


# ------------------------------------------------------------------ evaluation script metrics
def test_eval_script_word_and_character_error_rates():
    import importlib.util, os
    spec = importlib.util.spec_from_file_location("eval_asr", os.path.join(os.path.dirname(__file__), "..", "scripts", "eval_asr.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.wer("the drain is blocked", "the drain is blocked") == 0
    assert m.wer("the drain is blocked", "the drain blocked") == 0.25                         # one deletion in four words
    assert m.wer("ನಮ್ಮ ಊರಿನಲ್ಲಿ ಚರಂಡಿ ಕಟ್ಟಿದೆ", "ನಮ್ಮ ಊರಿನಲ್ಲಿ ಚರಂಡಿ ಕಟ್ಟಿದೆ.") == 0           # punctuation ignored
    assert m.cer("drain", "drane") == 0.4 and m.cer("drain", "drain") == 0 and m.wer("a b", "") == 1.0


async def test_key_terms_are_clean_short_and_never_filler(client):
    from app.core.database import AsyncSessionLocal
    from app.models.entities import Complaint
    from sqlalchemy import update
    from app.services.audio_service import AudioService
    llm()
    s = await start(client)
    await speak(client, s["session_token"], FakeSTT(EN, detected="en"))
    async with AsyncSessionLocal() as db:
        await db.execute(update(Complaint).values(landmark="no landmark"))                 # filler recorded as a landmark
        c = (await db.execute(__import__("sqlalchemy").select(Complaint).limit(1))).scalars().first()
        c.landmark = "a very very long description of a place that is clearly not a name at all"
        await db.commit()
        terms = await AudioService.build_hints(db)
    assert "Belur" in terms and "no landmark" not in [x.lower() for x in terms]
    assert all(len(x) <= 40 and len(x.split()) <= 4 and "\n" not in x for x in terms)
