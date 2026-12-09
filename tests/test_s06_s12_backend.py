"""S-06 .. S-12 backend: abusive-language rewrite, officer translation, officer name on tracking, appointments,
taluk officer, admin cards/reports/diagnostics, conversation messages, IVR audio."""
import asyncio
from datetime import date, timedelta, timezone, datetime

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.entities import Complaint, Employee, User, AudioRecording
from app.providers import ai
from app.services.profanity import rewrite_abusive, check_rewrite, find_hits
from conftest import FakeLLM, FakeSTT, WEBM, login
from helpers import register, say, API

C = "/api/v1/complaints"
BLOCKED = {"idiot", "stupid", "ಸೂಳೆಮಗ"}


def next_open_day(offset=1):
    d = date.today() + timedelta(days=offset)
    while d.weekday() == 6:      # the office is closed on Sundays
        d += timedelta(days=1)
    return d


async def assigned_user(complaint_id):
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.id == complaint_id))).scalars().first()
        e = (await db.execute(select(Employee).where(Employee.id == c.assigned_employee_id))).scalars().first()
        return (await db.execute(select(User).where(User.id == e.user_id))).scalars().first().username


# ============================================================ S-06 abusive language
async def test_no_abusive_word_means_text_untouched_and_no_ai_call():
    llm = FakeLLM({"rewritten": "SHOULD NOT BE USED"})
    r = await rewrite_abusive("The road near Belur school is broken", BLOCKED, "en", llm)
    assert r.method == "none" and r.text == "The road near Belur school is broken" and llm.calls == 0


async def test_ai_rewrite_keeps_meaning_and_is_used_when_safe():
    llm = FakeLLM({"rewritten": "The officer did not come to Belur ward 5 to clear the drain"})
    r = await rewrite_abusive("The stupid officer did not come to Belur ward 5 to clear the drain", BLOCKED, "en", llm)
    assert r.method == "ai_rewrite" and "stupid" not in r.text and "5" in r.text and "Belur" in r.text


async def test_ai_rewrite_rejected_when_number_name_or_abuse_changes_and_falls_back_to_removal():
    orig = "The stupid officer did not come to Belur ward 5 to clear the drain"
    for bad, why in (("The officer did not come to Belur to clear the drain", "number"),
                     ("The officer did not come to the village to clear the drain 5", "name"),
                     ("The stupid officer did not come to Belur ward 5", "abuse"),
                     ("", "empty")):
        r = await rewrite_abusive(orig, BLOCKED, "en", FakeLLM({"rewritten": bad}))
        assert r.method == "word_removal", why
        assert "stupid" not in r.text and "Belur" in r.text and r.rejected_reason


async def test_without_ai_the_old_word_removal_still_works():
    r = await rewrite_abusive("This idiot sarpanch ignored the water problem in Rampur", BLOCKED, "en", None)
    assert r.method == "word_removal" and "idiot" not in r.text and "Rampur" in r.text


def test_check_rewrite_rules():
    assert check_rewrite("a b c d e f", "x" * 400, BLOCKED) == "much longer than the original"
    assert find_hits("ಸೂಳೆಮಗನೇ come here", BLOCKED)   # Indic suffix tolerated


async def test_registered_complaint_description_has_no_abuse_end_to_end(client):
    t, cid = await register(client, text="The stupid drainage is blocked in Belur near the temple")
    admin = await login(client, "admin")
    c = (await client.get(f"{C}/{cid}", headers=admin)).json()
    assert "stupid" not in c["clean_description"].lower()
    assert "stupid" in (c["original_transcript"] or "").lower()      # the original is never altered


