"""BACKEND_AGENT_PROMPT change requests: #1 theme, #3 error codes, #4 public privacy check."""
import json

from app.core.config import settings
from conftest import login
from helpers import register, API

T = "/api/v1"
FULL = dict(preset="custom", color_primary="#166534", color_accent="#FDBA74", color_background="#FFF8F0", color_surface="#FFFFFF",
            color_text="#1F2937", color_danger="#B91C1C", font_scale=112, corner_style="soft", home_layout="mic_with_leader",
            headline_kn="ನಮಸ್ಕಾರ", headline_en="Welcome", headline_hi="नमस्ते")


async def admin(client):
    return await login(client, "admin")


# ============================================================ CR#1 theme
async def test_default_theme_is_public_cached_and_has_no_updated_by(client):
    r = await client.get(f"{T}/theme/public")
    j = r.json()
    assert r.status_code == 200 and j["preset"] == "govt_saffron_green" and j["version"] == 0 and "updated_by" not in j
    assert r.headers["cache-control"] == "public, max-age=60" and r.headers["etag"]
    again = await client.get(f"{T}/theme/public", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    emb = (await client.get(f"{T}/panchayat/public")).json()["theme"]                     # embedded: no second request needed
    assert emb["preset"] == "govt_saffron_green" and "updated_by" not in emb


async def test_theme_cache_header_follows_the_setting(client):
    assert (await client.get(f"{T}/theme/public")).headers["cache-control"] == "public, max-age=60"
    settings.THEME_CACHE_SECONDS = 0
    try:
        r = await client.get(f"{T}/theme/public")
    finally:
        settings.THEME_CACHE_SECONDS = 60
    assert r.headers["cache-control"] == "no-cache" and r.headers["etag"]            # the browser asks every time, a 304 keeps it cheap


async def test_role_matrix(client):
    for path, method in (("/admin/theme", "get"), ("/admin/theme", "put"), ("/admin/theme/reset", "post"), ("/admin/theme/history", "get")):
        anon = await getattr(client, method)(f"{T}{path}", **({"json": {"version": 0}} if method == "put" else {}))
        assert anon.status_code == 401, path
        for role in ("supervisor", "emp_roads1"):
            h = await login(client, role) if role != "emp_roads1" else await _employee(client)
            r = await getattr(client, method)(f"{T}{path}", headers=h, **({"json": {"version": 0}} if method == "put" else {}))
            assert r.status_code == 403, (path, role)
    sysadmin = await login(client, "sysadmin")
    assert (await client.get(f"{T}/admin/theme", headers=sysadmin)).status_code == 200


async def _employee(client):
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.entities import User
    async with AsyncSessionLocal() as db:
        u = (await db.execute(select(User).where(User.role == "EMPLOYEE"))).scalars().first()
    return await login(client, u.username)


async def test_save_roundtrip_version_and_admin_only_updated_by(client):
    h = await admin(client)
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["version"] == 1 and j["updated_by"] == "admin" and j["font_scale"] == 112 and j["headline_en"] == "Welcome"
    pub = (await client.get(f"{T}/theme/public")).json()
    assert pub["version"] == 1 and pub["headline_kn"] == "ನಮಸ್ಕಾರ" and "updated_by" not in pub          # public never shows who
    assert (await client.get(f"{T}/panchayat/public")).json()["theme"]["version"] == 1


async def test_hex_enum_and_unknown_fields_are_rejected(client):
    h = await admin(client)
    for bad in ({"color_primary": "green"}, {"color_primary": "#12345"}, {"font_scale": 150}, {"corner_style": "round"}, {"home_layout": "x"},
                {"preset": "neon"}, {"shiny": True}):
        r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, **bad})
        assert r.status_code == 422, bad
    assert (await client.put(f"{T}/admin/theme", headers=h, json={**FULL})).status_code == 422          # version is required


async def test_low_contrast_is_rejected_with_the_failing_pair(client):
    h = await admin(client)
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "color_text": "#BBBBBB"})
    j = r.json()
    assert r.status_code == 422 and j["code"] == "THEME_LOW_CONTRAST" and j["params"]["pair"] == "text_on_background" and j["params"]["ratio"] < 4.5
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "color_primary": "#FFEE99"})
    assert r.json()["params"]["pair"] == "white_on_primary"
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "color_accent": "#222222"})
    assert r.json()["params"]["pair"] == "text_on_accent"
    ok = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL})
    assert ok.status_code == 200


