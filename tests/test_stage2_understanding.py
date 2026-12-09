import json
from conftest import FakeLLM
from helpers import complete_contact
from app.providers import ai
from app.services.conversation_service import classify_confirmation
from app.services import understanding as u

API = "/api/v1/conversation"


async def start(client, lang="en", village_code=None):
    r = await client.post(f"{API}/session", json={"language": lang, "village_code": village_code})
    assert r.status_code == 200, r.text
    return r.json()


async def say(client, token, text):
    r = await client.post(f"{API}/message", json={"session_token": token, "user_speech_text": text})
    assert r.status_code == 200, r.text
    return r.json()


def llm(**kw):
    base = {"language": "en", "intent": "register_complaint", "category": "ROADS", "original_transcript": "", "cleaned_description": "School road damaged, water collects when it rains.",
            "description_en": "School road damaged, water collects when it rains.", "village": "Belur", "ward": None, "landmark": None,
            "urgency": "normal", "missing_fields": [], "needs_clarification": False, "follow_up_question": None, "multiple_issues": [],
            "contradictions": None, "confidence": 0.9}
    base.update(kw)
    ai.set_llm(FakeLLM(base))


SCHOOL = "Our school road in Belur has become very bad. Whenever it rains, water collects there and children face difficulties."


async def test_llm_understanding_validated_structured_output(client):
    llm()
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    assert r["collected_data"]["category"] == "ROADS" and r["collected_data"]["village_name"] == "Belur"
    assert r["missing_fields"] == ["landmark"]           # only genuinely missing info is asked


async def test_hallucinated_village_is_never_accepted(client):
    llm(village="Rampur")                                # LLM claims Rampur; citizen said Belur... and also never said Rampur
    s = await start(client)
    r = await say(client, s["session_token"], "The road near the school is damaged and full of water")
    assert not r["collected_data"].get("village_id")
    assert r["missing_fields"] == ["village"]


async def test_category_must_be_in_configured_list(client):
    llm(category="MADE_UP_CATEGORY")
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    d = r["collected_data"]
    assert d["category"] == "OTHER" and d["needs_review"] is True       # invented category rejected; officer will decide
    assert "determined" in d["review_reason"] and r["missing_fields"] != ["category"]   # citizen is never asked to pick one


async def test_ungrounded_landmark_is_dropped(client):
    llm(landmark="Government Hospital")
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    assert not r["collected_data"].get("landmark")


async def test_grounded_landmark_kept_and_not_asked_again(client):
    llm(landmark="school road")
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    assert r["collected_data"]["landmark"] == "school road"
    assert r["missing_fields"] == ["name"]                              # landmark known -> straight to the next question


async def test_kannada_village_name_matches_via_configured_script(client):
    llm(village="ಬೇಲೂರು", language="kn", cleaned_description="ಶಾಲೆಯ ಹತ್ತಿರ ರಸ್ತೆ ಹಾಳಾಗಿದೆ")
    s = await start(client, "kn")
    r = await say(client, s["session_token"], "ಬೇಲೂರಿನಲ್ಲಿ ಶಾಲೆಯ ಹತ್ತಿರ ರಸ್ತೆ ಹಾಳಾಗಿದೆ")
    assert r["collected_data"]["village_name"] == "Belur"


async def test_invalid_llm_output_degrades_safely_and_flags_review(client):
    ai.set_llm(FakeLLM(raw="not json at all"))
    s = await start(client)
    r = await say(client, s["session_token"], "Drainage is blocked in Belur near the temple")
    d = r["collected_data"]
    assert d["degraded"] is True and d["needs_review"] is True
    assert d["category"] == "DRAINAGE_SEWAGE"
    assert d["cleaned_description"] == "Drainage is blocked in Belur near the temple"   # citizen's own words, nothing added


async def test_no_llm_birth_certificate_is_categorised(client):
    s = await start(client)
    r = await say(client, s["session_token"], "My birth certificate is not available. I am applying for many days. Village Belur")
    assert r["collected_data"]["category"] == "CERTIFICATES_SERVICES"