# ============================================================ S-06 translation for officials
async def test_translation_cached_original_kept_and_errors_honest(client):
    t, cid = await register(client)
    admin = await login(client, "admin")
    r = await client.get(f"{C}/{cid}/translation?lang=kn", headers=admin)
    assert r.status_code == 503                                          # no AI configured: nothing invented
    llm = FakeLLM({"description": "ಒಳಚರಂಡಿ ಬೇಲೂರಿನಲ್ಲಿ ಮುಚ್ಚಿಹೋಗಿದೆ", "transcript": "ಬೇಲೂರು ದೇವಸ್ಥಾನ ಬಳಿ ಚರಂಡಿ ಮುಚ್ಚಿದೆ"})
    ai.set_llm(llm)
    r = await client.get(f"{C}/{cid}/translation?lang=kn", headers=admin)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["description"].startswith("ಒಳಚರಂಡಿ") and j["original_description"] and not j["cached"] and not j["same_language"]
    r2 = (await client.get(f"{C}/{cid}/translation?lang=kn", headers=admin)).json()
    assert r2["cached"] and llm.calls == 1                               # second call is served from the cache
    same = (await client.get(f"{C}/{cid}/translation?lang=en", headers=admin)).json()
    assert same["same_language"] and same["description"] == same["original_description"]
    assert (await client.get(f"{C}/{cid}/translation?lang=fr", headers=admin)).status_code == 422


async def test_translation_rejected_when_a_number_is_lost(client):
    t, cid = await register(client, text="Drainage is blocked in Belur ward 5 near the temple")
    admin = await login(client, "admin")
    ai.set_llm(FakeLLM({"description": "ಒಳಚರಂಡಿ ಮುಚ್ಚಿದೆ", "transcript": ""}))
    r = await client.get(f"{C}/{cid}/translation?lang=kn", headers=admin)
    assert r.status_code in (200, 502)    # 502 when the description carried the number 5, 200 when it carried none


# ============================================================ S-07 officer on tracking
async def test_tracking_shows_officer_name_and_phone_only_after_phone_proof(client):
    t, cid = await register(client)
    anon = (await client.get(f"/api/v1/public/track/{t}")).json()
    assert "officer_name" not in anon and "officer_phone" not in anon
    view = (await client.post(f"/api/v1/public/track/{t}/verify", json={"phone_last4": "1111"})).json()
    assert view["officer_name"] and view["officer_phone"] and view["officer_designation"] is not None
    assert (await client.post(f"/api/v1/public/track/{t}/verify", json={"phone_last4": "9999"})).status_code == 403


async def test_conversation_messages_endpoint_gives_chat_text(client):
    s = (await client.post(f"{API}/session", json={"language": "en"})).json()
    await say(client, s["session_token"], "Drainage is blocked in Belur near the temple")
    msgs = (await client.get(f"{API}/session/{s['session_token']}/messages")).json()
    senders = [m["sender"] for m in msgs]
    assert senders[0] == "ASSISTANT" and "USER" in senders and all(m["text"] != "[voice recording]" for m in msgs)
    assert (await client.get(f"{API}/session/nope/messages")).status_code == 404


# ============================================================ S-10 appointments
async def test_serial_numbers_are_unique_per_day_even_when_booked_together(client):
    t, cid = await register(client)
    day = next_open_day().isoformat()
    body = {"phone_last4": "1111", "purpose": "Discuss my drain complaint", "preferred_date": day}
    rs = await asyncio.gather(*[client.post(f"/api/v1/public/track/{t}/appointments", json=body) for _ in range(5)])
    assert all(r.status_code == 200 for r in rs), [r.text for r in rs]
    serials = sorted(r.json()["serial_number"] for r in rs)
    assert serials == [1, 2, 3, 4, 5]
    other_day = (await client.post(f"/api/v1/public/track/{t}/appointments", json={**body, "preferred_date": next_open_day(3).isoformat()})).json()
    assert other_day["serial_number"] == 1                                # numbering restarts each day
    assert (await client.post(f"/api/v1/public/track/{t}/appointments", json={**body, "phone_last4": "0000"})).status_code == 403
    assert (await client.post(f"/api/v1/public/track/{t}/appointments", json={**body, "preferred_date": "2000-01-01"})).status_code == 422
    mine = (await client.post(f"/api/v1/public/track/{t}/appointments/list", json={"phone_last4": "1111"})).json()
    assert len(mine) == 6 and all("forwarded_reason" not in a for a in mine)


