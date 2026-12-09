"""S-13: auto language, finish words, cancel with discard, camera, admin voice, IVR audio in three languages, conversation turns."""
import os

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.entities import AudioRecording, Attachment, ConversationMessage, GramPanchayat
from app.providers import ai
from app.services.finish_words import strip_finish_words, is_cancel_intent
from conftest import FakeSTT, WEBM, login
from helpers import say, complete_contact, API

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff" + b"\x00" * 64


@pytest.fixture(autouse=True)
def _restore():
    keep = (settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS, settings.TTS_PROVIDER, settings.SARVAM_API_KEY, settings.FINISH_CHECK_MAX_BYTES, settings.FINISH_WORDS_EXTRA)
    yield
    (settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS, settings.TTS_PROVIDER, settings.SARVAM_API_KEY, settings.FINISH_CHECK_MAX_BYTES, settings.FINISH_WORDS_EXTRA) = keep


async def start(client, lang="en", **extra):
    r = await client.post(f"{API}/session", json={"language": lang, "village_code": "BEL", **extra})
    assert r.status_code == 200, r.text
    return r.json()


async def upload(client, tok, dur="4", speech="true"):
    r = await client.post(f"{API}/audio", data={"session_token": tok, "consent": "true", "duration_seconds": dur, "speech_detected": speech},
                          files={"file": ("c.webm", WEBM, "audio/webm")})
    assert r.status_code == 200, r.text
    return r.json()


# ============================================================ auto language
async def test_language_is_identified_from_the_audio_even_when_the_page_is_english(client):
    settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS = True
    s = await start(client, "en")
    assert s["language_mode"] == "auto" and s["language"] == "en"            # starts in the page language
    stt = FakeSTT("ಬೇಲೂರು ದೇವಸ್ಥಾನ ಹತ್ತಿರ ಚರಂಡಿ ಕಟ್ಟಿಕೊಂಡಿದೆ", detected="kn", prob=0.93)
    ai.set_stt_chain([stt])
    r = await upload(client, s["session_token"])
    assert stt.last_language == "auto"                                        # the speech service was asked to identify the language
    assert r["language"] == "kn"                                              # ... and the conversation follows what was spoken


async def test_a_chosen_language_can_be_locked(client):
    settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS = True
    s = await start(client, "en", lock_language=True)
    assert s["language_mode"] == "manual"
    stt = FakeSTT("Drainage is blocked in Belur near the temple", detected="en")
    ai.set_stt_chain([stt])
    await upload(client, s["session_token"])
    assert stt.last_language == "en"


async def test_default_setting_off_keeps_the_old_fixed_language(client):
    s = await start(client, "kn")
    assert s["language_mode"] == "manual"


# ============================================================ finish words
def test_finish_word_rules():
    assert strip_finish_words("The drain is blocked near the temple. Finish.") == ("The drain is blocked near the temple", True)
    assert strip_finish_words("The drain is blocked near the temple finish") == ("The drain is blocked near the temple", True)
    assert strip_finish_words("Road is broken, done") == ("Road is broken", True)
    assert strip_finish_words("पानी नहीं आ रहा है। खत्म") == ("पानी नहीं आ रहा है", True)
    assert strip_finish_words("ರಸ್ತೆ ಹಾಳಾಗಿದೆ. ಮುಗಿಯಿತು") == ("ರಸ್ತೆ ಹಾಳಾಗಿದೆ", True)
    assert strip_finish_words("finish") == ("", True)
    # words that belong to a real sentence are never cut
    assert strip_finish_words("The work is not finished.")[1] is False
    assert strip_finish_words("Please finish the road work")[1] is False
    assert strip_finish_words("ರಸ್ತೆ ಕೆಲಸ ಮುಗಿಯಿತು")[1] is False
    settings.FINISH_WORDS_EXTRA = "samapti"
    assert strip_finish_words("Light not working samapti") == ("Light not working", True)


async def test_finish_word_is_not_part_of_the_complaint_and_audio_is_untouched(client):
    s = await start(client)
    ai.set_stt_chain([FakeSTT("Drainage is blocked in Belur near the temple. Finish.")])
    r = await upload(client, s["session_token"])
    assert r["collected_data"].get("finish_requested") is True
    assert "finish" not in (r["collected_data"].get("cleaned_description") or "").lower()
    assert "Finish" in r["transcript"]                                        # the raw transcript and the audio file stay as recorded
    async with AsyncSessionLocal() as db:
        rec = (await db.execute(select(AudioRecording))).scalars().first()
        assert rec.size_bytes == len(WEBM) and "Finish" in rec.transcript_original


async def test_a_clip_with_only_the_finish_word_adds_nothing(client):
    s = await start(client)
    ai.set_stt_chain([FakeSTT("finish")])
    r = await upload(client, s["session_token"])
    assert not r["collected_data"].get("cleaned_description") and r["current_state"] != "CONFIRMATION"
    assert r["system_response"]                                               # the assistant asks again


