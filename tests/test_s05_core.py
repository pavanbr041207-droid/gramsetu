"""S-05: every clip linked (first = primary), edit ONE answer by voice, junk/silence never registered, pause + resume."""
import json
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select, update, func
from conftest import FakeSTT, FakeLLM, WEBM, login
from helpers import say, complete_contact
from app.providers import ai
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.entities import AudioRecording, Complaint, ConversationSession
from app.services.edit_fields import detect_field

API = "/api/v1"
SAY = "The drain near the government school in Belur is blocked and there is a bad smell"


class SeqSTT(ai.STTProvider):
    """Returns the given texts one per recording; '' means nothing heard."""
    name = "seq"

    def __init__(self, texts):
        self.texts, self.calls = list(texts), 0

    async def transcribe(self, audio, mime_type, language, hints=None):
        self.calls += 1
        text = self.texts.pop(0) if self.texts else ""
        return ai.STTResult(ok=bool(text), text=text, language="en", confidence=0.9, language_probability=0.9, provider="seq", error=None if text else "EMPTY")


def llm(**kw):
    base = {"language": "en", "intent": "register_complaint", "category": "DRAINAGE_SEWAGE", "original_transcript": SAY,
            "cleaned_description": "Drain near the Government School is blocked.", "description_en": "Drain near the school is blocked.",
            "village": "Belur", "landmark": "government school", "urgency": "normal", "missing_fields": [], "needs_clarification": False,
            "multiple_issues": [], "confidence": 0.93}
    base.update(kw)
    fake = FakeLLM(base)
    ai.set_llm(fake)
    return fake


async def new(client, lang="en", village_code=None):
    return (await client.post(f"{API}/conversation/session", json={"language": lang, "village_code": village_code})).json()


async def up(client, tok, n, speech="true", dur="4"):
    data = {"session_token": tok, "consent": "true", "duration_seconds": dur}
    if speech is not None:
        data["speech_detected"] = speech
    r = await client.post(f"{API}/conversation/audio", data=data, files={"file": (f"c{n}.webm", WEBM + bytes([n]), "audio/webm")})
    assert r.status_code == 200, r.text
    return r.json()


async def rows(**where):
    async with AsyncSessionLocal() as db:
        q = select(AudioRecording).order_by(AudioRecording.sequence)
        return (await db.execute(q)).scalars().all()


# ================================================================== every recording belongs to the complaint
async def test_every_clip_is_linked_and_the_first_complaint_clip_is_primary(client):
    llm(landmark=None)
    stt = SeqSTT([SAY, "near the Hanuman temple", "my name is Ravi", "nine zero zero zero zero one one one one one", "yes", "yes"])
    ai.set_stt_chain([stt])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    for n in range(1, 7):
        r = await up(client, tok, n)
    assert r["current_state"] == "SUCCESS" and r["ticket_id"]
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    clips = c["audio_clips"]
    assert [x["sequence"] for x in clips] == [1, 2, 3, 4, 5, 6]                                 # all six, in order
    assert c["audio"]["id"] == clips[0]["id"] and [x["is_primary"] for x in clips] == [True] + [False] * 5
    assert clips[0]["transcript_original"] == SAY                                                # the real complaint, not "yes"
    for x in clips:                                                                              # every clip playable by authorised staff only
        assert (await client.get(f"{API}/audio/{x['id']}/stream", headers=admin)).status_code == 200
        assert (await client.get(f"{API}/audio/{x['id']}/stream")).status_code == 401
    async with AsyncSessionLocal() as db:
        recs = (await db.execute(select(AudioRecording))).scalars().all()
        assert all(r.complaint_id == c["id"] for r in recs)
        assert all(r.retention_until.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc) + timedelta(days=365) for r in recs)   # long policy for all
        assert c["id"] and (await db.execute(select(Complaint).where(Complaint.id == c["id"]))).scalars().first().audio_id == clips[0]["id"]