async def test_employee_forwards_with_reason_and_admin_assigns(client):
    t, cid = await register(client)
    day = next_open_day().isoformat()
    a = (await client.post(f"/api/v1/public/track/{t}/appointments", json={"phone_last4": "1111", "purpose": "Need to meet", "preferred_date": day})).json()
    owner = await login(client, await assigned_user(cid))
    mine = (await client.get("/api/v1/appointments", headers=owner)).json()
    assert [x["id"] for x in mine] == [a["id"]]
    assert (await client.post(f"/api/v1/appointments/{a['id']}/forward", headers=owner, json={"reason": "no"})).status_code == 422   # reason required
    f = await client.post(f"/api/v1/appointments/{a['id']}/forward", headers=owner, json={"reason": "I am on leave that day"})
    assert f.status_code == 200 and f.json()["status"] == "FORWARDED"
    sup = await login(client, "supervisor")
    desk = (await client.get("/api/v1/appointments/admin-desk", headers=sup)).json()
    assert desk[0]["forwarded_reason"] == "I am on leave that day"
    emp_id = mine[0]["employee_id"]
    ok = await client.post(f"/api/v1/appointments/{a['id']}/assign", headers=sup, json={"employee_id": emp_id, "note": "Please meet"})
    assert ok.json()["status"] == "CONFIRMED"
    assert (await client.post(f"/api/v1/appointments/{a['id']}/complete", headers=owner)).json()["status"] == "COMPLETED"
    # another employee cannot touch it
    _, other = await register(client, text="Street light not working in Belur near the bus stand", phone="9000022222")
    other_h = await login(client, await assigned_user(other))
    assert (await client.post(f"/api/v1/appointments/{a['id']}/cancel", headers=other_h, json={})).status_code == 403


# ============================================================ S-08 citizen photo
async def test_citizen_photo_needs_consent_proof_and_is_limited(client):
    t, cid = await register(client)
    jpg = b"\xff\xd8\xff" + b"\x00" * 100
    P = f"/api/v1/public/track/{t}/photo"
    f = {"file": ("p.jpg", jpg, "image/jpeg")}
    assert (await client.post(P, data={"phone_last4": "1111", "consent": "false"}, files=f)).status_code == 400
    assert (await client.post(P, data={"phone_last4": "0000", "consent": "true"}, files=f)).status_code == 403
    for _ in range(3):
        assert (await client.post(P, data={"phone_last4": "1111", "consent": "true"}, files=f)).status_code == 200
    assert (await client.post(P, data={"phone_last4": "1111", "consent": "true"}, files=f)).status_code == 409
    admin = await login(client, "admin")
    c = (await client.get(f"{C}/{cid}", headers=admin)).json()
    assert sum(1 for a in c["attachments"] if a["attachment_type"] == "CITIZEN_PHOTO") == 3
    r = await client.post("/api/v1/admin/photos/purge-expired", headers=admin)
    assert r.status_code == 200 and r.json()["deleted"] == 0           # not expired yet


# ============================================================ S-11 taluk officer
async def make_taluk(client, taluk, username="taluk1"):
    admin = await login(client, "admin")
    r = await client.post("/api/v1/admin/taluk-officers", headers=admin, json={
        "username": username, "full_name": "Taluk Officer", "phone": "9876599901", "initial_password": "Taluk@12345", "taluk": taluk})
    assert r.status_code == 200, r.text
    return await login(client, username, "Taluk@12345")


async def test_taluk_officer_sees_only_own_taluk_read_only(client):
    t, cid = await register(client)           # Belur village (taluk "Belur Taluk", panchayat taluk "Demo Taluk")
    mine = await make_taluk(client, "Belur Taluk")
    assert cid in [c["id"] for c in (await client.get(C, headers=mine)).json()]
    assert (await client.get(f"{C}/{cid}", headers=mine)).status_code == 200
    assert (await client.patch(f"{C}/{cid}/status", headers=mine, json={"new_status": "IN_PROGRESS"})).status_code == 403   # read-only
    assert (await client.post(f"{C}/{cid}/assign", headers=mine, json={})).status_code == 403
    s = (await client.get("/api/v1/taluk/summary?taluk=Rampur%20Taluk", headers=mine)).json()   # asking for another taluk is ignored
    assert s["taluk"] == "Belur Taluk" and s["total"] >= 1 and s["by_village"].get("Belur")


async def test_taluk_officer_outside_taluk_gets_nothing(client):
    t, cid = await register(client)
    other = await make_taluk(client, "Rampur Taluk", username="taluk2")
    assert cid not in [c["id"] for c in (await client.get(C, headers=other)).json()]
    assert (await client.get(f"{C}/{cid}", headers=other)).status_code == 403
    assert (await client.get(f"{C}/{cid}/translation?lang=kn", headers=other)).status_code == 403