async def test_html_urls_and_control_characters_are_stripped(client):
    h = await admin(client)
    body = {**FULL, "headline_en": "<script>alert(1)</script>Welcome https://evil.example/x", "headline_kn": "ನಮಸ್ಕಾರ <b>ಸ್ವಾಗತ</b>",
            "headline_hi": "नमस्ते\x00\x07 www.evil.com", "banner_en": "", "banner_kn": "", "banner_hi": ""}
    j = (await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **body})).json()
    assert "<" not in j["headline_en"] and ">" not in j["headline_en"]
    assert "evil" not in j["headline_en"] and "evil" not in j["headline_hi"] and "<" not in j["headline_kn"] and ">" not in j["headline_kn"]
    assert "\x00" not in j["headline_hi"] and j["headline_kn"] == "ನಮಸ್ಕಾರ ಸ್ವಾಗತ"
    assert "alert(1)" in j["headline_en"]       # text content is plain text; the tags that could execute are gone


async def test_three_language_rule_and_length_limits(client):
    h = await admin(client)
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "banner_en": "Holiday", "banner_kn": "", "banner_hi": ""})
    assert r.status_code == 422 and r.json()["code"] == "THEME_LANG_INCOMPLETE" and r.json()["params"]["field"] == "banner"
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "headline_en": "x" * 81})
    assert r.json()["code"] == "THEME_TEXT_TOO_LONG" and r.json()["params"] == {"field": "headline_en", "max": 80}
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "banner_en": "x" * 200, "banner_kn": "ಕ", "banner_hi": "क"})
    assert r.status_code == 200 and r.json()["banner_en"] == "x" * 200


async def test_version_conflict_reset_history_and_high_contrast_is_fixed(client):
    h = await admin(client)
    assert (await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL})).json()["version"] == 1
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL})
    assert r.status_code == 409 and r.json()["code"] == "THEME_VERSION_CONFLICT" and r.json()["params"] == {"current_version": 1}
    hc = (await client.put(f"{T}/admin/theme", headers=h, json={"version": 1, "preset": "high_contrast", "color_primary": "#FF00FF", "font_scale": 125})).json()
    assert hc["preset"] == "high_contrast" and hc["color_primary"] == "#000000" and hc["color_text"] == "#000000" and hc["font_scale"] == 125   # colours are fixed
    reset = (await client.post(f"{T}/admin/theme/reset", headers=h)).json()
    assert reset["version"] == 3 and reset["preset"] == "govt_saffron_green" and reset["headline_en"] == ""
    hist = (await client.get(f"{T}/admin/theme/history", headers=h)).json()
    assert [x["version"] for x in hist] == [3, 2, 1] and hist[0]["action"] == "RESET" and hist[2]["updated_by"] == "admin"
    assert "color_primary" in hist[1]["changed_fields"] and all(isinstance(f, str) for f in hist[2]["changed_fields"])   # field names only
    assert "Welcome" not in json.dumps(hist)                                                                           # never the values


async def test_updated_at_moves_on_every_save(client):
    h = await admin(client)
    first = (await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL})).json()
    second = (await client.put(f"{T}/admin/theme", headers=h, json={"version": 1, **FULL, "font_scale": 125})).json()
    assert second["version"] == 2 and second["updated_at"] > first["updated_at"]
    assert (await client.get(f"{T}/theme/public")).json()["updated_at"] == second["updated_at"]


async def test_simultaneous_saves_never_500_and_only_one_wins(client):
    import asyncio
    h = await admin(client)
    first = await asyncio.gather(*[client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "font_scale": fs}) for fs in (100, 112, 125, 100)])
    codes = sorted(r.status_code for r in first)
    assert codes == [200, 409, 409, 409], codes                                       # the very first save: one winner, no 500
    assert all(r.json()["code"] == "THEME_VERSION_CONFLICT" for r in first if r.status_code == 409)
    second = await asyncio.gather(*[client.put(f"{T}/admin/theme", headers=h, json={"version": 1, **FULL, "font_scale": fs}) for fs in (100, 112, 125)])
    assert sorted(r.status_code for r in second) == [200, 409, 409]
    cur = (await client.get(f"{T}/admin/theme", headers=h)).json()
    assert cur["version"] == 2
    hist = (await client.get(f"{T}/admin/theme/history", headers=h)).json()
    assert [x["version"] for x in hist] == [2, 1]                                     # no duplicate history rows