async def test_assigned_employee_sees_all_clips_and_other_employees_do_not(client):
    llm()
    ai.set_stt_chain([SeqSTT([SAY, "my name is Ravi", "nine zero zero zero zero one one one one one", "yes", "yes"])])
    s = await new(client, "en", "BEL")
    for n in range(1, 6):
        r = await up(client, s["session_token"], n)
    admin = await login(client, "admin")
    cid = r["complaint_id"]
    async with AsyncSessionLocal() as db:
        from app.models.entities import Employee, User
        c = (await db.execute(select(Complaint).where(Complaint.id == cid))).scalars().first()
        owner = (await db.execute(select(User).join(Employee, Employee.user_id == User.id).where(Employee.id == c.assigned_employee_id))).scalars().first().username
    emp = await login(client, owner)
    view = (await client.get(f"{API}/complaints/{cid}", headers=emp)).json()
    assert len(view["audio_clips"]) >= 4 and view["audio"]["is_primary"] is True
    other = await login(client, "emp_roads1" if owner != "emp_roads1" else "emp_water1")
    assert (await client.get(f"{API}/audio/{view['audio_clips'][-1]['id']}/stream", headers=other)).status_code == 403


async def test_silent_clips_stay_unlinked_drafts(client):
    llm()
    stt = SeqSTT([SAY, "my name is Ravi", "nine zero zero zero zero one one one one one", "yes", "yes"])
    ai.set_stt_chain([stt])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    r = await up(client, tok, 1)
    r = await up(client, tok, 2, speech="false", dur="3")                                         # accidental clip: no speech
    for n in range(3, 7):
        r = await up(client, tok, n)
    assert r["current_state"] == "SUCCESS" and stt.calls == 5                                    # the silent clip never reached the engine
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert 2 not in [x["sequence"] for x in c["audio_clips"]] and c["audio"]["sequence"] == 1
    async with AsyncSessionLocal() as db:
        silent = (await db.execute(select(AudioRecording).where(AudioRecording.sequence == 2))).scalars().first()
        assert silent.complaint_id is None and silent.transcription_status == "EMPTY"            # kept as a draft, purged by retention


async def test_primary_skips_a_leading_silent_clip(client):
    llm()
    ai.set_stt_chain([SeqSTT([SAY])])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    await up(client, tok, 1, speech="false", dur="3")
    r = await up(client, tok, 2)                                                                  # first real speech
    await say(client, tok, "my name is Ravi")
    r = await say(client, tok, "nine zero zero zero zero one one one one one")
    r = await say(client, tok, "yes")
    r = await say(client, tok, "yes")
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert c["audio"]["sequence"] == 2 and c["audio"]["transcript_original"] == SAY


# ================================================================== silence, accidents and service faults
async def test_browser_reports_no_speech_so_no_transcription_is_attempted(client):
    stt = SeqSTT([SAY])
    ai.set_stt_chain([stt])
    s = await new(client, "en", "BEL")
    r = await up(client, s["session_token"], 1, speech="false")
    assert stt.calls == 0 and r["transcription_status"] == "EMPTY" and r["current_state"] == "TRANSCRIPTION_FAILED"


async def test_very_short_accidental_recording_is_not_transcribed(client):
    stt = SeqSTT([SAY])
    ai.set_stt_chain([stt])
    s = await new(client, "en", "BEL")
    r = await up(client, s["session_token"], 1, speech=None, dur="0.4")
    assert stt.calls == 0 and r["transcription_status"] == "EMPTY"


async def test_service_failure_without_speech_is_silence_not_a_complaint(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="HTTP 500")])
    s = await new(client, "en", "BEL")
    r = await up(client, s["session_token"], 1, speech="false", dur="3")
    assert r["current_state"] == "TRANSCRIPTION_FAILED" and r["ticket_id"] is None
    async with AsyncSessionLocal() as db:
        assert (await db.execute(select(func.count()).select_from(Complaint).where(Complaint.status == "PENDING_VERIFICATION"))).scalar() == 0