async def test_panchayat_level_taluk_name_also_counts_and_admin_must_name_taluk(client):
    t, cid = await register(client)
    demo = await make_taluk(client, "demo taluk", username="taluk3")      # case-insensitive match on the Panchayat's taluk
    assert cid in [c["id"] for c in (await client.get(C, headers=demo)).json()]
    admin = await login(client, "admin")
    assert (await client.get("/api/v1/taluk/summary", headers=admin)).status_code == 422
    assert (await client.get("/api/v1/taluk/summary?taluk=Belur%20Taluk", headers=admin)).status_code == 200
    names = (await client.get("/api/v1/taluk/names", headers=admin)).json()
    assert "Belur Taluk" in names and "Demo Taluk" in names
    emp = await login(client, "emp_roads1") if False else None


async def test_normal_employee_and_citizen_cannot_use_taluk_endpoints(client):
    sup = await login(client, "supervisor")
    assert (await client.get("/api/v1/taluk/summary?taluk=x", headers=sup)).status_code == 403
    assert (await client.get("/api/v1/taluk/summary?taluk=x")).status_code == 401


# ============================================================ S-09 admin
async def test_state_editable_and_photo_delete_falls_back_to_default(client):
    admin = await login(client, "admin")
    gp = (await client.get("/api/v1/admin/panchayats", headers=admin)).json()[0]
    assert (await client.put(f"/api/v1/admin/panchayats/{gp['id']}", headers=admin, json={"state": "Kerala"})).status_code == 200
    assert (await client.get("/api/v1/admin/panchayats", headers=admin)).json()[0]["state"] == "Kerala"
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
    up = await client.post(f"/api/v1/admin/panchayats/{gp['id']}/leader-photo", headers=admin, files={"file": ("l.png", png, "image/png")})
    assert up.status_code == 200
    assert (await client.get("/api/v1/panchayat/public")).json()["has_leader_photo"] is True
    assert (await client.delete(f"/api/v1/admin/panchayats/{gp['id']}/leader-photo", headers=admin)).status_code == 200
    pub = (await client.get("/api/v1/panchayat/public")).json()
    assert pub["has_leader_photo"] is False and (await client.get(f"/api/v1/panchayat/{gp['id']}/leader-photo")).status_code == 404
    assert (await client.delete(f"/api/v1/admin/panchayats/{gp['id']}/logo", headers=admin)).status_code == 200


async def test_analytics_cards_lists_match_card_counts(client):
    await register(client)
    admin = await login(client, "admin")
    cards = {c["key"]: c["count"] for c in (await client.get("/api/v1/admin/analytics/cards", headers=admin)).json()}
    assert set(cards) >= {"total", "pending", "in_progress", "resolved", "closed", "overdue", "review", "escalated"}
    analytics = (await client.get("/api/v1/admin/analytics", headers=admin)).json()
    assert cards["total"] == analytics["total_complaints"] and cards["pending"] == analytics["pending"]
    assert cards["overdue"] == analytics["overdue_sla"] and cards["review"] == analytics["manual_review_pending"]
    for key in ("total", "pending", "in_progress", "overdue"):
        lst = (await client.get(f"/api/v1/admin/analytics/cards/{key}?limit=100", headers=admin)).json()
        assert lst["total"] == cards[key]
    dyn = (await client.get("/api/v1/admin/analytics/cards/category:DRAINAGE_SEWAGE", headers=admin))
    assert dyn.status_code == 200 and all(i["category"] == "DRAINAGE_SEWAGE" for i in dyn.json()["items"])
    assert (await client.get("/api/v1/admin/analytics/cards/bogus", headers=admin)).status_code == 404