async def test_capture_config_and_finish_check(client):
    cfg = (await client.get(f"{API}/capture-config")).json()
    assert cfg["silence_stop_seconds"] == 5.0 and set(cfg["finish_words"]) == {"kn", "hi", "en"} and "finish" in cfg["finish_words"]["en"]
    s = await start(client)
    tok = s["session_token"]
    files = lambda: {"file": ("t.webm", WEBM, "audio/webm")}
    ai.set_stt_chain([FakeSTT("the drain is blocked, finish")])
    assert (await client.post(f"{API}/finish-check", data={"session_token": tok}, files=files())).json() == {"finish": True, "checked": True}
    ai.set_stt_chain([FakeSTT("the work is not finished")])
    assert (await client.post(f"{API}/finish-check", data={"session_token": tok}, files=files())).json()["finish"] is False
    ai.set_stt_chain([FakeSTT(ok=False, error="down")])
    assert (await client.post(f"{API}/finish-check", data={"session_token": tok}, files=files())).json()["finish"] is False   # never stops a recording by mistake
    assert (await client.post(f"{API}/finish-check", data={"session_token": tok}, files={"file": ("t", b"junk bytes", "audio/webm")})).status_code == 415
    settings.FINISH_CHECK_MAX_BYTES = 10
    assert (await client.post(f"{API}/finish-check", data={"session_token": tok}, files=files())).status_code == 413
    async with AsyncSessionLocal() as db:   # nothing was stored
        assert (await db.execute(select(AudioRecording))).scalars().all() == []


# ============================================================ cancel
def test_cancel_intent_rules():
    for t in ("cancel", "Cancel it", "never mind", "I don't want to register", "ರದ್ದು ಮಾಡಿ", "रद्द करो", "शिकायत नहीं", "ದೂರು ಬೇಡ"):
        assert is_cancel_intent(t), t
    for t in ("no", "ಇಲ್ಲ", "ಬೇಡ", "nahi", "The officer told me to cancel the tender for the road repair near the school in our village today"):
        assert not is_cancel_intent(t), t


async def test_spoken_cancel_discards_recording_text_and_answers(client):
    s = await start(client)
    tok = s["session_token"]
    ai.set_stt_chain([FakeSTT("Drainage is blocked in Belur near the temple")])
    await upload(client, tok)
    async with AsyncSessionLocal() as db:
        rec = (await db.execute(select(AudioRecording))).scalars().first()
        path = os.path.join(settings.PRIVATE_AUDIO_DIR, rec.storage_key)
        assert os.path.exists(path)
    r = await say(client, tok, "cancel")
    assert r["current_state"] == "CANCELLED" and not r["collected_data"].get("cleaned_description") and r["audio_id"] is None
    assert "deleted" in r["system_response"].lower()
    async with AsyncSessionLocal() as db:
        rec = (await db.execute(select(AudioRecording))).scalars().first()
        assert rec.deleted_at is not None and rec.transcript_original is None and not os.path.exists(path)
        assert len((await db.execute(select(ConversationMessage))).scalars().all()) == 1        # only the cancel notice is left
    assert [t["role"] for t in r["turns"]] == ["assistant"]


async def test_first_no_is_a_correction_not_a_cancel(client):
    s = await start(client)
    tok = s["session_token"]
    r = await say(client, tok, "Drainage is blocked in Belur near the temple")
    r = await complete_contact(client, tok, r)
    assert r["current_state"] == "CONFIRMATION"
    r = await say(client, tok, "no")
    assert r["current_state"] != "CANCELLED" and r["collected_data"].get("cleaned_description")


async def test_cancel_button_discards_but_a_registered_complaint_keeps_its_audio(client):
    s = await start(client)
    ai.set_stt_chain([FakeSTT("Drainage is blocked in Belur near the temple")])
    await upload(client, s["session_token"])
    assert (await client.post(f"{API}/cancel", json={"session_token": s["session_token"]})).json()["current_state"] == "CANCELLED"
    async with AsyncSessionLocal() as db:
        assert (await db.execute(select(AudioRecording))).scalars().first().deleted_at is not None
    # registered complaint: cancel does not delete its linked recording
    s2 = await start(client)
    ai.set_stt_chain([FakeSTT("Streetlight is not working in Belur near the temple")])
    r = await upload(client, s2["session_token"])
    r = await complete_contact(client, s2["session_token"], r, phone="9000044444")
    r = await say(client, s2["session_token"], "yes")
    assert r["current_state"] == "SUCCESS"
    await client.post(f"{API}/cancel", json={"session_token": s2["session_token"]})
    async with AsyncSessionLocal() as db:
        linked = (await db.execute(select(AudioRecording).where(AudioRecording.complaint_id.isnot(None)))).scalars().all()
        assert linked and all(a.deleted_at is None for a in linked)