async def test_three_silent_attempts_pause_and_the_conversation_can_resume(client):
    llm()
    ai.set_stt_chain([SeqSTT([])])
    s = await new(client, "hi", "BEL")
    tok = s["session_token"]
    for n in (1, 2):
        r = await up(client, tok, n, speech="false")
        assert r["current_state"] == "TRANSCRIPTION_FAILED"
    r = await up(client, tok, 3, speech="false")
    assert r["current_state"] == "LISTENING" and "माइक" in r["system_response"] and r["complaint_id"] is None
    ai.set_stt_chain([SeqSTT([SAY])])
    r = await up(client, tok, 4)
    assert r["collected_data"]["cleaned_description"]                                            # resumed in the same conversation


# ================================================================== junk is retried, never registered
@pytest.mark.parametrize("junk", ["uh um", "asdf qwer zxcv", "hello", "1234 5678", "ok ok ok ok ok ok"])
async def test_meaningless_input_is_not_accepted_as_a_complaint(client, junk):
    llm()
    s = await new(client, "en", "BEL")
    r = await say(client, s["session_token"], junk)
    assert not r["collected_data"].get("cleaned_description") and r["current_state"] == "LISTENING"
    assert "problem" in r["system_response"].lower() and r["collected_data"]["junk_attempts"] == 1


async def test_typed_junk_four_times_pauses_without_filing_and_recovers(client):
    llm()
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    seen = []
    for _ in range(3):
        seen.append((await say(client, tok, "asdf qwer zxcv"))["system_response"])
    assert seen[0] != seen[1]                                                                    # varied prompts, not the same line
    r = await say(client, tok, "asdf qwer zxcv")
    assert "Tap the microphone" in r["system_response"] and r["complaint_id"] is None and r["collected_data"]["junk_attempts"] == 0
    r = await say(client, tok, SAY)
    assert r["collected_data"]["cleaned_description"] and r["collected_data"]["junk_attempts"] == 0


async def test_junk_speech_four_times_goes_to_an_officer_not_to_the_trash(client):
    llm()
    ai.set_stt_chain([SeqSTT(["asdf qwer zxcv"] * 4)])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    for n in range(1, 4):
        r = await up(client, tok, n)
        assert r["complaint_id"] is None
    r = await up(client, tok, 4)                                                                  # real speech that is unusable: an officer listens
    assert r["current_state"] == "SUCCESS" and r["needs_review"] is True
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert c["status"] == "PENDING_VERIFICATION" and len(c["audio_clips"]) == 4 and c["audio"]["sequence"] == 1


@pytest.mark.parametrize("lang,text,category", [("kn", "ನೀರು ಬರುತ್ತಿಲ್ಲ", "WATER_SUPPLY"), ("en", "water not coming", "WATER_SUPPLY"), ("hi", "पानी नहीं आ रहा", "WATER_SUPPLY")])
async def test_short_genuine_speech_is_never_rejected(client, lang, text, category):
    llm(category=category, cleaned_description=text, landmark=None, language=lang)
    s = await new(client, lang, "BEL")
    r = await say(client, s["session_token"], text)
    assert r["collected_data"]["cleaned_description"] == text and r["collected_data"].get("junk_attempts", 0) == 0


async def test_one_clear_problem_word_is_accepted_without_the_ai(client):
    s = await new(client, "en", "BEL")
    r = await say(client, s["session_token"], "garbage")
    assert r["collected_data"].get("junk_attempts", 0) == 0                                      # not judged meaningless


# ================================================================== edit exactly one earlier answer
async def to_readback(client, lang="en", village_code="BEL", **kw):
    kw.setdefault("landmark", None)          # the AI found none, so the landmark question is asked and answered aloud
    llm(**kw)
    s = await new(client, lang, village_code)
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    r = await complete_contact(client, tok, r, name="Asha", phone="9000011111", landmark="near the Hanuman temple")
    assert r["current_state"] == "CONFIRMATION"
    return tok, r


def snapshot(d):
    keys = ("cleaned_description", "village_id", "landmark", "citizen_name", "citizen_phone", "category")
    return {k: d.get(k) for k in keys}


async def complaints_count():
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(func.count()).select_from(Complaint))).scalar()


