"""S-03: fully voice-driven flow. AI picks department/location, spoken name+mobile, cleaned statement, officer audio."""
import json
from sqlalchemy import select, update
from conftest import FakeSTT, FakeLLM, WEBM, login
from helpers import say, complete_contact, confirm_by_voice, register
from app.core.database import AsyncSessionLocal
from app.models.entities import Village, Complaint, AudioRecording, Notification
from app.providers import ai
from app.services.numbers import extract_digits, parse_mobile, spoken_digits, clean_name, is_skip
from app.services.profanity import filter_text

API = "/api/v1"
SAY = "Drainage water is overflowing onto the road near the government school in Belur and there is a bad smell"


def llm(**kw):
    base = {"language": "en", "intent": "register_complaint", "category": "DRAINAGE_SEWAGE", "original_transcript": SAY,
            "cleaned_description": "Drainage water is overflowing onto the road near the Government School.",
            "description_en": "Drainage water is overflowing near the Government School.", "village": "Belur", "landmark": "government school",
            "urgency": "normal", "missing_fields": [], "needs_clarification": False, "multiple_issues": [], "confidence": 0.93}
    base.update(kw)
    fake = FakeLLM(base)
    ai.set_llm(fake)
    return fake


async def session(client, lang="en", village_code=None):
    return (await client.post(f"{API}/conversation/session", json={"language": lang, "village_code": village_code})).json()


async def upload(client, tok, name="r.webm", data=WEBM):
    return (await client.post(f"{API}/conversation/audio", data={"session_token": tok, "consent": "true", "duration_seconds": "4"},
                              files={"file": (name, data, "audio/webm")})).json()


# ------------------------------------------------------------------ number words / names (unit)
def test_spoken_numbers_in_three_languages_and_scripts():
    want = "9876543210"
    assert parse_mobile("nine eight seven six five four three two one zero") == want
    assert parse_mobile("98765 43210") == want and parse_mobile("+91 98765 43210") == want
    assert parse_mobile("नौ आठ सात छह पांच चार तीन दो एक शून्य") == want
    assert parse_mobile("ಒಂಬತ್ತು ಎಂಟು ಏಳು ಆರು ಐದು ನಾಲ್ಕು ಮೂರು ಎರಡು ಒಂದು ಸೊನ್ನೆ") == want
    assert parse_mobile("९८७६५४३२१०") == want and parse_mobile("೯೮೭೬೫೪೩೨೧೦") == want
    assert parse_mobile("double nine eight seven six five four three two one") == "9987654321"
    assert parse_mobile("12345") is None and parse_mobile("5876543210") is None       # too short / not a mobile
    assert spoken_digits("9876543210") == "9 8 7 6 5 4 3 2 1 0" and extract_digits("hello") == ""


def test_names_and_skip_answers():
    assert clean_name("my name is ravi kumar") == "Ravi Kumar" and clean_name("ನನ್ನ ಹೆಸರು ರವಿ") == "ರವಿ"
    assert clean_name("मेरा नाम सुनीता है") == "सुनीता" and clean_name("9876543210") is None
    assert is_skip("no", "en") and is_skip("ಇಲ್ಲ", "kn") and is_skip("कोई नहीं", "hi") and not is_skip("near the temple", "en")


# ------------------------------------------------------------------ abusive language
def test_filter_removes_blocked_words_only_as_whole_words():
    out, n = filter_text("The idiot officer will not fix the drain, damn road, stupid!", ["idiot", "stupid"])
    assert n == 2 and "idiot" not in out and "stupid" not in out and "drain" in out
    assert filter_text("identity card problem", ["idiot"]) == ("identity card problem", 0)
    assert filter_text("ಈ ಹರಾಮಿ ಅಧಿಕಾರಿ", ["ಹರಾಮಿ"])[1] == 1


async def test_abusive_words_removed_from_readback_and_description_but_not_from_evidence(client):
    ai.set_stt_chain([FakeSTT("The idiot officers never clean the drain near the government school in Belur")])
    llm(cleaned_description="The idiot officers never clean the drain near the Government School.", description_en="Stupid officers never clean the drain.")
    s = await session(client)
    tok = s["session_token"]
    r = await upload(client, tok)
    r = await complete_contact(client, tok, r)
    assert "idiot" not in r["system_response"].lower() and "drain" in r["system_response"]            # never spoken back
    r = await say(client, tok, "yes")
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert "idiot" not in c["clean_description"].lower() and "stupid" not in (c["summary_translation_en"] or "").lower()
    assert "idiot" in c["original_transcript"] and "idiot" in c["audio"]["transcript_original"]     # evidence untouched