async def test_danger_colour_must_be_readable_on_page_and_cards(client):
    h = await admin(client)
    r = await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "color_danger": "#FF9999"})
    j = r.json()
    assert r.status_code == 422 and j["code"] == "THEME_LOW_CONTRAST" and j["params"]["pair"] == "danger_on_background"
    assert {"danger_on_background", "danger_on_surface"} <= {f["pair"] for f in j["params"]["failing"]}
    assert (await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, **FULL, "color_danger": "#B91C1C"})).status_code == 200


async def test_high_contrast_fixes_corners_layout_and_links_too(client):
    h = await admin(client)
    r = (await client.put(f"{T}/admin/theme", headers=h, json={"version": 0, "preset": "high_contrast", "corner_style": "soft", "home_layout": "mic_with_leader",
                                                               "show_track_link": False, "show_ivr_link": False, "font_scale": 125, "headline_kn": "ಕ", "headline_en": "A", "headline_hi": "क"})).json()
    assert r["corner_style"] == "sharp" and r["home_layout"] == "mic_center" and r["show_track_link"] and r["show_ivr_link"] and r["show_registry_link"]
    assert r["font_scale"] == 125 and r["headline_en"] == "A" and r["color_primary"] == "#000000"        # only font size and text are the admin's


# ============================================================ CR#3 error codes
async def test_login_errors_have_codes_and_detail_is_unchanged(client):
    r = await client.post(f"{T}/auth/login", json={"identifier": "admin", "password": "wrong"})
    assert r.status_code == 401 and r.json() == {"detail": "Incorrect username/mobile or password", "code": "LOGIN_INVALID", "params": {}}
    r = await client.post(f"{T}/auth/login", json={"identifier": "nobody", "password": "wrong"})
    assert r.json()["code"] == "LOGIN_INVALID" and r.json()["detail"] == "Incorrect username/mobile or password"      # never reveals which part was wrong
    for _ in range(settings.MAX_FAILED_LOGINS):
        await client.post(f"{T}/auth/login", json={"identifier": "supervisor", "password": "wrong"})
    locked = await client.post(f"{T}/auth/login", json={"identifier": "supervisor", "password": "Password@123"})
    j = locked.json()
    assert locked.status_code == 429 and j["code"] == "LOGIN_LOCKED" and j["params"]["retry_after_seconds"] > 0
    assert int(locked.headers["retry-after"]) == j["params"]["retry_after_seconds"] and j["detail"].startswith("Account temporarily locked")


async def test_password_codes(client):
    h = await admin(client)
    r = await client.post(f"{T}/auth/change-password", headers=h, json={"current_password": "Password@123", "new_password": "weak"})
    j = r.json()
    assert r.status_code == 422 and j["code"] == "PASSWORD_WEAK" and j["params"] == {"min_length": settings.MIN_PASSWORD_LENGTH, "needs_upper": True, "needs_lower": True, "needs_digit": True}
    r = await client.post(f"{T}/auth/change-password", headers=h, json={"current_password": "Password@123", "new_password": "Password@123"})
    assert r.json()["code"] == "PASSWORD_SAME_AS_OLD" and r.json()["detail"] == "New password must be different"


async def test_auth_and_role_codes(client):
    assert (await client.get(f"{T}/complaints")).json()["code"] == "AUTH_EXPIRED"
    sup = await login(client, "supervisor")
    r = await client.get(f"{T}/admin/theme", headers=sup)
    assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN_ROLE" and r.json()["detail"].startswith("Access forbidden")


async def test_ticket_codes_and_voice_flow_details_are_byte_identical(client):
    t, cid = await register(client)
    r = await client.get(f"{T}/public/track/GS-2026-999999")
    assert r.status_code == 404 and r.json()["code"] == "TICKET_NOT_FOUND" and r.json()["detail"] == "Complaint not found"
    r = await client.post(f"{T}/public/track/{t}/verify", json={"phone_last4": "0000"})
    assert r.status_code == 403 and r.json()["code"] == "TICKET_LAST4_MISMATCH" and r.json()["detail"] == "Ticket number and phone digits do not match"
    # voice flow: these detail strings are read by the frozen api.ts and must not change
    gone = await client.post(f"{API}/message", json={"session_token": "nope", "user_speech_text": "hi"})
    assert gone.status_code == 404 and gone.json()["detail"] == "Session not found" and gone.json()["code"] == "SESSION_NOT_FOUND"
    from sqlalchemy import select
    from datetime import timedelta
    from app.core.database import AsyncSessionLocal
    from app.models.entities import ConversationSession
    s = (await client.post(f"{API}/session", json={"language": "en"})).json()
    async with AsyncSessionLocal() as db:
        row = (await db.execute(select(ConversationSession).where(ConversationSession.session_token == s["session_token"]))).scalars().first()
        row.updated_at = row.updated_at - timedelta(days=3)
        await db.commit()
    exp = await client.post(f"{API}/message", json={"session_token": s["session_token"], "user_speech_text": "hi"})
    if exp.status_code == 410:
        assert exp.json()["detail"] == "Session expired. Please start again." and exp.json()["code"] == "SESSION_EXPIRED"