async def test_edit_only_the_name_keeps_every_other_answer(client):
    tok, r = await to_readback(client, landmark=None)
    before, n0 = snapshot(r["collected_data"]), await complaints_count()
    r = await say(client, tok, "no")
    assert "which" in r["system_response"].lower() and r["current_state"] == "CONFIRMATION"
    r = await say(client, tok, "my name")
    assert r["missing_fields"] == ["name"] and "name" in r["system_response"].lower()              # only this question comes back
    r = await say(client, tok, "my name is Ravi")
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["citizen_name"] == "Ravi"
    after = snapshot(r["collected_data"])
    assert {k: v for k, v in after.items() if k != "citizen_name"} == {k: v for k, v in before.items() if k != "citizen_name"}
    assert "editing" not in r["collected_data"] and await complaints_count() == n0                  # no complaint created by editing
    r = await say(client, tok, "yes")
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert c["citizen_name"] == "Ravi" and c["citizen_phone"] == "9000011111" and await complaints_count() == n0 + 1


async def test_edit_the_mobile_number_asks_it_again_with_digit_read_back(client):
    tok, r = await to_readback(client, "hi")
    before = snapshot(r["collected_data"])
    r = await say(client, tok, "नहीं")
    r = await say(client, tok, "मेरा नंबर")
    assert r["missing_fields"] == ["phone"] and r["collected_data"].get("citizen_phone") is None
    r = await say(client, tok, "नौ आठ सात छह पांच चार तीन दो एक शून्य")
    assert r["missing_fields"] == ["phone_confirm"] and "9 8 7 6 5 4 3 2 1 0" in r["system_response"]
    r = await say(client, tok, "हाँ")
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["citizen_phone"] == "9876543210"
    assert snapshot(r["collected_data"])["citizen_name"] == before["citizen_name"] and r["collected_data"]["landmark"] == before["landmark"]


async def test_edit_the_landmark_in_kannada(client):
    tok, r = await to_readback(client, "kn")
    r = await say(client, tok, "ಇಲ್ಲ")
    assert r["collected_data"]["awaiting_field"] is True
    r = await say(client, tok, "ಗುರುತು")
    assert r["missing_fields"] == ["landmark"]
    r = await say(client, tok, "ಬಸ್ ನಿಲ್ದಾಣದ ಹತ್ತಿರ")
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["landmark"] == "ಬಸ್ ನಿಲ್ದಾಣದ ಹತ್ತಿರ"


async def test_edit_the_village_when_several_exist(client):
    tok, r = await to_readback(client, village_code=None, village="Belur")
    assert r["collected_data"]["village_name"] == "Belur"
    r = await say(client, tok, "no")
    r = await say(client, tok, "village")
    assert r["missing_fields"] == ["village"] and not r["collected_data"].get("village_id")
    r = await say(client, tok, "Rampur")
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["village_name"] == "Rampur"
    assert r["collected_data"]["citizen_name"] == "Asha" and r["collected_data"]["landmark"] == "near the Hanuman temple"


async def test_village_fixed_by_the_page_link_cannot_be_edited(client):
    tok, r = await to_readback(client, village_code="BEL")
    r = await say(client, tok, "no")
    r = await say(client, tok, "village")
    assert "Belur" in r["system_response"] and r["current_state"] == "CONFIRMATION" and r["collected_data"]["village_name"] == "Belur"


async def test_edit_the_problem_replaces_only_the_description(client):
    tok, r = await to_readback(client, village_code=None, village="Belur")
    old_description = r["collected_data"]["cleaned_description"]
    r = await say(client, tok, "no")
    r = await say(client, tok, "the problem")
    assert r["current_state"] == "LISTENING" and "again" in r["system_response"].lower() and not r["collected_data"].get("cleaned_description")
    llm(category="ROADS", cleaned_description="The road near the temple has a large pothole.", village="Rampur", landmark="school")   # AI also 'sees' other places
    r = await say(client, tok, "there is a big pothole on the road near the Rampur school")
    d = r["collected_data"]
    assert r["current_state"] == "CONFIRMATION" and "pothole" in d["cleaned_description"] and d["category"] == "ROADS"
    assert d["village_name"] == "Belur" and d["landmark"] == "near the Hanuman temple" and d["citizen_name"] == "Asha"   # nothing else changed
    assert d["citizen_phone"] == "9000011111" and old_description in d["previous_descriptions"]