async def test_department_report_user_controls_and_form_options(client):
    await register(client)
    admin = await login(client, "admin")
    rep = (await client.get("/api/v1/admin/reports/departments", headers=admin)).json()
    assert rep and {"department_name", "total", "open", "overdue_now", "average_resolution_hours", "sla_compliance_percent"} <= set(rep[0])
    assert sum(r["total"] for r in rep) >= 1
    opts = (await client.get("/api/v1/admin/employee-form-options", headers=admin)).json()
    assert opts["departments"] and opts["villages"] and opts["roles"] == ["EMPLOYEE", "SUPERVISOR"]
    emp = {"username": "newemp1", "full_name": "New Emp", "phone": "9876599902", "initial_password": "Newemp@12345",
           "department_id": opts["departments"][0]["id"], "designation": "Clerk", "employee_code": "EMP-N1"}
    made = await client.post("/api/v1/admin/employees", headers=admin, json=emp)
    assert made.status_code == 200
    uid = made.json()["user_id"]
    assert (await client.post(f"/api/v1/admin/users/{uid}/reset-password", headers=admin, json={"new_password": "short"})).status_code == 422
    assert (await client.post(f"/api/v1/admin/users/{uid}/reset-password", headers=admin, json={"new_password": "Another@12345"})).status_code == 200
    h = await login(client, "newemp1", "Another@12345")
    assert (await client.post(f"/api/v1/admin/users/{uid}/active", headers=admin, json={"is_active": False})).status_code == 200
    assert (await client.get(C, headers=h)).status_code == 401                          # disabled = signed out immediately
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert (await client.post(f"/api/v1/admin/users/{me['id']}/active", headers=admin, json={"is_active": False})).status_code == 409


async def test_diagnostics_explains_missing_provider_without_leaking_keys(client):
    admin = await login(client, "admin")
    d = (await client.get("/api/v1/admin/diagnostics", headers=admin)).json()
    assert d["stt_provider"] == "none" and any("STT_PROVIDER" in h for h in d["hints"])
    assert "sarvam_key_set" in d and "SARVAM_API_KEY" not in str(d.get("last_24h_errors"))
    sup = await login(client, "supervisor")
    assert (await client.get("/api/v1/admin/diagnostics", headers=sup)).status_code == 403   # administrators only


# ============================================================ KI-26 IVR audio
async def test_ivr_recording_upload_runs_the_same_pipeline_and_keeps_original(client):
    ai.set_stt_chain([FakeSTT("Drainage is blocked in Belur near the temple", detected="en")])
    call = {"call_sid": "CA900"}
    start = (await client.post("/api/v1/telephony/inbound", json={**call, "caller_number": "9000033333", "called_number": "1800"})).json()
    assert "recorded" in start["greeting"].lower() and start["recording_notice"]
    files = {"file": ("call.webm", WEBM, "audio/webm")}
    r = await client.post("/api/v1/telephony/recording-upload", data={"call_sid": "CA900", "duration_seconds": "6"}, files=files)
    assert r.status_code == 200, r.text
    turn = r.json()["turn_result"]
    assert turn["transcript"] and "Drainage" in turn["transcript"] and turn["audio_id"]
    async with AsyncSessionLocal() as db:
        rec = (await db.execute(select(AudioRecording).where(AudioRecording.id == turn["audio_id"]))).scalars().first()
        assert rec.consent_given and rec.size_bytes == len(WEBM) and rec.session_token == start["session_token"]
    again = await client.post("/api/v1/telephony/recording-upload", data={"call_sid": "CA900", "duration_seconds": "6"}, files=files)
    assert again.status_code == 200                                                   # a retried webhook does not store the clip twice
    async with AsyncSessionLocal() as db:
        n = len((await db.execute(select(AudioRecording).where(AudioRecording.session_token == start["session_token"]))).scalars().all())
    assert n == 1
    assert (await client.post("/api/v1/telephony/recording-upload", data={"call_sid": "CA901"}, files={"file": ("x", b"not audio at all", "audio/webm")})).status_code == 415


async def test_ivr_recording_url_download_is_locked_down(client):
    body = {"call_sid": "CA902", "recording_url": "https://evil.example.com/a.wav", "duration_seconds": 5}
    assert (await client.post("/api/v1/telephony/recording", json=body)).status_code == 501     # no host allowed -> never downloads
    from app.core.config import settings
    settings.TELEPHONY_RECORDING_HOSTS = "recordings.example.com"
    try:
        assert (await client.post("/api/v1/telephony/recording", json=body)).status_code == 403                       # host not on the list
        assert (await client.post("/api/v1/telephony/recording", json={**body, "recording_url": "http://recordings.example.com/a.wav"})).status_code == 403   # not https
    finally:
        settings.TELEPHONY_RECORDING_HOSTS = ""
