import pytest
from sqlalchemy import select
from conftest import login
from helpers import register
from app.core.config import Settings, settings
from app.core.database import AsyncSessionLocal
from app.core.rate_limiter import reset_all_limiters
from app.core.security import hash_password, verify_password
from app.models.entities import User

AUTH = "/api/v1/auth"


async def attempt(client, ident, pw):
    return await client.post(f"{AUTH}/login", json={"identifier": ident, "password": pw})


# ---------------------------------------------------------------- login
async def test_login_by_username_and_by_mobile(client):
    assert (await attempt(client, "admin", "Password@123")).status_code == 200
    r = await attempt(client, "9876500001", "Password@123")
    assert r.status_code == 200 and r.json()["role"] == "PANCHAYAT_ADMIN"
    assert (await attempt(client, "+91 98765 00001", "Password@123")).status_code == 200


async def test_login_errors_do_not_reveal_which_part_was_wrong(client):
    a = await attempt(client, "admin", "wrong")
    b = await attempt(client, "nobody", "wrong")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


async def test_account_lockout_after_repeated_failures(client):
    for _ in range(settings.MAX_FAILED_LOGINS):
        assert (await attempt(client, "emp_water1", "bad")).status_code == 401
    r = await attempt(client, "emp_water1", "Password@123")        # correct password still refused while locked
    assert r.status_code == 429
    assert (await attempt(client, "admin", "Password@123")).status_code == 200      # other accounts unaffected


async def test_successful_login_resets_failure_counter(client):
    for _ in range(settings.MAX_FAILED_LOGINS - 1):
        await attempt(client, "emp_water1", "bad")
    assert (await attempt(client, "emp_water1", "Password@123")).status_code == 200
    for _ in range(settings.MAX_FAILED_LOGINS - 1):
        await attempt(client, "emp_water1", "bad")
    assert (await attempt(client, "emp_water1", "Password@123")).status_code == 200


async def test_citizen_role_and_inactive_users_cannot_login(client):
    async with AsyncSessionLocal() as db:
        db.add(User(username="citizen1", full_name="C", phone="9111111111", role="CITIZEN", hashed_password=hash_password("Password@123")))
        u = (await db.execute(select(User).where(User.username == "emp_water1"))).scalars().first()
        u.is_active = False
        await db.commit()
    assert (await attempt(client, "citizen1", "Password@123")).status_code == 401
    assert (await attempt(client, "emp_water1", "Password@123")).status_code == 401


async def test_otp_and_universal_otp_removed(client):
    for path in ("/otp/request", "/otp/verify"):
        r = await client.post(f"{AUTH}{path}", json={"phone": "9000011111", "otp_code": "123456"})
        assert r.status_code in (404, 405)


async def test_logout_revokes_token_server_side(client):
    h = await login(client, "emp_water1")
    assert (await client.get(f"{AUTH}/me", headers=h)).status_code == 200
    assert (await client.post(f"{AUTH}/logout", headers=h)).status_code == 204
    assert (await client.get(f"{AUTH}/me", headers=h)).status_code == 401


async def test_deactivated_user_token_stops_working(client):
    h = await login(client, "emp_water1")
    async with AsyncSessionLocal() as db:
        u = (await db.execute(select(User).where(User.username == "emp_water1"))).scalars().first()
        u.is_active = False
        await db.commit()
    assert (await client.get(f"{AUTH}/me", headers=h)).status_code == 401


async def test_change_password_policy_and_old_token_revoked(client):
    h = await login(client, "emp_water1")
    weak = await client.post(f"{AUTH}/change-password", headers=h, json={"current_password": "Password@123", "new_password": "short"})
    assert weak.status_code == 422
    assert (await client.post(f"{AUTH}/change-password", headers=h, json={"current_password": "wrong", "new_password": "NewStrongPass9"})).status_code == 400
    assert (await client.post(f"{AUTH}/change-password", headers=h, json={"current_password": "Password@123", "new_password": "NewStrongPass9"})).status_code == 204
    assert (await client.get(f"{AUTH}/me", headers=h)).status_code == 401
    assert (await attempt(client, "emp_water1", "NewStrongPass9")).status_code == 200