async def test_saying_nothing_to_change_returns_to_the_read_back(client):
    tok, r = await to_readback(client)
    r = await say(client, tok, "no")
    r = await say(client, tok, "nothing")
    assert r["current_state"] == "CONFIRMATION" and "nothing changed" in r["system_response"].lower() and "register it" in r["system_response"]
    assert "awaiting_field" not in r["collected_data"]


async def test_unclear_answer_to_which_one_is_asked_once_more_then_taken_as_a_correction(client):
    tok, r = await to_readback(client)
    r = await say(client, tok, "no")
    r = await say(client, tok, "hmm")
    assert "Please say which one" in r["system_response"] and r["collected_data"]["awaiting_field"] is True
    r = await say(client, tok, "umm")
    assert "What should I change" in r["system_response"] and r["collected_data"].get("awaiting_correction") is True


async def test_edit_buttons_endpoint_changes_one_field_and_is_guarded(client):
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    assert (await client.post(f"{API}/conversation/edit-field", json={"session_token": tok, "field": "name"})).status_code == 409   # not at the read-back yet
    llm()
    r = await say(client, tok, SAY)
    r = await complete_contact(client, tok, r)
    assert (await client.post(f"{API}/conversation/edit-field", json={"session_token": tok, "field": "colour"})).status_code == 422
    r = (await client.post(f"{API}/conversation/edit-field", json={"session_token": tok, "field": "name"})).json()
    assert r["missing_fields"] == ["name"]


async def test_many_edits_still_register_exactly_one_complaint(client):
    tok, r = await to_readback(client)
    n0 = await complaints_count()
    for field, answer in (("name", "my name is Ravi"), ("landmark", "bus stand"), ("name", "my name is Sunita")):
        r = await say(client, tok, "no")
        r = await say(client, tok, field)
        r = await say(client, tok, answer)
        assert r["current_state"] == "CONFIRMATION" and await complaints_count() == n0
    r = await say(client, tok, "yes")
    again = (await client.post(f"{API}/conversation/confirm", json={"session_token": tok})).json()
    assert again["ticket_id"] == r["ticket_id"] and await complaints_count() == n0 + 1               # idempotent, never a duplicate


@pytest.mark.parametrize("text,field", [
    ("my name", "name"), ("ನನ್ನ ಹೆಸರು", "name"), ("मेरा नाम", "name"),
    ("mobile number", "phone"), ("मोबाइल नंबर", "phone"), ("ಮೊಬೈಲ್ ಸಂಖ್ಯೆ", "phone"),
    ("the village", "village"), ("गाँव", "village"), ("ಗ್ರಾಮ", "village"),
    ("landmark", "landmark"), ("पहचान", "landmark"), ("ಗುರುತು", "landmark"),
    ("the problem", "description"), ("समस्या", "description"), ("ಸಮಸ್ಯೆ", "description"),
    ("nothing", "none"), ("कुछ नहीं", "none"), ("ಬೇಡ", "none"), ("blah", None)])
def test_field_words_in_three_languages(text, field):
    assert detect_field(text) == field


# ================================================================== paused conversations expire; finished ones never do
async def test_a_paused_conversation_resumes_until_it_expires(client):
    llm()
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    async with AsyncSessionLocal() as db:
        sess = (await db.execute(select(ConversationSession).where(ConversationSession.session_token == tok))).scalars().first()
        sess.updated_at = datetime.now(timezone.utc) - timedelta(minutes=settings.SESSION_IDLE_MINUTES - 2)
        await db.commit()
    assert (await client.post(f"{API}/conversation/message", json={"session_token": tok, "user_speech_text": SAY})).status_code == 200      # still resumable
    async with AsyncSessionLocal() as db:
        sess = (await db.execute(select(ConversationSession).where(ConversationSession.session_token == tok))).scalars().first()
        sess.updated_at = datetime.now(timezone.utc) - timedelta(minutes=settings.SESSION_IDLE_MINUTES + 1)
        await db.commit()
    r = await client.post(f"{API}/conversation/message", json={"session_token": tok, "user_speech_text": "hello again"})
    assert r.status_code == 410 and "expired" in r.json()["detail"].lower()