# ============================================================ camera
async def photo(client, tok, data=JPG, consent="true", name="p.jpg"):
    return await client.post(f"{API}/photo", data={"session_token": tok, "consent": consent}, files={"file": (name, data, "image/jpeg")})


async def test_camera_consent_type_limit_and_delete(client):
    tok = (await start(client))["session_token"]
    assert (await photo(client, tok, consent="false")).status_code == 400
    assert (await photo(client, tok, data=b"not an image")).status_code == 415
    ids = []
    for i in range(3):
        r = await photo(client, tok)
        assert r.status_code == 200 and r.json()["count"] == i + 1
        ids.append(r.json()["id"])
    assert (await photo(client, tok)).status_code == 409                       # at most 3
    assert (await client.delete(f"{API}/photo/{ids[0]}", params={"session_token": tok})).json()["count"] == 2
    assert (await client.delete(f"{API}/photo/nope", params={"session_token": tok})).status_code == 404
    assert (await photo(client, "unknown-token")).status_code == 404


async def test_photos_join_the_complaint_and_cancel_deletes_them(client):
    tok = (await start(client))["session_token"]
    for _ in range(2):
        assert (await photo(client, tok)).status_code == 200
    r = await say(client, tok, "Drainage is blocked in Belur near the temple")
    assert r["photo_count"] == 2
    r = await complete_contact(client, tok, r, phone="9000055555")
    r = await say(client, tok, "yes")
    assert r["current_state"] == "SUCCESS" and r["complaint_id"]
    admin = await login(client, "admin")
    c = (await client.get(f"/api/v1/complaints/{r['complaint_id']}", headers=admin)).json()
    pics = [a for a in c["attachments"] if a["attachment_type"] == "CITIZEN_PHOTO"]
    assert len(pics) == 2
    # cancelling a different conversation removes its files at once
    tok2 = (await start(client))["session_token"]
    assert (await photo(client, tok2)).status_code == 200
    from app.api.v1.endpoints.attachments import _evidence_dir
    before = set(os.listdir(_evidence_dir()))
    await client.post(f"{API}/cancel", json={"session_token": tok2})
    assert len(before - set(os.listdir(_evidence_dir()))) == 1
    assert (await photo(client, tok)).status_code == 409                       # a finished conversation takes no more photos


# ============================================================ admin voice
async def test_admin_voice_list_preview_choose_and_use(client, monkeypatch):
    from app.api.v1.endpoints import admin, conversation
    calls = []

    async def fake_tts(text, language, voice=None, strict=False):
        calls.append((language, voice))
        return {"audio_base64": "UklGRg==", "mime_type": "audio/wav", "provider": "sarvam"}
    monkeypatch.setattr(admin, "synthesize_speech", fake_tts)
    monkeypatch.setattr(conversation, "synthesize_speech", fake_tts)
    admin._PREVIEW_CACHE.clear()
    h = await login(client, "admin")
    v = (await client.get("/api/v1/admin/voices", headers=h)).json()
    assert v["current"] == settings.SARVAM_TTS_SPEAKER and len(v["voices"]) >= 5 and {"id", "label", "gender"} <= set(v["voices"][0])
    assert (await client.get("/api/v1/admin/voices/preview?voice=ritu&lang=kn", headers=h)).status_code == 200
    assert (await client.get("/api/v1/admin/voices/preview?voice=ritu&lang=kn", headers=h)).json()["audio_base64"]
    assert calls == [("kn", "ritu")]                                           # the second preview came from the cache
    assert (await client.get("/api/v1/admin/voices/preview?voice=hacker&lang=kn", headers=h)).status_code == 422
    assert (await client.get("/api/v1/admin/voices/preview?voice=ritu&lang=fr", headers=h)).status_code == 422
    assert (await client.put("/api/v1/admin/voice", headers=h, json={"voice": "hacker"})).status_code == 422
    assert (await client.put("/api/v1/admin/voice", headers=h, json={"voice": "ritu"})).json()["current"] == "ritu"
    assert (await client.get("/api/v1/admin/voices", headers=h)).json()["current"] == "ritu"
    tok = (await start(client))["session_token"]
    await client.post(f"{API}/tts", json={"session_token": tok, "text": "Namaste", "language": "hi"})
    assert calls[-1] == ("hi", "ritu")                                         # citizens now hear the chosen voice
    for role in ("supervisor",):
        assert (await client.put("/api/v1/admin/voice", headers=await login(client, role), json={"voice": "aditya"})).status_code == 403
    assert (await client.put("/api/v1/admin/voice", json={"voice": "aditya"})).status_code == 401