async def test_blocked_word_list_is_admin_editable(client):
    admin, emp = await login(client, "admin"), await login(client, "emp_water1")
    words = (await client.get(f"{API}/admin/blocked-words", headers=admin)).json()
    assert {"idiot", "chutiya", "ಹರಾಮಿ"} <= {w["word"] for w in words}                                 # starter list in 3 languages
    assert (await client.post(f"{API}/admin/blocked-words", headers=admin, json={"word": "nonsenseword", "language": "en"})).status_code == 200
    assert (await client.post(f"{API}/admin/blocked-words", headers=admin, json={"word": "NonsenseWord", "language": "en"})).status_code == 409
    assert (await client.post(f"{API}/admin/blocked-words", headers=emp, json={"word": "x1", "language": "en"})).status_code == 403
    wid = next(w["id"] for w in (await client.get(f"{API}/admin/blocked-words", headers=admin)).json() if w["word"] == "nonsenseword")
    assert (await client.delete(f"{API}/admin/blocked-words/{wid}", headers=admin)).status_code == 204
    assert (await client.get(f"{API}/admin/blocked-words")).status_code == 401
    # the new word takes effect on the next complaint
    await client.post(f"{API}/admin/blocked-words", headers=admin, json={"word": "zorgblat", "language": "en"})
    llm(cleaned_description="The zorgblat drain near the Government School is blocked.")
    s = await session(client)
    r = await say(client, s["session_token"], SAY)
    assert "zorgblat" not in r["collected_data"]["cleaned_description"]


# ------------------------------------------------------------------ the AI decides department / location
async def test_ai_gets_department_responsibilities_and_assignment_is_automatic(client):
    fake = llm()
    s = await session(client)
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    sent = json.loads(fake.last_user)
    drainage = next(c for c in sent["categories"] if c["code"] == "DRAINAGE_SEWAGE")
    assert "Sanitation" in drainage["handled_by"] and "sewage" in drainage["department_responsibilities"].lower()
    assert "Never ask the citizen to pick" in fake.last_system and "abusive" in fake.last_system
    r = await complete_contact(client, tok, r)
    assert "Sanitation" in r["system_response"]                                                         # announced, not asked
    r = await say(client, tok, "yes")
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert "Sanitation" in c["department_name"] and c["employee_name"] and c["status"] == "ASSIGNED"  # auto-assigned


async def test_department_name_is_spoken_in_the_citizens_language(client):
    llm(language="kn", cleaned_description="ಶಾಲೆಯ ಹತ್ತಿರ ಚರಂಡಿ ಉಕ್ಕಿ ಹರಿಯುತ್ತಿದೆ", village="ಬೇಲೂರು", landmark="ಶಾಲೆ")
    s = await session(client, "kn")
    r = await say(client, s["session_token"], "ಬೇಲೂರಿನಲ್ಲಿ ಶಾಲೆಯ ಹತ್ತಿರ ಚರಂಡಿ ಉಕ್ಕಿ ಹರಿಯುತ್ತಿದೆ")
    r = await complete_contact(client, s["session_token"], r, name="ರವಿ")
    assert "ನೈರ್ಮಲ್ಯ" in r["system_response"] and "ಇಲಾಖೆಗೆ" in r["system_response"]
    hi = await session(client, "hi")
    llm(language="hi", cleaned_description="स्कूल के पास नाली बंद है", village="बेलूर", landmark="स्कूल")
    r = await say(client, hi["session_token"], "बेलूर में स्कूल के पास नाली बंद है")
    r = await complete_contact(client, hi["session_token"], r, name="Ravi")
    assert "स्वच्छता" in r["system_response"] and "विभाग" in r["system_response"]


async def test_department_responsibilities_are_admin_configurable(client):
    admin = await login(client, "admin")
    deps = (await client.get(f"{API}/admin/departments", headers=admin)).json()
    water = next(d for d in deps if d["code"] == "WATER")
    assert (await client.patch(f"{API}/admin/departments/{water['id']}", headers=admin, json={"responsibilities": "Hand pumps and borewell repair only", "name_kn": "ಜಲ ವಿಭಾಗ"})).status_code == 200
    fake = llm(category="WATER_SUPPLY")
    s = await session(client)
    await say(client, s["session_token"], "water problem in Belur")
    cat = next(c for c in json.loads(fake.last_user)["categories"] if c["code"] == "WATER_SUPPLY")
    assert cat["department_responsibilities"] == "Hand pumps and borewell repair only"


async def test_undecidable_department_is_not_guessed_and_citizen_is_not_asked(client):
    llm(category=None, confidence=0.4)
    s = await session(client)
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    assert r["collected_data"]["category"] == "OTHER" and r["missing_fields"] != ["category"]
    r = await confirm_by_voice(client, tok, r)
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert c["needs_review"] is True and c["category"] == "OTHER"                                       # officer verifies