async def test_finished_conversations_do_not_expire(client):
    tok, r = await to_readback(client)
    r = await say(client, tok, "yes")
    async with AsyncSessionLocal() as db:
        sess = (await db.execute(select(ConversationSession).where(ConversationSession.session_token == tok))).scalars().first()
        sess.updated_at = datetime.now(timezone.utc) - timedelta(days=3)
        await db.commit()
    assert (await client.post(f"{API}/conversation/confirm", json={"session_token": tok})).status_code == 200


async def test_a_silent_clip_mid_conversation_keeps_the_pending_question(client):
    """Regression: silence while the assistant waits for the name must not forget which question was asked."""
    llm()
    ai.set_stt_chain([SeqSTT([SAY, "my name is Ravi"])])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    r = await up(client, tok, 1)
    assert r["missing_fields"] == ["name"]
    r = await up(client, tok, 2, speech="false", dur="3")                                          # nothing heard
    assert r["current_state"] == "ASKING_CLARIFICATION" and r["missing_fields"] == ["name"]       # still waiting for the name
    assert "speak again" in r["system_response"].lower() and "name" in r["system_response"].lower()   # the same question again
    r = await up(client, tok, 3)
    assert r["missing_fields"] == ["phone"] and r["collected_data"]["citizen_name"] == "Ravi"


# ================================================================== S-05.1 fixes found in the owner's manual test
async def test_corrected_problem_clip_is_kept_labelled_and_visible_to_officers(client):
    """Owner scenario: problem, answers, read-back, 'no', 'the problem', corrected problem, 'yes'. Every clip must reach the officer."""
    llm(landmark=None, cleaned_description="Bathroom is not available.", category="PUBLIC_HEALTH_SANITATION")
    ai.set_stt_chain([SeqSTT(["bathroom is not available", "no landmark", "my name is Ravi", "nine zero zero zero zero one one one one one", "yes",
                              "no", "the problem", "yeah bathrooms are not available my brother is in full urgent", "yes"])])
    s = await new(client, "en", "BEL")
    tok = s["session_token"]
    for n in range(1, 10):
        if n == 8:
            llm(landmark=None, cleaned_description="Bathrooms are not available and the matter is urgent.", category="PUBLIC_HEALTH_SANITATION")
        r = await up(client, tok, n)
    assert r["current_state"] == "SUCCESS"
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    purposes = [x["purpose"] for x in c["audio_clips"]]
    assert purposes == ["problem", "landmark", "name", "phone", "phone_confirm", "confirmation", "edit_choice", "problem_corrected", "confirmation"]
    corrected = next(x for x in c["audio_clips"] if x["purpose"] == "problem_corrected")
    assert "my brother" in corrected["transcript_original"] and corrected["sequence"] == 8
    assert c["audio"]["purpose"] == "problem" and "Bathrooms are not available" in c["clean_description"]   # final text is the corrected one
    assert (await client.get(f"{API}/audio/{corrected['id']}/stream", headers=admin)).status_code == 200


@pytest.mark.parametrize("words", ["like and", "okay then", "yes sir", "what about"])
async def test_a_few_words_that_name_no_problem_are_not_a_complaint(client, words):
    llm(category=None, cleaned_description=words, confidence=0.7)          # the AI cannot find a problem in it
    s = await new(client, "en", "BEL")
    r = await say(client, s["session_token"], words)
    assert not r["collected_data"].get("cleaned_description") and r["current_state"] == "LISTENING"
    assert "problem" in r["system_response"].lower() and r["complaint_id"] is None


async def test_the_same_few_words_with_a_clear_problem_are_accepted(client):
    llm(category="WATER_SUPPLY", cleaned_description="Water is not coming.", landmark=None)
    s = await new(client, "en", "BEL")
    r = await say(client, s["session_token"], "water not coming")
    assert r["collected_data"]["cleaned_description"] == "Water is not coming."