async def test_preview_failure_shows_the_real_reason(client):
    h = await login(client, "admin")
    r = await client.get("/api/v1/admin/voices/preview?voice=ritu&lang=en", headers=h)      # test environment: TTS is not sarvam
    assert r.status_code == 503 and "not sarvam" in r.json()["detail"]


# ============================================================ IVR
async def test_ivr_helpline_greets_in_three_languages_and_records_like_the_web(client):
    ai.set_stt_chain([FakeSTT("पानी की पाइप टूटी है बेलूर मंदिर के पास", detected="hi", prob=0.95)])
    r = (await client.post("/api/v1/telephony/inbound", json={"call_sid": "CA777", "caller_number": "9000066666", "called_number": "1800"})).json()
    segs = r["speech_segments"]
    assert [x["language"] for x in segs] == ["kn", "hi", "en"]
    assert "ಸಹಾಯವಾಣಿ" in segs[0]["text"] and "हेल्पलाइन" in segs[1]["text"] and "helpline" in segs[2]["text"].lower()
    assert all("5" not in x["text"] for x in segs) and "five seconds" in segs[2]["text"]
    xml = r["twiml_xml"]
    assert xml.count("<Say") == 3 and 'language="kn-IN"' in xml and 'language="hi-IN"' in xml and 'language="en-IN"' in xml
    assert '<Record' in xml and 'timeout="5"' in xml                           # five seconds of quiet ends the recording
    up = await client.post("/api/v1/telephony/recording-upload", data={"call_sid": "CA777", "duration_seconds": "7"}, files={"file": ("c.webm", WEBM, "audio/webm")})
    assert up.status_code == 200, up.text
    turn = up.json()["turn_result"]
    assert turn["language"] == "hi" and turn["language_mode"] == "auto"       # the caller's language was identified from their voice
    assert 'language="hi-IN"' in up.json()["twiml_xml"]


async def test_ivr_simulator_dial_is_also_three_languages(client):
    r = (await client.post("/api/v1/telephony/simulate-call", json={"call_sid": "SIM1", "caller_phone": "9000077777", "action": "DIAL"})).json()
    assert [x["language"] for x in r["speech_segments"]] == ["kn", "hi", "en"] and r["twiml_xml"].count("<Say") == 3


# ============================================================ conversation turns (CR#2)
async def test_turns_are_ordered_per_language_and_skip_silent_recordings(client):
    settings.DETECT_LANGUAGE_FOR_ALL_SESSIONS = True
    s = await start(client, "en")
    t = s["turns"]
    assert [x["role"] for x in t] == ["assistant"] * 3 and [x["language"] for x in t] == ["en", "kn", "hi"] and [x["seq"] for x in t] == [1, 2, 3]
    assert all(x["created_at"].endswith("Z") for x in t)
    ai.set_stt_chain([FakeSTT(ok=False, error="EMPTY", text="")])
    r = await upload(client, s["session_token"], speech="false")
    assert all(x["role"] == "assistant" for x in r["turns"])                    # a silent recording adds no citizen turn
    assert r["turns"][-1]["text"] == r["system_response"] or r["turns"][-1]["role"] == "assistant"
    r = await say(client, s["session_token"], "Drainage is blocked in Belur near the temple")
    roles = [x["role"] for x in r["turns"]]
    assert "citizen" in roles and roles.index("citizen") > 2 and r["turns"][-1]["role"] == "assistant"
    assert [x["seq"] for x in r["turns"]] == list(range(1, len(r["turns"]) + 1))
    assert not any(x["text"] in ("[voice recording]", "(empty)") for x in r["turns"])


async def test_turns_are_capped_at_the_latest_50(client):
    tok = (await start(client))["session_token"]
    for i in range(30):
        r = await say(client, tok, f"hello number {i}")
    assert len(r["turns"]) == 50
    seqs = [t["seq"] for t in r["turns"]]
    assert seqs == list(range(seqs[0], seqs[0] + 50)) and seqs[0] > 1                 # seq is stable: it keeps counting, it is not renumbered from 1
    again = await say(client, tok, "one more")
    assert again["turns"][-1]["seq"] == seqs[-1] + 2 and again["turns"][0]["seq"] > seqs[0]   # the same turn keeps the same seq


async def test_typed_cancel_after_a_typed_complaint_leaves_only_the_cancel_notice(client):
    tok = (await start(client))["session_token"]
    await say(client, tok, "Drainage is blocked in Belur near the temple")
    r = await say(client, tok, "never mind")
    assert r["current_state"] == "CANCELLED" and r["photo_count"] == 0
    assert [t["role"] for t in r["turns"]] == ["assistant"]                       # the citizen's own cancel sentence is deleted too
    async with AsyncSessionLocal() as db:
        assert len((await db.execute(select(ConversationMessage))).scalars().all()) == 1