async def test_admin_created_employee_must_change_password(client):
    h = await login(client, "admin")
    deps = (await client.get("/api/v1/admin/departments", headers=h)).json()
    r = await client.post("/api/v1/admin/employees", headers=h, json={
        "username": "newbie", "full_name": "New Employee", "phone": "9222222222", "initial_password": "Initial#Pass1",
        "department_id": deps[0]["id"], "designation": "Clerk", "employee_code": "E-900"})
    assert r.status_code == 200, r.text
    res = await attempt(client, "9222222222", "Initial#Pass1")
    assert res.status_code == 200 and res.json()["must_change_password"] is True
    weak = await client.post("/api/v1/admin/employees", headers=h, json={
        "username": "weak", "full_name": "W W", "phone": "9333333333", "initial_password": "weakpass",
        "department_id": deps[0]["id"], "designation": "Clerk", "employee_code": "E-901"})
    assert weak.status_code == 422


async def test_passwords_are_hashed(client):
    async with AsyncSessionLocal() as db:
        u = (await db.execute(select(User).where(User.username == "admin"))).scalars().first()
        assert u.hashed_password != "Password@123" and u.hashed_password.startswith("$2")
        assert verify_password("Password@123", u.hashed_password)


# ---------------------------------------------------------------- authorization
ADMIN_GETS = ["/analytics", "/departments", "/employees", "/villages", "/routing-rules", "/categories", "/panchayats"]


@pytest.mark.parametrize("path", ADMIN_GETS)
async def test_admin_api_requires_login_and_senior_role(client, path):
    assert (await client.get(f"/api/v1/admin{path}")).status_code == 401
    assert (await client.get(f"/api/v1/admin{path}", headers=await login(client, "emp_water1"))).status_code == 403
    assert (await client.get(f"/api/v1/admin{path}", headers=await login(client, "supervisor"))).status_code == 200


async def test_config_changes_are_admin_only_not_supervisor(client):
    sup = await login(client, "supervisor")
    assert (await client.post("/api/v1/admin/categories", headers=sup, json={"code": "XYZ", "name_en": "x"})).status_code == 403
    assert (await client.post("/api/v1/admin/sla/run", headers=sup)).status_code == 403


async def test_complaint_data_not_public(client):
    t, cid = await register(client)
    assert (await client.get("/api/v1/complaints")).status_code == 401
    assert (await client.get(f"/api/v1/complaints/{cid}")).status_code == 401
    assert (await client.post("/api/v1/complaints", json={})).status_code == 401
    assert (await client.patch(f"/api/v1/complaints/{cid}/status", json={"new_status": "CLOSED"})).status_code == 401


async def test_public_tracking_and_registry_expose_no_personal_data_or_audio(client):
    t, cid = await register(client, name="Secret Name", phone="9000099999")
    pub = (await client.get(f"/api/v1/public/track/{t}")).json()
    blob = str(pub) + str((await client.get("/api/v1/public/registry")).json())
    for forbidden in ("Secret Name", "9000099999", "0099999", "audio", "clean_description", "citizen"):
        assert forbidden not in blob
    assert pub["ticket_id"] == t and pub["timeline"]


async def test_owner_view_needs_phone_digits_and_still_hides_audio_and_staff(client):
    t, _ = await register(client, phone="9000011111")
    assert (await client.post(f"/api/v1/public/track/{t}/verify", json={"phone_last4": "9999"})).status_code == 403
    ok = (await client.post(f"/api/v1/public/track/{t}/verify", json={"phone_last4": "1111"})).json()
    assert "audio" not in ok and "employee_name" not in ok and "citizen_phone" not in ok


async def test_citizen_a_cannot_read_citizen_b_ticket(client):
    ta, _ = await register(client, phone="9000011111")
    tb, _ = await register(client, phone="9000022222")
    assert (await client.post(f"/api/v1/public/track/{tb}/verify", json={"phone_last4": "1111"})).status_code == 403


async def test_session_token_required_and_unknown_token_not_auto_created(client):
    r = await client.post("/api/v1/conversation/message", json={"session_token": "does-not-exist", "user_speech_text": "hello there world"})
    assert r.status_code == 404
    r = await client.post("/api/v1/conversation/confirm", json={"session_token": "x"})
    assert r.status_code == 404


