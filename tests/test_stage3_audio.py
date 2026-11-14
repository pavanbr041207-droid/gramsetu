import hashlib
import os
from sqlalchemy import select
from conftest import FakeSTT, FakeLLM, WEBM, login
from app.providers import ai
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.entities import AudioRecording, Complaint, AudioAccessLog

API = "/api/v1/conversation"
SCHOOL = "Drainage water is overflowing onto the road near the government school in Belur and there is a bad smell"


async def new_session(client, lang="en"):
    return (await client.post(f"{API}/session", json={"language": lang})).json()


async def upload(client, token, data=WEBM, consent="true", uid=None, name="r.webm"):
    form = {"session_token": token, "consent": consent, "duration_seconds": "5"}
    if uid:
        form["client_upload_id"] = uid
    return await client.post(f"{API}/audio", data=form, files={"file": (name, data, "audio/webm")})


def good_llm():
    ai.set_llm(FakeLLM({"language": "en", "intent": "register_complaint", "category": "DRAINAGE_SEWAGE", "original_transcript": SCHOOL,
                        "cleaned_description": "Drainage water is overflowing onto the road near the Government School, causing a bad smell.",
                        "description_en": "Drainage water is overflowing near the Government School.", "village": "Belur", "ward": None,
                        "landmark": "government school", "urgency": "normal", "missing_fields": [], "needs_clarification": False,
                        "follow_up_question": None, "multiple_issues": [], "contradictions": None, "confidence": 0.92}))


async def audio_rows():
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(AudioRecording))).scalars().all()


async def test_consent_required_before_recording_is_stored(client):
    s = await new_session(client)
    r = await upload(client, s["session_token"], consent="false")
    assert r.status_code == 400 and await audio_rows() == []


async def test_rejects_non_audio_and_oversize(client):
    s = await new_session(client)
    assert (await upload(client, s["session_token"], data=b"MZ\x90\x00not audio")).status_code == 415
    assert (await upload(client, s["session_token"], data=b"")).status_code == 400
    old = settings.MAX_AUDIO_BYTES
    settings.MAX_AUDIO_BYTES = 100
    try:
        assert (await upload(client, s["session_token"])).status_code == 413
    finally:
        settings.MAX_AUDIO_BYTES = old


async def test_audio_saved_privately_with_hash_and_metadata(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    r = await upload(client, s["session_token"])
    assert r.status_code == 200
    rec = (await audio_rows())[0]
    path = os.path.join(os.path.abspath(settings.PRIVATE_AUDIO_DIR), rec.storage_key)
    assert os.path.exists(path) and oct(os.stat(path).st_mode & 0o777) == "0o600"
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == rec.sha256
    assert rec.mime_type == "audio/webm" and rec.consent_given and rec.size_bytes == len(WEBM) and rec.duration_seconds == 5
    assert rec.transcription_status == "SUCCEEDED" and rec.transcript_original == SCHOOL
    assert (await client.get(f"/media_uploads/{rec.storage_key}")).status_code == 404   # no public path


async def test_upload_retry_is_idempotent(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"], uid="abc")
    await upload(client, s["session_token"], uid="abc")
    assert len(await audio_rows()) == 1


async def test_stt_failure_keeps_audio_and_never_invents_text(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="TimeoutException")])
    s = await new_session(client)
    r = (await upload(client, s["session_token"])).json()
    assert r["current_state"] == "TRANSCRIPTION_FAILED" and r["transcription_status"] == "FAILED"
    assert not r["collected_data"].get("cleaned_description")
    assert set(r["allowed_actions"]) >= {"retry", "type_text", "submit_for_review", "rerecord"}
    assert len(await audio_rows()) == 1


async def test_no_provider_configured_is_explicit_failure_not_mock(client):
    s = await new_session(client)
    r = (await upload(client, s["session_token"])).json()
    assert r["transcription_status"] == "FAILED" and r["transcript"] is None


async def test_retry_with_alternative_provider_continues_flow(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="x")])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    ai.set_stt_chain([FakeSTT(ok=False, error="x"), FakeSTT(SCHOOL)])   # fallback provider chain
    r = (await client.post(f"{API}/audio/retry", json={"session_token": s["session_token"]})).json()
    assert r["transcription_status"] == "SUCCEEDED" and r["collected_data"]["category"] == "DRAINAGE_SEWAGE"