async def test_single_configured_village_is_never_asked(client):
    async with AsyncSessionLocal() as db:
        await db.execute(update(Village).where(Village.code != "BEL").values(is_active=False))
        await db.commit()
    llm(village=None, landmark=None)
    s = await session(client)
    assert s["collected_data"]["village_name"] == "Belur"
    r = await say(client, s["session_token"], "The drain near the school is blocked")
    assert r["missing_fields"] != ["village"] and r["collected_data"]["village_name"] == "Belur"


async def test_several_villages_village_is_taken_from_speech_or_asked_aloud(client):
    llm(village=None, landmark="school")
    s = await session(client)
    assert not s["collected_data"].get("village_id")                                                    # never defaulted
    r = await say(client, s["session_token"], "The drain near the school is blocked")
    assert r["missing_fields"] == ["village"] and "village" in r["system_response"].lower()
    r = await say(client, s["session_token"], "Rampur")                                                 # answered aloud
    assert r["collected_data"]["village_name"] == "Rampur"


async def test_landmark_answered_aloud_or_declined_aloud(client):
    llm(landmark=None)
    s = await session(client, village_code="BEL")
    r = await say(client, s["session_token"], "The drain is blocked")
    assert r["missing_fields"] == ["landmark"]
    r = await say(client, s["session_token"], "near the Hanuman temple")
    assert r["collected_data"]["landmark"] == "near the Hanuman temple" and r["missing_fields"] == ["name"]
    s2 = await session(client, village_code="BEL")
    r = await say(client, s2["session_token"], "The drain is blocked")
    r = await say(client, s2["session_token"], "no")
    assert not r["collected_data"].get("landmark") and r["missing_fields"] == ["name"]


# ------------------------------------------------------------------ spoken contact details
async def test_name_retry_then_honest_placeholder(client):
    llm(landmark="school")
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    await say(client, tok, SAY)
    r = await say(client, tok, "9876543210")                                                            # a number is not a name
    assert r["missing_fields"] == ["name"] and "name" in r["system_response"].lower()
    r = await say(client, tok, "12345")
    assert r["collected_data"]["citizen_name"] == "Name not given"                                       # not an invented identity


async def test_phone_read_back_digit_by_digit_and_restated_number_replaces_it(client):
    llm(landmark="school")
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    r = await say(client, tok, "Ravi")
    r = await say(client, tok, "nine eight seven six five four three two one zero")
    assert "9 8 7 6 5 4 3 2 1 0" in r["system_response"] and r["missing_fields"] == ["phone_confirm"]
    r = await say(client, tok, "no, it is 9 1 2 3 4 5 6 7 8 9")                                         # corrected while denying
    assert "9 1 2 3 4 5 6 7 8 9" in r["system_response"]
    r = await say(client, tok, "yes")
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["citizen_phone"] == "9123456789"


async def test_phone_rejected_twice_or_declined_registers_without_number(client):
    llm(landmark="school")
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    r = await say(client, tok, "Ravi")
    r = await say(client, tok, "I do not know it")
    assert r["missing_fields"] == ["phone"] and "digit" in r["system_response"].lower()                 # asked again
    r = await say(client, tok, "hmm")
    assert r["current_state"] == "CONFIRMATION" and "without a mobile number" in r["system_response"]
    r = await say(client, tok, "yes")
    admin = await login(client, "admin")
    c = (await client.get(f"{API}/complaints/{r['complaint_id']}", headers=admin)).json()
    assert c["citizen_phone"] is None and c["citizen_name"] == "Ravi" and c["status"] == "ASSIGNED"
    async with AsyncSessionLocal() as db:
        assert (await db.execute(select(Notification).where(Notification.recipient_phone.is_(None)))).scalars().first() is None   # no SMS to nobody
    pub = await client.post(f"{API}/public/track/{r['ticket_id']}/verify", json={"phone_last4": "0000"})
    assert pub.status_code == 403                                                                        # no number -> no owner view
    assert (await client.get(f"{API}/public/track/{r['ticket_id']}")).status_code == 200                # status by ticket still works


async def test_phone_is_not_asked_for_telephone_callers(client):
    llm(landmark="school")
    call = {"call_sid": "CA77"}
    await client.post(f"{API}/telephony/inbound", json={"call_sid": "CA77", "caller_number": "9000033333", "called_number": "1800"})
    r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": SAY})).json()["turn_result"]
    for _ in range(3):
        if r["missing_fields"] == ["village"]:
            r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": "Belur"})).json()["turn_result"]
    assert r["missing_fields"] == ["name"]
    r = (await client.post(f"{API}/telephony/transcript", json={**call, "transcript": "my name is Ravi"})).json()["turn_result"]
    assert r["current_state"] == "CONFIRMATION" and r["collected_data"]["citizen_phone"] == "9000033333"