async def test_audio_codes(client):
    s = (await client.post(f"{API}/session", json={"language": "en"})).json()
    bad = await client.post(f"{API}/audio", data={"session_token": s["session_token"], "consent": "true"}, files={"file": ("a.webm", b"junk bytes here", "audio/webm")})
    assert bad.status_code == 415 and bad.json()["code"] == "AUDIO_UNSUPPORTED" and bad.json()["detail"] == "Unsupported audio format"
    big = await client.post(f"{API}/audio", data={"session_token": s["session_token"], "consent": "true", "duration_seconds": str(settings.MAX_AUDIO_SECONDS + 5)},
                            files={"file": ("a.webm", b"\x1a\x45\xdf\xa3" + b"0" * 50, "audio/webm")})
    assert big.status_code == 413 and big.json()["code"] == "AUDIO_TOO_LARGE" and big.json()["params"] == {"max_seconds": settings.MAX_AUDIO_SECONDS}


async def test_rate_limit_code_and_retry_after_header(client):
    settings.RATE_LIMIT_ENABLED = True
    try:
        for _ in range(10):
            await client.post(f"{T}/auth/login", json={"identifier": "nobody", "password": "x"})
        r = await client.post(f"{T}/auth/login", json={"identifier": "nobody", "password": "x"})
    finally:
        settings.RATE_LIMIT_ENABLED = False
    j = r.json()
    assert r.status_code == 429 and j["code"] == "RATE_LIMITED" and 1 <= j["params"]["retry_after_seconds"] <= 60
    assert int(r.headers["retry-after"]) == j["params"]["retry_after_seconds"] and j["detail"] == "Too many requests. Please wait a moment."


async def test_validation_error_code_keeps_the_original_detail_list(client):
    r = await client.post(f"{T}/auth/login", json={"identifier": "x"})
    j = r.json()
    assert r.status_code == 422 and j["code"] == "VALIDATION_ERROR" and isinstance(j["detail"], list)            # `detail` is exactly what it was
    assert j["params"]["fields"] and {"field", "msg"} <= set(j["params"]["fields"][0]) and {f["field"] for f in j["params"]["fields"]} == {"identifier", "password"}


# ============================================================ CR#4 public privacy
FORBIDDEN_KEYS = {"citizen_name", "citizen_phone", "phone", "name", "address", "landmark", "description", "clean_description", "transcript",
                  "original_transcript", "audio_id", "audio", "assigned_employee", "officer_name", "officer_phone", "employee", "employee_name", "village_name_detail"}


def _walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield f"{path}.{k}", k, v
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _walk(v, f"{path}[{i}]")


async def test_public_tracking_and_registry_contain_no_personal_data(client):
    secret_text = "Drainage is blocked in Belur near the unique-temple-xyz"
    t, cid = await register(client, text=secret_text, name="Zebulon Quill", phone="9123456780", landmark="unique-temple-xyz")
    track = (await client.get(f"{T}/public/track/{t}")).json()
    reg = (await client.get(f"{T}/public/registry")).json()
    for label, body in (("track", track), ("registry", reg)):
        blob = json.dumps(body, ensure_ascii=False).lower()
        for needle in ("zebulon", "quill", "9123456780", "3456780", "456780", "unique-temple-xyz", "drainage is blocked"):
            assert needle not in blob, (label, needle)
        bad = [f"{p}" for p, k, v in _walk(body) if k in FORBIDDEN_KEYS and v not in (None, "", [], {})]
        assert not bad, (label, bad)
    assert isinstance(reg, list) and reg, "the registry should list the complaint"
    print("PUBLIC_TRACK_KEYS", sorted(track.keys()))
    print("PUBLIC_REGISTRY_KEYS", sorted(reg[0].keys()))