async def test_hindi_and_kannada_keywords_without_llm(client):
    s = await start(client, "hi")
    r = await say(client, s["session_token"], "बेलूर में नाली बंद है")
    assert r["collected_data"]["category"] == "DRAINAGE_SEWAGE" and r["collected_data"]["village_name"] == "Belur"
    s = await start(client, "kn")
    r = await say(client, s["session_token"], "ನಮ್ಮ ಊರಿನಲ್ಲಿ ಬೀದಿ ದೀಪ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ")
    assert r["collected_data"]["category"] == "STREET_LIGHTING"   # old bug: matched WATER via suffix 'ನಲ್ಲಿ'


async def test_ambiguous_keywords_ask_for_category_not_guess(client):
    s = await start(client)
    r = await say(client, s["session_token"], "Drain overflow and garbage and road pothole in Belur")
    d = r["collected_data"]
    assert d["category"] == "OTHER" and d["needs_review"] is True       # ambiguous -> not guessed, flagged for an officer
    assert r["missing_fields"] != ["category"]


async def test_question_is_not_registered_as_complaint(client):
    llm(intent="question", category=None, cleaned_description=None)
    s = await start(client)
    r = await say(client, s["session_token"], "What are the office timings")
    assert r["current_state"] == "LISTENING" and not r["collected_data"].get("cleaned_description")


async def test_followup_question_asked_once_and_only_when_ai_has_one(client):
    llm(landmark="school road", follow_up_question="Is it only when it rains?")
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    assert r["missing_fields"] == ["detail"] and "rains" in r["system_response"]
    r2 = await say(client, s["session_token"], "Only when it rains")
    assert r2["missing_fields"] == ["name"]                            # the follow-up is not asked again


async def test_citizen_correction_in_confirmation(client):
    llm(landmark="school road")
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    r = await complete_contact(client, s["session_token"], r)
    assert r["current_state"] == "CONFIRMATION"
    llm(landmark="school road", category="DRAINAGE_SEWAGE", cleaned_description="Drainage near the school road is blocked.")
    r = await say(client, s["session_token"], "No it is not the road, the drainage near the school road is blocked, village Belur")
    assert r["collected_data"]["category"] == "DRAINAGE_SEWAGE" and r["current_state"] == "CONFIRMATION"


async def test_multiple_issues_reported_to_citizen_not_merged(client):
    llm(landmark="school road", multiple_issues=["school road damaged", "street light off"])
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL + " Also the street light is off.")
    r = await complete_contact(client, s["session_token"], r)
    assert r["collected_data"]["other_issues"] == ["street light off"]
    assert "separately" in r["system_response"].lower()


async def test_ward_never_invented(client):
    llm(ward=77)
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    assert not r["collected_data"].get("ward_id")


async def test_original_transcript_preserved_separately_from_ai_summary(client):
    llm()
    s = await start(client)
    r = await say(client, s["session_token"], SCHOOL)
    d = r["collected_data"]
    assert d["original_transcript"] == SCHOOL and d["ai_summary"] != d["original_transcript"]


def test_confirmation_classifier_whole_token_three_languages():
    assert classify_confirmation("yes", "en") == "confirm"
    assert classify_confirmation("ಹೌದು", "kn") == "confirm"
    assert classify_confirmation("सही है", "hi") == "confirm"
    assert classify_confirmation("ಇಲ್ಲ", "kn") == "reject"
    assert classify_confirmation("ಸರಿಯಿಲ್ಲ", "kn") == "unknown"            # 'not right' is not 'ಸರಿ'
    assert classify_confirmation("yes but the road is in Rampur not Belur", "en") == "unknown"
    assert classify_confirmation("no", "en") == "reject"


def test_keyword_matching_uses_word_starts():
    t = u.tokens("ನಮ್ಮ ಊರಿನಲ್ಲಿ ಕೆಲಸ")
    assert not u.phrase_in_text("ನಲ್ಲಿ", t)
    assert u.phrase_in_text("ಬೇಲೂರು", u.tokens("ಬೇಲೂರಿನಲ್ಲಿ ಚರಂಡಿ"))
    assert u.keyword_categories(u.tokens("Three streetlights are dark"), {"ROADS", "STREET_LIGHTING"}) == ["STREET_LIGHTING"]