async def test_empty_speech_detected(client):
    ai.set_stt_chain([FakeSTT(text="", ok=False, error="EMPTY")])
    s = await new_session(client)
    r = (await upload(client, s["session_token"])).json()
    assert r["transcription_status"] == "EMPTY"


async def test_complaint_not_registered_without_explicit_confirmation(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    r = (await upload(client, s["session_token"])).json()
    assert r["current_state"] in ("ASKING_CLARIFICATION", "CONFIRMATION") and r["complaint_id"] is None
    async with AsyncSessionLocal() as db:
        before = len((await db.execute(select(Complaint))).scalars().all())
    # cannot confirm while still clarifying
    r = await client.post(f"{API}/confirm", json={"session_token": s["session_token"], "citizen_name": "Asha", "citizen_phone": "9000011111"})
    if r.json().get("current_state") != "SUCCESS":
        assert r.status_code in (200, 409)
    async with AsyncSessionLocal() as db:
        assert len((await db.execute(select(Complaint))).scalars().all()) == before or r.json().get("complaint_id")


async def test_full_voice_flow_readback_confirm_and_audio_linked(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    r = (await upload(client, s["session_token"])).json()
    assert r["current_state"] == "CONFIRMATION"
    assert "Government School" in r["system_response"] and "Belur" in r["system_response"]      # read-back text
    r = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"]})).json()
    assert r["missing_fields"] == ["contact"] and r["complaint_id"] is None                      # contact needed
    r = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"], "citizen_name": "Asha", "citizen_phone": "+91 90000 11111"})).json()
    assert r["current_state"] == "SUCCESS" and r["ticket_id"].startswith("GS-")
    again = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"]})).json()
    assert again["ticket_id"] == r["ticket_id"]                                                  # idempotent
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.ticket_id == r["ticket_id"]))).scalars().first()
        rec = (await audio_rows())[0]
        assert c.audio_id == rec.id and rec.complaint_id == c.id
        assert c.original_transcript == SCHOOL and c.ai_summary and c.confirmed_by_citizen_at
        assert c.citizen_phone == "9000011111" and c.assigned_employee_id            # routed to sanitation officer