# ------------------------------------------------------------------ corrections by voice
async def test_spoken_no_asks_which_answer_then_free_form_correction_is_applied(client):
    llm(landmark="school")
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    r = await say(client, tok, SAY)
    r = await complete_contact(client, tok, r)
    r = await say(client, tok, "no")
    assert r["collected_data"]["awaiting_field"] is True and r["complaint_id"] is None and "village" in r["system_response"].lower()
    llm(landmark="school", category="ROADS", cleaned_description="The road near the Government School is damaged.")
    r = await say(client, tok, "actually the road near the school is damaged")           # a full sentence is taken as the correction itself
    assert r["current_state"] == "CONFIRMATION" and "road near the Government School" in r["system_response"]
    assert "awaiting_correction" not in r["collected_data"] and r["complaint_id"] is None
    r = await say(client, tok, "yes")
    assert r["current_state"] == "SUCCESS"


# ------------------------------------------------------------------ voice fails twice -> never lost
async def test_repeated_silence_pauses_the_conversation_and_files_nothing(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="EMPTY")])                # nothing heard, again and again
    s = await session(client, "kn")
    tok = s["session_token"]
    r = await upload(client, tok)
    assert r["current_state"] == "TRANSCRIPTION_FAILED" and "ಮತ್ತೆ ಹೇಳಿ" in r["system_response"]        # asked to speak again
    r = await upload(client, tok, name="r2.webm", data=WEBM + b"2")
    r = await upload(client, tok, name="r3.webm", data=WEBM + b"3")
    assert r["current_state"] == "LISTENING" and r["complaint_id"] is None and r["ticket_id"] is None     # paused, kept, nothing filed
    assert "ಮೈಕ್" in r["system_response"]
    llm()
    ai.set_stt_chain([FakeSTT(SAY)])                                                                  # the citizen resumes
    r = await upload(client, tok, name="r4.webm", data=WEBM + b"4")
    assert r["collected_data"].get("cleaned_description") and r["complaint_id"] is None
    admin = await login(client, "admin")
    assert [c for c in (await client.get(f"{API}/complaints", headers=admin)).json() if c["status"] == "PENDING_VERIFICATION"] == []   # silence never reached the review queue


async def test_successful_attempt_resets_the_failure_counter(client):
    llm(landmark="school")
    ai.set_stt_chain([FakeSTT(ok=False, error="EMPTY")])
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    assert (await upload(client, tok))["current_state"] == "TRANSCRIPTION_FAILED"
    ai.set_stt_chain([FakeSTT(SAY)])
    r = await upload(client, tok, name="ok.webm", data=WEBM + b"3")
    assert r["collected_data"]["voice_failures"] == 0 and r["missing_fields"] == ["name"]
    ai.set_stt_chain([FakeSTT(ok=False, error="EMPTY")])
    r = await upload(client, tok, name="f2.webm", data=WEBM + b"4")                                   # one new failure only
    assert r["current_state"] != "SUCCESS"


# ------------------------------------------------------------------ officer listens inside the complaint view
async def test_assigned_officer_sees_and_plays_original_audio_in_the_complaint(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="down")])                 # speech service failed although the citizen spoke
    llm()
    # complaint with an audio file whose text could not be understood, then released by an officer to an employee
    s = await session(client, village_code="BEL")
    tok = s["session_token"]
    r = await upload(client, tok, name="b.webm", data=WEBM + b"5")
    admin = await login(client, "admin")
    cid = r["complaint_id"]
    rel = await client.post(f"{API}/complaints/{cid}/review", headers=admin, json={"category": "DRAINAGE_SEWAGE", "clean_description": "Drain is blocked near temple.", "notes": "Listened and verified"})
    assert rel.status_code == 200, rel.text
    async with AsyncSessionLocal() as db:
        from app.models.entities import User, Employee
        c = (await db.execute(select(Complaint).where(Complaint.id == cid))).scalars().first()
        uname = (await db.execute(select(User).join(Employee, Employee.user_id == User.id).where(Employee.id == c.assigned_employee_id))).scalars().first().username
    emp = await login(client, uname)
    view = (await client.get(f"{API}/complaints/{cid}", headers=emp)).json()
    assert view["audio"]["id"] and view["audio"]["transcription_status"] == "FAILED" and view["audio"]["transcript_error"]   # can't read it -> listen
    tickets = (await client.get(f"{API}/employee/tickets", headers=emp)).json()
    assert any(t["id"] == cid and t["audio"] for t in tickets)
    play = await client.get(f"{API}/audio/{view['audio']['id']}/stream", headers=emp)
    assert play.status_code == 200 and play.content == WEBM + b"5"
    other = await login(client, "emp_roads1" if uname != "emp_roads1" else "emp_water1")
    assert (await client.get(f"{API}/audio/{view['audio']['id']}/stream", headers=other)).status_code == 403
    assert "audio" not in (await client.get(f"{API}/public/track/{r['ticket_id']}")).text