async def test_evidence_upload_requires_auth_and_valid_image(client):
    assert (await client.post("/api/v1/attachments/evidence", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n00", "image/png")})).status_code == 401
    h = await login(client, "emp_water1")
    assert (await client.post("/api/v1/attachments/evidence", headers=h, files={"file": ("a.png", b"<?php evil ?>", "image/png")})).status_code == 415


async def test_citizen_cannot_force_confirmation_state(client):
    s = (await client.post("/api/v1/conversation/session", json={"language": "en"})).json()
    r = await client.post("/api/v1/conversation/confirm", json={"session_token": s["session_token"], "citizen_name": "A B", "citizen_phone": "9000011111"})
    assert r.status_code == 409


async def test_invalid_citizen_phone_and_village_rejected(client):
    s = (await client.post("/api/v1/conversation/session", json={"language": "en"})).json()
    tok = s["session_token"]
    await client.post("/api/v1/conversation/message", json={"session_token": tok, "user_speech_text": "Drainage is blocked in Belur near temple"})
    await client.post("/api/v1/conversation/clarify", json={"session_token": tok, "field_name": "landmark", "value": "__skip__"})
    r = (await client.post("/api/v1/conversation/clarify", json={"session_token": tok, "field_name": "village", "value": "Atlantis"})).json()
    assert r["collected_data"]["village_name"] == "Belur"          # invalid village ignored, valid kept
    r = (await client.post("/api/v1/conversation/clarify", json={"session_token": tok, "field_name": "name", "value": "Asha"})).json()
    bad = (await client.post("/api/v1/conversation/clarify", json={"session_token": tok, "field_name": "phone", "value": "12345"})).json()
    assert bad["missing_fields"] == ["phone"] and "citizen_phone" not in bad["collected_data"]     # typed bad number refused
    early = await client.post("/api/v1/conversation/confirm", json={"session_token": tok, "citizen_name": "Asha", "citizen_phone": "9000011111"})
    assert early.status_code == 409                                  # cannot confirm before the read-back


# ---------------------------------------------------------------- production configuration
def test_production_refuses_missing_or_weak_secret_and_wildcard_cors():
    with pytest.raises(RuntimeError):
        Settings(ENV="production", SECRET_KEY="").finalize()
    with pytest.raises(RuntimeError):
        Settings(ENV="production", SECRET_KEY="short").finalize()
    with pytest.raises(RuntimeError):
        Settings(ENV="production", SECRET_KEY="x" * 40, BACKEND_CORS_ORIGINS="*").finalize()
    ok = Settings(ENV="production", SECRET_KEY="x" * 40, BACKEND_CORS_ORIGINS="https://gp.example.in", SEED_DEMO_DATA=True).finalize()
    assert ok.SEED_DEMO_DATA is False                              # demo data/credentials forced off in production


def test_development_secret_is_random_not_a_known_constant():
    a = Settings(ENV="development", SECRET_KEY="").finalize()
    assert a.SECRET_KEY and "gramsetu" not in a.SECRET_KEY.lower() and len(a.SECRET_KEY) > 30


async def test_security_headers_and_restricted_cors(client):
    r = await client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert "access-control-allow-origin" not in r.headers
    ok = await client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"


# ---------------------------------------------------------------- abuse protection & webhooks
async def test_rate_limits_login_and_ticket_guessing(client):
    settings.RATE_LIMIT_ENABLED = True
    reset_all_limiters()
    try:
        codes = [(await attempt(client, "nobody", "x")).status_code for _ in range(12)]
        assert 429 in codes
        t, _ = await register(client)
        codes = [(await client.post(f"/api/v1/public/track/{t}/verify", json={"phone_last4": f"{i:04d}"})).status_code for i in range(12)]
        assert 429 in codes                                         # last-4 brute force is throttled
    finally:
        settings.RATE_LIMIT_ENABLED = False
        reset_all_limiters()


async def test_telephony_webhook_secret_enforced(client):
    settings.TELEPHONY_WEBHOOK_SECRET = "hook-secret"
    try:
        r = await client.post("/api/v1/telephony/transcript", json={})
        assert r.status_code == 401
        r = await client.post("/api/v1/telephony/transcript", json={}, headers={"X-Webhook-Secret": "wrong"})
        assert r.status_code == 401
        r = await client.post("/api/v1/telephony/transcript", json={}, headers={"X-Webhook-Secret": "hook-secret"})
        assert r.status_code != 401
    finally:
        settings.TELEPHONY_WEBHOOK_SECRET = ""


async def test_telephony_disabled_in_production_without_secret(client):
    settings.ENV = "production"
    try:
        r = await client.post("/api/v1/telephony/transcript", json={})
        assert r.status_code == 503
    finally:
        settings.ENV = "test"


async def test_no_mock_transcription_anywhere():
    import app.providers as p, pkgutil
    names = [m.name for m in pkgutil.iter_modules(p.__path__)]
    assert "speech" not in names                                   # old LocalMockSpeechProvider (fixed transcript) is gone