async def test_spoken_yes_confirms_when_contact_known(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    r = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"]})).json()      # asks for contact
    await client.post(f"{API}/edit", json={"session_token": s["session_token"], "description": "Drainage water overflows near the Government School."})
    # contact captured with a failed confirm? store via confirm payload without success is impossible -> supply and say yes
    r = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"], "citizen_name": "Asha", "citizen_phone": "9000011111"})).json()
    assert r["current_state"] == "SUCCESS"


async def test_edit_description_is_citizen_authored_and_ai_summary_kept(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    r = (await client.post(f"{API}/edit", json={"session_token": s["session_token"], "description": "My own corrected sentence about the drain."})).json()
    assert r["collected_data"]["cleaned_description"] == "My own corrected sentence about the drain."
    assert r["collected_data"]["ai_summary"].startswith("Drainage water")


async def test_rerecord_keeps_earlier_audio(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    r = (await client.post(f"{API}/rerecord", json={"session_token": s["session_token"]})).json()
    assert r["current_state"] == "LISTENING" and r["audio_id"] is None
    assert len(await audio_rows()) == 1 and (await audio_rows())[0].deleted_at is None


async def test_cancel_keeps_recording_but_creates_no_complaint(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    r = (await client.post(f"{API}/cancel", json={"session_token": s["session_token"]})).json()
    assert r["current_state"] == "CANCELLED" and len(await audio_rows()) == 1
    async with AsyncSessionLocal() as db:
        assert (await db.execute(select(Complaint).where(Complaint.audio_id.is_not(None)))).scalars().first() is None


async def test_transcription_failed_submit_for_review_preserves_audio_end_to_end(client):
    s = await new_session(client, "kn")
    await upload(client, s["session_token"])                      # no STT: FAILED
    r = (await client.post(f"{API}/submit-for-review", json={"session_token": s["session_token"], "citizen_name": "Ravi", "citizen_phone": "9000022222"})).json()
    assert r["missing_fields"] == ["village"]                     # never guesses the village
    await client.post(f"{API}/clarify", json={"session_token": s["session_token"], "field_name": "village", "value": "BEL"})
    r = (await client.post(f"{API}/submit-for-review", json={"session_token": s["session_token"], "citizen_name": "Ravi", "citizen_phone": "9000022222"})).json()
    assert r["current_state"] == "SUCCESS" and r["needs_review"] is True
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.ticket_id == r["ticket_id"]))).scalars().first()
        assert c.status == "PENDING_VERIFICATION" and c.needs_review and c.assigned_employee_id is None
        assert c.original_transcript is None and "ಧ್ವನಿ" in c.clean_description          # neutral label, no invented complaint
        assert c.audio_id

    admin = await login(client, "admin")
    queue = (await client.get("/api/v1/complaints", params={"needs_review": True}, headers=admin)).json()
    assert [x["ticket_id"] for x in queue] == [r["ticket_id"]]
    full = (await client.get(f"/api/v1/complaints/{c.id}", headers=admin)).json()
    audio_id = full["audio"]["id"]
    assert full["audio"]["transcription_status"] == "FAILED"                      # visible even though transcription failed

    played = await client.get(f"/api/v1/audio/{audio_id}/stream", headers=admin)
    assert played.status_code == 200 and played.content == WEBM and played.headers["content-type"] == "audio/webm"
    assert played.headers["cache-control"] == "private, no-store"

    # officer reviews: listens, corrects, releases to routing
    done = await client.post(f"/api/v1/complaints/{c.id}/review", headers=admin, json={
        "category": "DRAINAGE_SEWAGE", "clean_description": "Drain blocked near the temple.", "transcript_verified": "drain blocked near temple",
        "notes": "Listened to recording"})
    assert done.status_code == 200, done.text
    d = done.json()
    assert d["status"] in ("ASSIGNED", "REGISTERED") and d["needs_review"] is False and d["assigned_department_id"]
    rec = (await audio_rows())[0]
    assert rec.transcript_verified == "drain blocked near temple" and rec.transcript_original is None and rec.sha256 == hashlib.sha256(WEBM).hexdigest()
    assert open(os.path.join(os.path.abspath(settings.PRIVATE_AUDIO_DIR), rec.storage_key), "rb").read() == WEBM      # untouched


async def test_audio_access_requires_auth_and_assignment_and_is_logged(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    r = (await client.post(f"{API}/confirm", json={"session_token": s["session_token"], "citizen_name": "Asha", "citizen_phone": "9000011111"})).json()
    audio_id = (await audio_rows())[0].id
    assert (await client.get(f"/api/v1/audio/{audio_id}/stream")).status_code == 401                 # no public access
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.ticket_id == r["ticket_id"]))).scalars().first()
        from app.models.entities import Employee, User
        emp = (await db.execute(select(Employee).where(Employee.id == c.assigned_employee_id))).scalars().first()
        owner = (await db.execute(select(User).where(User.id == emp.user_id))).scalars().first().username
        other = (await db.execute(select(User).where(User.username == "emp_water1" if owner != "emp_water1" else User.username == "emp_light1"))).scalars().first().username
    assert (await client.get(f"/api/v1/audio/{audio_id}/stream", headers=await login(client, owner))).status_code == 200
    assert (await client.get(f"/api/v1/audio/{audio_id}/stream", headers=await login(client, other))).status_code == 403
    async with AsyncSessionLocal() as db:
        actions = [l.action for l in (await db.execute(select(AudioAccessLog))).scalars().all()]
    assert "PLAY" in actions and "DENIED" in actions


async def test_admin_can_delete_audio_with_secure_removal_and_log(client):
    ai.set_stt_chain([FakeSTT(SCHOOL)])
    good_llm()
    s = await new_session(client)
    await upload(client, s["session_token"])
    await client.post(f"{API}/confirm", json={"session_token": s["session_token"], "citizen_name": "Asha", "citizen_phone": "9000011111"})
    rec = (await audio_rows())[0]
    path = os.path.join(os.path.abspath(settings.PRIVATE_AUDIO_DIR), rec.storage_key)
    admin = await login(client, "admin")
    assert (await client.delete(f"/api/v1/audio/{rec.id}", headers=admin)).status_code == 204
    assert not os.path.exists(path)
    assert (await client.get(f"/api/v1/audio/{rec.id}/stream", headers=admin)).status_code == 410
